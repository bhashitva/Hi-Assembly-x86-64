"""Transfer encodings that LLVM 23 does not provide."""
import re

from extended import GPR64


# MVEX memory forms with the identity conversion.
MVEX = {
    "vmovnrapd": (0x1, 0xfa, 0x29, 0, 64),
    "vmovnraps": (0x1, 0x7b, 0x29, 0, 64),
    "vmovnrngoapd": (0x1, 0xfa, 0x29, 0x80, 64),
    "vmovnrngoaps": (0x1, 0x7b, 0x29, 0x80, 64),
}
for stem, prefix in (("vloadunpack", 0x78), ("vpackstore", 0x79)):
    for part, code in (("l", 0xd0), ("h", 0xd4)):
        for suffix, extra, width in (("d", 0, 4), ("q", 0, 8), ("ps", 1, 4), ("pd", 1, 8)):
            MVEX[stem + part + suffix] = (2, prefix | (0x80 if width == 8 else 0), code + extra, 0, width)

SPECIAL = set(MVEX) | {"bndmov", "bndldx", "bndstx", "bndcl", "bndcn", "bndcu", "bndmk", "fstpnce", "tilemovcol",
                       "vpmovssdb", "bsrinit", "bsrmovf", "bsrmovh", "bsrmovl"}
PREFIX_BYTES = {0x62, 0xc4, 0xc5, 0xd9, 0x0f, 0x66, 0x41, 0x42, 0x43, 0xf2, 0xf3}
BOUND_OPCODES = {
    "bndcl": (0xf3, 0x1a), "bndcu": (0xf2, 0x1a),
    "bndcn": (0xf2, 0x1b), "bndmk": (0xf3, 0x1b),
}


