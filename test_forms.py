"""Regression tests for operand forms that lose information in text-only disassembly."""
import tempfile
import unittest
from pathlib import Path

import hindi
import xed_codec
import xed_batch
import xed_address
import xed_immediate
import forms


class Forms(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)

    def round_trip(self, hex_bytes):
        data = bytes.fromhex(hex_bytes)
        source = hindi.disassemble(data, self.path)
        self.assertEqual(hindi.assemble(source, self.path), data)
        return source

    def test_alternatives(self):
        for code in ("48 89 d8", "48 8b c3", "48 81 c0 01 00 00 00",
                     "66 67 4e 00 ec", "c4 e1 78 58 c1", "48 8b 80 00 00 00 00",
                     "eb 7f", "66 c7 f8 10 00", "67 48 8b 05 00 00 00 80",
                     "62 f2 79 08 c6 44 a1 01", "62 f1 7c 59 58 08"):
            with self.subTest(code=code):
                self.round_trip(code)

    def test_edited_operands(self):
        text = self.round_trip("48 8b c3")
        self.assertEqual(hindi.assemble(text.replace("आर-बी-एक्स", "आर-सी-एक्स"), self.path),
                         bytes.fromhex("48 8b c1"))

    def test_redundant_prefix(self):
        text = self.round_trip("66 67 4e 00 ec")
        with self.assertRaises(ValueError):
            hindi.assemble(text.replace("आर-१३-एल", "आर-१२-एल"), self.path)

    def test_mixed(self):
        self.round_trip("48 39 d8 74 03 48 8b c3 c3")
        self.round_trip("0f 05 48 81 c0 01 00 00 00 d5 00 a1 7b 00 00 00 00 00 00 00")

    def test_explicit_forms(self):
        data = bytes.fromhex("48 89 d8 48 8b c3 62 f1 7c 59 58 08 eb 7f")
        source = hindi.disassemble(data, self.path, show_forms=True)
        self.assertIn("रूप २८२ रखो", source)
        self.assertIn("रूप २८६ रखो", source)
        self.assertIn("{प्रसारण-१६}", source)
        self.assertIn("सापेक्ष १२७", source)
        self.assertEqual(hindi.assemble(source, self.path), data)

    def test_apx_and_avx10(self):
        source = ("ध्वज-रहित जोड़ो आर-१६, आर-१७, आर-१८\n"
                  "वेक्टर-बिट-उलटो एक्स-एम-एम-१, १२८ [आर-ए-एक्स + १६]\n"
                  "वेक्टर-बी-एफ़-१६-से-बी-एफ़-८-बदलो एक्स-एम-एम-१, १२८ [आर-ए-एक्स + १६]")
        data = hindi.assemble(source, self.path)
        self.assertEqual(data, bytes.fromhex("62 ec fc 14 01 d1 62 f6 7c 08 81 48 01 62 f2 fe 08 74 48 01"))
        self.round_trip(data.hex())

    @unittest.skipUnless(xed_codec.library(), "Intel XED is required")
    def test_xed_forms(self):
        examples = [
            ("शून्य-विस्तार नीचे-पर-लगाओ ए-एल", "62f47f1842c0"),
            ("वेक्टर-जोड़ो-बी-एफ़-१६ ज़ेड-एम-एम-१ {के-२} {शून्य}, ज़ेड-एम-एम-३, "
             "१६ [आर-२० + आर-२१*४ + ३२] {प्रसारण-३२}", "62fd61da584cac10"),
            ("टी-सी-वी-टी-आर-ओ-डब्ल्यू-डी-२-पी-एस ज़ेड-एम-एम-१, टी-एम-एम-२, ई-ए-एक्स", "62f27e484aca"),
            ("यू-आर-डी-एम-एस-आर आर-ए-एक्स, १२३४", "c4e77bf8c0d2040000"),
            ("टी-ओ-पी-१-पी-डी टी-एम-एम-१, ज़ेड-एम-एम-२, ज़ेड-एम-एम-३ {नीचे}", "62f2e73848ca"),
            ("नीचे-पर-सशर्त-तुलना {ध्वज=शून्य} ६४ [आर-ए-एक्स], १२३४", "62f494028138d2040000"),
        ]
        source = "\n".join(text for text, _ in examples)
        data = bytes.fromhex("".join(raw for _, raw in examples))
        self.assertEqual(hindi.assemble(source, self.path), data)
        listing = hindi.disassemble(data, self.path, show_forms=True)
        self.assertEqual(listing.count("रूप एक्स-ई-डी-"), len(examples))
        self.assertEqual(hindi.assemble(listing, self.path), data)

    @unittest.skipUnless(xed_codec.library(), "Intel XED is required")
    def test_xed_alternate_encodings(self):
        data = bytes.fromhex("62f57f4868ca 62f57f5868ca 62f56d4858cb 62f57f1868ca "
                             "62f57f3868ca 62f57f7868ca 62f57f186aca")
        listing = hindi.disassemble(data, self.path, show_forms=True)
        self.assertIn("{वैकल्पिक}", listing)
        self.assertIn("{वैकल्पिक-०}", listing)
        self.assertIn("{वैकल्पिक-१}", listing)
        self.assertIn("{वैकल्पिक-३}", listing)
        self.assertNotIn(":", listing)
        self.assertEqual(hindi.assemble(listing, self.path), data)
        with self.assertRaises(ValueError):
            hindi.assemble(listing.replace("रूप एक्स-ई-डी-४३९१", "रूप एक्स-ई-डी-३३१०"), self.path)

    @unittest.skipUnless(xed_codec.library(), "Intel XED is required")
    def test_xed_address_boundaries(self):
        prefix = "वेक्टर-जोड़ो-बी-एफ़-१६ ज़ेड-एम-एम-१, ज़ेड-एम-एम-२, ५१२ "
        cases = [
            ("[आर-१५]", "62d56d48580f"),
            ("[आर-१३]", "62d56d48584d00"),
            ("[आर-ए-एक्स + आर-१३]", "62b56d48580c28"),
            ("[आर-ए-एक्स + आर-१२*२ - ६४]", "62b56d48584c60ff"),
            ("[आर-ए-एक्स - ८१९२]", "62f56d48584880"),
            ("[आर-ए-एक्स + ८१२८]", "62f56d4858487f"),
            ("[आर-ए-एक्स + ८१९२]", "62f56d48588800200000"),
            ("[ई-ए-एक्स + ४२९४९६७२९५]", "6762f56d485888ffffffff"),
            ("[-१]", "62f56d48580c25ffffffff"),
        ]
        source = "\n".join(prefix + address for address, _ in cases)
        source += "\nपता-३२ " + prefix + "[४२९४९६७२९५]"
        data = bytes.fromhex("".join(raw for _, raw in cases) + "6762f56d48580c25ffffffff")
        self.assertEqual(hindi.assemble(source, self.path), data)
        listing = hindi.disassemble(data, self.path, show_forms=True)
        self.assertEqual(hindi.assemble(listing, self.path), data)

    @unittest.skipUnless(xed_codec.library(), "Intel XED is required")
    def test_xed_physical_address_layout(self):
        cases = [
            ("62f56d48580c20", "३३८०.०.१.०"),
            ("62f56d48580ce0", "३३८०.०.४.०"),
            ("62fd6d48580d00000000", "३३८०.४.०.४"),
            ("62f56d48580c65ff000000", "३३८०.४.२.०"),
            ("670f18642201", "२३११.१.१.०"),
            ("67660f388b00", "१७४०.०.०.०.१"),
            ("62f41402f64c980107", "९०८.१.३.०.०.१"),
            ("62f47c08d2749801", "३०२४.१.३.०.०.१"),
            ("6762f4ff08f80500000000", "११४३.४.०.०.०.१"),
            ("6762f47f1842849800000000", "२८७३.४"),
            ("6762f4fd08f8849800000000", "१६८७.४.३.०.०.१"),
            ("6762f4fe08f8042500000000", "११४५.४.१.०.०.१"),
        ]
        for raw, selector in cases:
            with self.subTest(raw=raw):
                data = bytes.fromhex(raw)
                listing = hindi.disassemble(data, self.path, show_forms=True)
                self.assertTrue(listing.startswith("रूप एक्स-ई-डी-" + selector + " "))
                self.assertEqual(hindi.assemble(listing, self.path), data)
        with self.assertRaises(ValueError):
            hindi.assemble(listing.replace(".०.०.१ ", ".०.०.२ "), self.path)

    @unittest.skipUnless(xed_codec.library(), "Intel XED is required")
    def test_xed_prefixed_mnemonics(self):
        data = bytes.fromhex("2667c4e2fb49c0 62f47c1869c3d2040000 673662f47f1842c0")
        listing = hindi.disassemble(data, self.path, show_forms=True)
        self.assertEqual(listing.count("शून्य-विस्तार"), 2)
        self.assertEqual(hindi.assemble(listing, self.path), data)

    @unittest.skipUnless(xed_address.library(), "Native XED address library is required")
    def test_xed_disp32_batch_boundaries(self):
        values = (0, 1, 9, 10, 99, 100, 999999999, 1000000000, 0x7fffffff,
                  0x80000000, 0x80000001, 0xfffffffe, 0xffffffff)
        for head in ("62f56d48588c98", "62f56d48580d", "6762f56d48580d",
                     "62f56d48580c25", "6762f56d48580c25"):
            with self.subTest(head=head):
                data = b"".join(bytes.fromhex(head) + n.to_bytes(4, "little") for n in values) * 5
                listing = hindi.disassemble(data, self.path, show_forms=True)
                self.assertEqual(len(listing.splitlines()), len(values) * 5)
                self.assertEqual(hindi.assemble(listing, self.path), data)
                expected = "४२९४९६७२९५" if head.endswith("0c25") and head.startswith("67") else "- १"
                if head == "62f56d48580c25":
                    expected = "-१"
                self.assertIn(expected, listing.splitlines()[len(values) - 1])
                self.assertIsNone(xed_address.assemble(listing.replace("१०००००००००", "४२९४९६७२९६", 1)))

    @unittest.skipUnless(xed_address.library(), "Native XED address library is required")
    def test_xed_address_batch(self):
        data = bytes.fromhex("62f56d48580c20 62fd6d48580d00000000 6762f56d48580c25ffffffff "
                             "62b56d48584c60ff 62f56d48584880 62f56d48588800200000") * 16
        listing = xed_address.disassemble(data)
        self.assertEqual(listing.count("\n"), 96)
        self.assertEqual(xed_address.assemble(listing), data)
        self.assertEqual(hindi.disassemble(data, self.path, show_forms=True), listing)
        self.assertEqual(hindi.assemble(listing, self.path), data)
        self.assertIsNone(xed_address.assemble(listing.replace(".०.१.० ", ".०.१.१ ", 1)))
        for raw in ("62f41402f64c980107", "62f47c08d2749801", "62f47c08d030",
                    "6762f4ff08f80500000000", "6762f4fe08f8042500000000"):
            data = bytes.fromhex(raw) * 96
            listing = xed_address.disassemble(data)
            self.assertIn(".०.१ ", listing)
            self.assertLessEqual(listing.splitlines()[0].count("पता-३२"), 1)
            self.assertEqual(xed_address.assemble(listing), data)

    @unittest.skipUnless(xed_codec.library(), "Intel XED is required")
    def test_xed_explicit_width_and_direction(self):
        data = bytes.fromhex("62f56d48588840000000 62f56d48584800 62f67f4895c1 62f6ff4895c1 "
                             "62f4fc088b449820 62ff7f08f8c0d2040000")
        listing = hindi.disassemble(data, self.path, show_forms=True)
        self.assertIn("एक्स-ई-डी-३३८०.४", listing)
        self.assertIn("एक्स-ई-डी-३३८०.१", listing)
        self.assertIn("ज़ेड-एम-एम-१, बी-एस-आर-०", listing)
        self.assertIn("ई-वी-ई-एक्स रखो-आर-एस", listing)
        self.assertNotIn(":", listing)
        self.assertEqual(hindi.assemble(listing, self.path), data)

    @unittest.skipUnless(xed_codec.library(), "Intel XED is required")
    def test_xed_immediate_forms(self):
        data = bytes.fromhex("62f4140283f8ff 62f4150281f80080 62f4940281f800000080 "
                             "62f47c08c0e001 62f47c08d0e0 62f47c08c0f001 62f41402f6c8ff "
                             "d500a1ffffffffffffffff")
        listing = hindi.disassemble(data, self.path, show_forms=True)
        self.assertIn("-१", listing)
        self.assertIn("-३२७६८", listing)
        self.assertIn("-२१४७४८३६४८", listing)
        self.assertIn("१८४४६७४४०७३७०९५५१६१५", listing)
        self.assertEqual(listing.count(".वैकल्पिक "), 2)
        self.assertNotIn(":", listing)
        self.assertEqual(hindi.assemble(listing, self.path), data)
        for value in ("१८४४६७४४०७३७०९५५१६१६", "-९२२३३७२०३६८५४७७५८०९"):
            with self.assertRaises(ValueError):
                hindi.assemble("निरपेक्ष-कूदो " + value, self.path)

    @unittest.skipUnless(xed_immediate.library(), "Native XED immediate library is required")
    def test_xed_immediate_batch(self):
        for head, width in (("62f4140283f8", 1), ("62f4150281f8", 2), ("62f4940281f8", 4),
                            ("c4e77af8c3", 4), ("d500a1", 8)):
            with self.subTest(head=head):
                bound = 1 << (width * 8 - 1)
                values = (0, 1, 9, 10, bound - 1, bound, bound + 1, 2 * bound - 1)
                data = b"".join(bytes.fromhex(head) + v.to_bytes(width, "little") for v in values) * 12
                listing = xed_immediate.disassemble(data)
                self.assertEqual(listing, forms.disassemble(data, self.path))
                self.assertEqual(xed_immediate.assemble(listing), data)
                self.assertEqual(hindi.disassemble(data, self.path, show_forms=True), listing)
                self.assertIsNone(xed_immediate.assemble(listing.replace("१०", "१८४४६७४४०७३७०९५५१६१६", 1)))
        self.assertIsNone(xed_immediate.disassemble(data + bytes.fromhex("d500a20000000000000000")))

    @unittest.skipUnless(xed_codec.library(), "Intel XED is required")
    def test_xed_register_constraints(self):
        for source in ("दो-उतारो आर-ए-एक्स, आर-ए-एक्स", "दो-चढ़ाओ आर-एस-पी, आर-ए-एक्स",
                       "टी-ओ-पी-१-पी-डी टी-एम-एम-१, ज़ेड-एम-एम-३, ज़ेड-एम-एम-४"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                hindi.assemble(source, self.path)

    @unittest.skipUnless(xed_batch.library(), "Native XED batch library is required")
    def test_xed_batch_text_matches_scalar_codec(self):
        for cases in (
            ("62f56dc958cb", "62f56d4858cb", "62f56d4b58cb", "62f56dca58cb"),
            ("62f4140438cb", "62f4140438d1", "62f4140438c0", "62f4140438d8"),
            ("62f57f1868c0", "62f57f1968c0", "62f57f9a68d1", "62f57f1d68e4"),
        ):
            data = bytes.fromhex("".join(cases)) * 32
            with self.subTest(first=cases[0]):
                regular = forms.disassemble(data, self.path)
                self.assertEqual(xed_batch.disassemble(data), regular)
                self.assertEqual(xed_batch.assemble(regular), data)
                self.assertEqual(hindi.disassemble(data, self.path, show_forms=True), regular)
                self.assertEqual(hindi.assemble(regular, self.path), data)

    @unittest.skipUnless(xed_batch.library(), "Native XED batch library is required")
    def test_xed_batch_falls_back_for_different_constants(self):
        data = bytes.fromhex("62f56d48584801 62f56d48584802") * 50
        listing = hindi.disassemble(data, self.path, show_forms=True)
        self.assertIn("आर-ए-एक्स + ६४", listing)
        self.assertIn("आर-ए-एक्स + १२८", listing)
        self.assertEqual(hindi.assemble(listing, self.path), data)
        with self.assertRaises(ValueError):
            hindi.assemble(listing + "\0", self.path)


if __name__ == "__main__":
    unittest.main()
