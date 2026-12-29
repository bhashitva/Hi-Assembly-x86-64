"""Regression checks for compiler listings and executable extraction."""
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import executable
import hindi
import native


class ProgramTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_compiler_text_preserves_symbols_and_data(self):
        source = """.intel_syntax noprefix
.text
.globl multiply
multiply:
    mov rax, qword ptr [rsp + 16]
    imul rax, r8
    call external_name
    ret
.section .rodata
.string "x#y"
"""
        listing = native.translate_assembly(source, "c", native.TARGET)
        self.assertIn("रखो आर-ए-एक्स, ६४ [आर-एस-पी + १६]", listing)
        self.assertIn("सच्चिह्न-गुणा आर-ए-एक्स, आर-८", listing)
        self.assertIn("बुलाओ चिह्न{", listing)
        self.assertIn(";@ .सार्वजनिक", listing)
        self.assertNotRegex(listing, "[a-zA-Z]")
        self.assertEqual(native.intel_assembly(listing).splitlines(), [x.strip() for x in source.splitlines()])
        edited = listing.replace("सच्चिह्न-गुणा", "जोड़ो")
        self.assertIn("add rax, r8", native.intel_assembly(edited))

    def test_hindi_compiler_listing(self):
        original = """; Hi-Assembly x86-64 bhash x86_64-w64-windows-gnu
;@ .intel_syntax noprefix
;@ .text
bfn0:
.LBB2_1:
रखो आर-८, १६
कूदो .LBB2_1
;@ .byte 16
;@ .ascii "x#y"
"""
        listing = native.localize_listing(original)
        self.assertNotRegex(listing, "[a-zA-Z]")
        self.assertIn("फलन०:", listing)
        self.assertIn("कूदो .खंड२_१", listing)
        edited = listing.replace("आर-८, १६", "आर-8, 0r१०").replace(".बाइट १६", ".बाइट 0X10")
        self.assertEqual(native.intel_assembly(edited), native.intel_assembly(original))

    def test_decimal_and_hexadecimal(self):
        original = """रखो आर-८, -२५५
रखो आर-ए-एक्स, ६४ [आर-एस-पी + आर-८*४ - १६]
लौटो"""
        edited = """रखो आर-8, -0xFF
रखो आर-ए-एक्स, 0r40 [आर-एस-पी + आर-8*०X४ - 0X10]
लौटो"""
        self.assertEqual(hindi.assemble(edited, self.folder), hindi.assemble(original, self.folder))
        self.assertEqual(hindi.assemble("बाइट ०rFf\nबाइट 0x०A\nबाइट 010", self.folder), b"\xff\n\n")
        for value in ("0x", "0rG", "0X", "0b11", "0x100"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                hindi.assemble("बाइट " + value, self.folder)

    def test_recovered_function_labels(self):
        section = executable.Section("bfn0", 0x401000, b"\x90\x90\xeb\xfd")
        listing = executable.listing(section, function=True)
        self.assertNotRegex(listing, "[a-zA-Z0-9]")
        self.assertIn("फलन०:", listing)
        self.assertIn("स्थान१:", listing)
        self.assertIn("सापेक्ष -३ ; स्थान१", listing)
        self.assertEqual(hindi.assemble(listing, self.folder), section.data)
        other = executable.listing(executable.Section("other_name", 0, section.data), function=True)
        self.assertEqual(hindi.assemble(other, self.folder), section.data)

    def test_compiler_emits_before_assembly(self):
        source = self.folder / "square.c"
        listing = self.folder / "square.hasm"
        obj = self.folder / "square.o"
        source.write_text("int square(int x) { return x * x; }\n", encoding="utf-8")
        native.compile_source(source, listing)
        self.assertIn("सच्चिह्न-गुणा", listing.read_text(encoding="utf-8"))
        self.assertFalse(obj.exists())
        native.build(listing, obj, link=False)
        self.assertTrue(obj.stat().st_size > 0)

    def test_pe_extraction_ignores_data_and_file_padding(self):
        # A PE32+ image with three sections and one named function.
        data = bytearray(0x500)
        data[:2] = b"MZ"
        struct.pack_into("<I", data, 60, 0x80)
        struct.pack_into("<4sHH", data, 0x80, b"PE\0\0", 0x8664, 3)
        struct.pack_into("<H", data, 0x94, 0xf0)
        struct.pack_into("<H", data, 0x98, 0x20b)
        struct.pack_into("<Q", data, 0xb0, 0x140000000)
        for i, (name, size, flags) in enumerate(((b".text", 4, 0x60000020),
                                                 (b".more", 2, 0x60000020),
                                                 (b".pdata", 12, 0x40000040))):
            pos = 0x188 + 40 * i
            struct.pack_into("<8sIIII", data, pos, name, size, 0x1000 * (i + 1), 0x100, 0x200 + i * 0x100)
            struct.pack_into("<I", data, pos + 36, flags)
        data[0x200:0x204] = b"\x90\xc3\x0f\xff"
        data[0x300:0x302] = b"\x90\xc3"
        struct.pack_into("<III", data, 0x400, 0x1000, 0x1002, 0)
        path = self.folder / "test.exe"
        path.write_bytes(data)
        path.with_suffix(".map").write_text(" 0001:00000000 f 0000000140001000 test.obj\n")
        sections, ranges = executable.pe_sections(data)
        self.assertEqual([s.name for s in sections], [".text", ".more"])
        self.assertEqual(executable.select_function(path, sections, ranges, "f", None).data, b"\x90\xc3")
        path.with_suffix(".map").unlink()
        # Bhash executables carry COFF symbols. The PE unwind table supplies
        # the function length when the symbol has size zero.
        with patch.object(hindi, "llvm", return_value="140001000 00000000 t f\n"):
            self.assertEqual(executable.select_function(path, sections, ranges, "f", None).data, b"\x90\xc3")
        for section in sections:
            listing = executable.listing(section)
            self.assertEqual(hindi.assemble(listing, self.folder), section.data)
        with self.assertRaises(ValueError):
            executable.extract(path, self.folder / "single.hasm")
        with self.assertRaises(ValueError):
            executable.pe_sections(data[:0x210])

    def test_elf_code_section(self):
        data = bytearray(320)
        data[:6] = b"\x7fELF\x02\x01"
        struct.pack_into("<H", data, 18, 62)
        struct.pack_into("<Q", data, 40, 64)
        struct.pack_into("<HHH", data, 58, 64, 3, 1)
        struct.pack_into("<IIQQQQ", data, 128, 0, 3, 0, 0, 256, 7)
        struct.pack_into("<IIQQQQ", data, 192, 1, 1, 6, 0x401000, 272, 2)
        data[256:263] = b"\0.text\0"
        data[272:274] = b"\x90\xc3"
        sections, _ = executable.elf_sections(data)
        self.assertEqual(sections, [executable.Section(".text", 0x401000, b"\x90\xc3")])


if __name__ == "__main__":
    unittest.main()