def memory_bytes(text, reg, scale, error):
    match = re.fullmatch(r"(?:(?:qword|xmmword|zmmword) ptr )?\[(\w+)(?: \+ ([a-z]\w*))?(?: \+ (-?\d+))?\](?: \{k([1-7])\})?", text)
    if not match or match[1] not in GPR64 or (match[2] and match[2] not in GPR64):
        raise ValueError(error)
    base = GPR64.index(match[1])
    index = GPR64.index(match[2]) if match[2] else 4
    if match[2] and index == 4:
        raise ValueError(error)
    disp = int(match[3] or 0)
    mod = 0
    tail = b""
    if disp or base & 7 == 5:
        if disp % scale == 0 and -128 <= disp // scale <= 127:
            mod, tail = 1, bytes([(disp // scale) & 255])
        else:
            mod, tail = 2, disp.to_bytes(4, "little", signed=True)
    sib = index != 4 or base & 7 == 4
    modrm = (mod << 6) | ((reg & 7) << 3) | (4 if sib else base & 7)
    if sib:
        tail = bytes([((index & 7) << 3) | (base & 7)]) + tail
    rex = ((index & 8) >> 2) | (base >> 3)
    return rex, bytes([modrm]) + tail, int(match[4] or 0)


def read_memory(raw, rex, scale):
    if not raw or raw[0] >= 0xc0:
        return None
    mod, base = raw[0] >> 6, raw[0] & 7
    cursor = 1
    index = ""
    if base == 4:
        if len(raw) < 2 or raw[1] & 0xc0:
            return None
        base = raw[1] & 7
        idx = ((raw[1] >> 3) & 7) | ((rex & 2) << 2)
        if idx != 4:
            index = " + " + GPR64[idx]
        cursor += 1
    if mod == 0 and base == 5:
        return None
    size = (0, 1, 4)[mod]
    if len(raw) < cursor + size:
        return None
    disp = int.from_bytes(raw[cursor:cursor + size], "little", signed=True)
    if mod == 1:
        disp *= scale
    offset = f" + {disp}" if disp else ""
    return cursor + size, f"[{GPR64[base | ((rex & 1) << 3)]}{index}{offset}]"


def encode(op, args, error, store_form=False):
    if op == "fstpnce":
        if not re.fullmatch(r"st\([0-7]\)", args[0]):
            raise ValueError(error)
        return bytes([0xd9, 0xd8 + int(args[0][3])])
    if op == "bsrinit":
        return bytes.fromhex("c4e2fb49c0")
    if op.startswith("bnd"):
        store = op == "bndstx" or (op == "bndmov" and ("[" in args[0] or store_form))
        reg, other = args[::-1] if store else args
        if not re.fullmatch(r"bnd[0-3]", reg):
            raise ValueError(error)
        d = int(reg[-1])
        prefix = b"\x66" if op == "bndmov" else b""
        opcode = bytes([0x0f, 0x1b if store else 0x1a])
        if op in BOUND_OPCODES:
            lead, code = BOUND_OPCODES[op]
            prefix, opcode = bytes([lead]), bytes([0x0f, code])
            if op != "bndmk" and other in GPR64:
                source = GPR64.index(other)
                return prefix + (b"\x41" if source >= 8 else b"") + opcode + bytes([0xc0 | (d << 3) | (source & 7)])
        if op == "bndmov" and re.fullmatch(r"bnd[0-3]", other):
            return prefix + opcode + bytes([0xc0 | (d << 3) | int(other[-1])])
        rex, tail, mask = memory_bytes(other, d, 1, error)
        expected = "xmmword " if op == "bndmov" else "qword " if op in BOUND_OPCODES else None
        if mask or (" ptr " in other and (not expected or not other.startswith(expected))):
            raise ValueError(error)
        return prefix + (bytes([0x40 | rex]) if rex else b"") + opcode + tail
    if op in MVEX:
        load = op.startswith("vload")
        reg, memory = args if load else args[::-1]
        if not re.fullmatch(r"zmm\d+(?: \{k[1-7]\})?", reg):
            raise ValueError(error)
        d = int(reg.split()[0][3:])
        mp, p1, code, hint, scale = MVEX[op]
        rex, tail, mask = memory_bytes(memory, d, scale, error)
        if load:
            if mask:
                raise ValueError(error)
            mask = int(reg[-2]) if "{" in reg else 0
        elif "{" in reg:
            raise ValueError(error)
        p0 = (0xf0 | mp) ^ ((d & 8) << 4) ^ (d & 16) ^ (rex << 5)
        return bytes([0x62, p0, p1, hint | 8 | mask, code]) + tail
    if op == "tilemovcol":
        if not re.fullmatch(r"tmm[0-7]", args[0]) or not re.fullmatch(r"zmm\d+", args[1]) or not args[2].isdigit():
            raise ValueError(error)
        d, rm = int(args[0][3:]), int(args[1][3:])
        p0 = 0xf3 ^ ((rm & 16) << 2) ^ ((rm & 8) << 2)
        return bytes([0x62, p0, 0xfd, 0x48, 0x2f, 0xc0 | (d << 3) | (rm & 7), int(args[2])])
    if op == "vpmovssdb":
        if not re.fullmatch(r"xmm\d+", args[0]) or not re.fullmatch(r"[xyz]mm\d+", args[1]):
            raise ValueError(error)
        rm, d = int(args[0][3:]), int(args[1][3:])
        p0 = 0xf2 ^ ((d & 8) << 4) ^ (d & 16) ^ ((rm & 16) << 2) ^ ((rm & 8) << 2)
        p2 = {"x": 8, "y": 0x28, "z": 0x48}[args[1][0]]
        return bytes([0x62, p0, 0x7e, p2, 0x41, 0xc0 | ((d & 7) << 3) | (rm & 7)])
    if not all(re.fullmatch(r"zmm\d+", arg) for arg in args):
        raise ValueError(error)
    v = int(args[0][3:]) if op == "bsrmovf" else 0
    rm = int(args[-1][3:])
    p0 = 0xf6 ^ ((rm & 16) << 2) ^ ((rm & 8) << 2)
    p1 = 0x84 | ((15 - (v & 15)) << 3) | {"bsrmovh": 3, "bsrmovl": 2, "bsrmovf": 0}[op]
    return bytes([0x62, p0, p1, 0x40 if v & 16 else 0x48, 0x95, 0xc0 | (rm & 7)])


def decode(data, offset):
    raw = data[offset:offset + 12]
    if raw.startswith(b"\xd9") and len(raw) >= 2 and 0xd8 <= raw[1] <= 0xdf:
        return 2, "fstpnce", [f"st({raw[1] - 0xd8})"]
    if raw.startswith(bytes.fromhex("c4e2fb49c0")):
        return 5, "bsrinit", []
    if raw and raw[0] in (0x66, 0x0f, 0x41, 0x42, 0x43, 0xf2, 0xf3):
        pos = int(raw[0] in (0x66, 0xf2, 0xf3))
        rex = 0
        if len(raw) > pos and 0x41 <= raw[pos] <= 0x43:
            rex = raw[pos] & 3
            pos += 1
        if len(raw) < pos + 3 or raw[pos] != 0x0f or raw[pos + 1] not in (0x1a, 0x1b):
            return None
        modrm = raw[pos + 2]
        if modrm & 0x20:
            return None
        store = raw[pos + 1] == 0x1b and raw[0] not in (0xf2, 0xf3)
        op = "bndmov" if raw[0] == 0x66 else ("bndstx" if store else "bndldx")
        if raw[0] in (0xf2, 0xf3):
            op = next(name for name, code in BOUND_OPCODES.items() if code == (raw[0], raw[pos + 1]))
        reg = f"bnd{(modrm >> 3) & 3}"
        if modrm >= 0xc0:
            if op in BOUND_OPCODES and op != "bndmk" and rex <= 1:
                return pos + 3, op, [reg, GPR64[(modrm & 7) | (rex << 3)]]
            if op != "bndmov" or modrm & 4 or rex:
                return None
            length, other = 1, f"bnd{modrm & 3}"
        else:
            mem = read_memory(raw[pos + 2:], rex, 1)
            if not mem:
                return None
            length, other = mem
            if op == "bndmov":
                other = "xmmword ptr " + other
            elif op in BOUND_OPCODES:
                other = "qword ptr " + other
        return pos + 2 + length, op, [other, reg] if store else [reg, other]
    if len(raw) < 6 or raw[0] != 0x62:
        return None
    _, p0, p1, p2, opcode, modrm = raw[:6]
    d = ((modrm >> 3) & 7) | ((~p0 & 0x80) >> 4) | (~p0 & 16)
    rm = (modrm & 7) | ((~p0 & 0x40) >> 2) | ((~p0 & 0x20) >> 2)
    if modrm < 0xc0:
        for op, (mp, prefix, code, hint, scale) in MVEX.items():
            if (p0 & 15, p1, opcode, p2 & 0xf8) != (mp, prefix, code, hint | 8):
                continue
            mem = read_memory(raw[5:], (~p0 >> 5) & 3, scale)
            if not mem:
                return None
            size, address = mem
            mask = f" {{k{p2 & 7}}}" if p2 & 7 else ""
            args = [f"zmm{d}" + mask, address] if op.startswith("vload") else [address + mask, f"zmm{d}"]
            return 5 + size, op, args
        return None
    if (p0 & 15, p1, opcode) == (3, 0xfd, 0x2f) and len(raw) >= 7:
        op, args = "tilemovcol", [f"tmm{d}", f"zmm{rm}", str(raw[6])]
    elif (p0 & 15, p1, opcode) == (2, 0x7e, 0x41) and p2 in (8, 0x28, 0x48):
        width = {8: "xmm", 0x28: "ymm", 0x48: "zmm"}[p2]
        op, args = "vpmovssdb", [f"xmm{rm}", width + str(d)]
    elif (p0 & 15, opcode, d) == (6, 0x95, 0) and p1 & 3 in (0, 2, 3):
        op = {0: "bsrmovf", 2: "bsrmovl", 3: "bsrmovh"}[p1 & 3]
        v = ((~p1 >> 3) & 15) | ((~p2 & 8) << 1)
        args = ([f"zmm{v}"] if op == "bsrmovf" else []) + [f"zmm{rm}"]
    else:
        return None
    if d >= 8 and op == "tilemovcol":
        return None
    encoded = encode(op, args, "invalid")
    if raw.startswith(encoded):
        return len(encoded), op, args
    return None
