"""Extract x86-64 code sections and produce reassemblable Hindi listings."""
from dataclasses import dataclass
from pathlib import Path
import re
import struct

import forms
import hindi as h
import scaffold
import xed_codec


@dataclass(frozen=True)
class Section:
    name: str
    address: int
    data: bytes


def chunk(data, offset, size):
    if offset < 0 or size < 0 or offset + size > len(data):
        raise ValueError("Section extends beyond the file")
    return data[offset:offset + size]


def pe_sections(data):
    pe = struct.unpack_from("<I", data, 60)[0]
    if chunk(data, pe, 4) != b"PE\0\0":
        raise ValueError("Expected a Windows PE executable")
    machine, count = struct.unpack_from("<HH", data, pe + 4)
    optional_size = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    if machine != 0x8664 or optional_size < 32 or struct.unpack_from("<H", data, opt)[0] != 0x20b:
        raise ValueError("Only x86-64 PE32+ images are supported")
    base = struct.unpack_from("<Q", data, opt + 24)[0]
    sections, ranges = [], {}
    for index in range(count):
        record = opt + optional_size + 40 * index
        name, virtual, rva, size, offset = struct.unpack_from("<8sIIII", data, record)
        flags = struct.unpack_from("<I", data, record + 36)[0]
        name = name.rstrip(b"\0").decode("ascii", "replace")
        if not size:
            continue
        payload = chunk(data, offset, min(size, virtual or size))
        if flags & 0x20000000:
            sections.append(Section(name, base + rva, payload))
        if name == ".pdata":
            for start, end, _ in struct.iter_unpack("<III", payload[:len(payload) // 12 * 12]):
                if start < end:
                    ranges[base + start] = base + end
    return sections, ranges


def elf_sections(data):
    if data[4:6] != b"\x02\x01" or struct.unpack_from("<H", data, 18)[0] != 62:
        raise ValueError("Only little-endian x86-64 ELF files are supported")
    table = struct.unpack_from("<Q", data, 40)[0]
    stride, count, names_index = struct.unpack_from("<HHH", data, 58)
    if stride < 64 or not table or not count or names_index >= count:
        raise ValueError("This ELF file needs a section table and section names")
    chunk(data, table, stride * count)
    names_offset, names_size = struct.unpack_from("<QQ", data, table + names_index * stride + 24)
    names = chunk(data, names_offset, names_size)
    sections = []
    for index in range(count):
        name, kind, flags, address, offset, size = struct.unpack_from("<IIQQQQ", data, table + index * stride)
        if flags & 4 and kind != 8 and size:
            if name >= len(names):
                raise ValueError("Invalid ELF section name")
            label = names[name:].split(b"\0", 1)[0].decode("utf-8", "replace")
            sections.append(Section(label, address, chunk(data, offset, size)))
    return sections, None


def select_function(path, sections, ranges, symbol, map_path):
    if map_path is None and ranges is not None and path.with_suffix(".map").is_file():
        map_path = path.with_suffix(".map")
    if map_path is not None:
        if not map_path.is_file():
            raise ValueError("A PE function needs a matching linker map. Use --map PATH")
        entries = re.findall(r"(?m)^\s*[0-9a-fA-F]+:[0-9a-fA-F]+\s+(\S+)\s+([0-9a-fA-F]{8,16})\s",
                             map_path.read_text(encoding="utf-8-sig", errors="replace"))
        addresses = [(name, int(value, 16)) for name, value in entries]
        matches = {addr for name, addr in addresses if name == symbol}
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous map symbol {symbol}")
        start = matches.pop()
        end = ranges.get(start)
        if end is None:
            following = [addr for _, addr in addresses if addr > start]
            end = min(following, default=None)
    else:
        output = h.llvm("llvm-nm", "--print-size", "--defined-only", path)
        symbols = re.findall(r"(?m)^([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+[Tt]\s+(\S+)$", output)
        matches = [(address, size) for address, size, name in symbols if name == symbol]
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous function symbol {symbol}. A stripped PE may need --map PATH")
        start, size = (int(part, 16) for part in matches[0])
        # PE symbols have no size. Use the x64 unwind entry, or the next text
        # symbol for a leaf routine without unwind information.
        end = start + size if size else (ranges or {}).get(start)
        if end is None:
            end = min((int(addr, 16) for addr, _, _ in symbols if int(addr, 16) > start), default=None)
    for section in sections:
        limit = section.address + len(section.data)
        if section.address <= start < limit:
            if not end or not start < end <= limit:
                raise ValueError(f"Unknown or invalid size for {symbol}")
            return Section(symbol, start, section.data[start - section.address:end - section.address])
    raise ValueError(f"Symbol {symbol} is outside executable sections")


def listing(section, *, function=False):
    """Linear sweep. Preserve undecodable bytes explicitly, including padding."""
    data = section.data
    name = scaffold.DIRECTIVES.get(section.name) or scaffold.symbol(section.name)
    lines = [f"; {name}  पता {forms.digits(section.address)}  {forms.digits(len(data))} बाइट"]
    if function:
        # Raw labels cannot contain the punctuation in encoded linker names.
        entry = name if h.LABEL_NAME.fullmatch(name) else "स्थान०"
        lines.append(entry + ":")
    instructions = {}
    branches = {}
    pos = 0
    previous = None
    while pos < len(data):
        window = data[pos:pos + 15]
        try:
            decoded = xed_codec.decode(window)
            if decoded:
                length = decoded[1]
                line = xed_codec.describe(window, decoded, explicit=True)
                previous = decoded[2]
            else:
                ins = forms.read(window, pos)
                length = ins.len
                op = forms.MNEMONICS[ins.mnemonic]
                if op in h.ZERO_JUMPS:
                    op = h.ZERO_JUMPS[op]
                    if previous == "cmp":
                        op = h.EQUALITY_JUMPS[op]
                line = forms.describe(ins, window[:length], op)
                previous = op
            if forms.annotated(line, pos) != window[:length]:
                raise ValueError("Instruction does not round-trip")
            if not decoded and function and any(ins.op_kind(i) in forms.BRANCHES for i in range(ins.op_count)):
                branches[pos] = ins.near_branch_target
        except (ValueError, KeyError, OverflowError, IndexError):
            length = 1
            line = "बाइट " + forms.digits(window[0])
            previous = None
        instructions[pos] = line
        pos += length
    # Keep exact relative operands and mark only targets on instruction boundaries.
    labels = {target: "स्थान" + forms.digits(target) for target in branches.values()
              if target in instructions}
    if function:
        labels[0] = entry
    for offset, line in instructions.items():
        if offset and offset in labels:
            lines.append(labels[offset] + ":")
        if branches.get(offset) in labels:
            line += " ; " + labels[branches[offset]]
        lines.append(line)
    return "\n".join(lines) + "\n"


def extract(path, output, symbol=None, map_path=None):
    data = path.read_bytes()
    try:
        if data.startswith(b"MZ"):
            sections, ranges = pe_sections(data)
        elif data.startswith(b"\x7fELF"):
            sections, ranges = elf_sections(data)
        else:
            raise ValueError("Expected a PE or ELF executable")
    except struct.error as exc:
        raise ValueError("Truncated executable header") from exc
    if not sections:
        raise ValueError("No executable sections found")
    if symbol:
        sections = [select_function(path, sections, ranges, symbol, map_path)]
    if output.suffix.lower() == ".hasm":
        if len(sections) != 1:
            raise ValueError("Use a directory for multiple sections, or select --function")
        paths = [output]
    else:
        paths = [output / (f"{i:02d}-" + re.sub(r"[^a-zA-Z0-9_.-]", "_", s.name.lstrip(".")) + ".hasm")
                 for i, s in enumerate(sections)]
    for section, destination in zip(sections, paths):
        destination.parent.mkdir(parents=True, exist_ok=True)
        text = listing(section, function=bool(symbol))
        if h.assemble(text, destination.parent) != section.data:
            raise ValueError(f"Round-trip verification failed for {section.name}")
        destination.write_text(text, encoding="utf-8")
        print(f"{destination}  {len(section.data)} bytes verified")
