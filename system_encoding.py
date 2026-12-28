"""Canonical x86-64 encodings for workbook entries absent from LLVM."""
import re

from extended import GPR32, GPR64
from transfer_encoding import memory_bytes, read_memory


FIXED = {
    "ccs_encrypt": "f30fa7f0", "ccs_hash": "f30fa6e8",
    "fdisi": "9bdbe1", "feni": "9bdbe0", "fndisi": "dbe1", "fneni": "dbe0",
    "fnsetpm": "dbe4", "fsetpm": "9bdbe4", "getsecq": "480f37", "int1": "f1",
    "mcommit": "f30f01fa", "pcommit": "660faef8", "rdudbg": "0f0e", "udb": "d6",
    "vmgexit": "f30f01d9", "wrudbg": "0f0f", "xsha512": "f30fa6e0",
    "xsha512_alt": "f30fa6d8", "xstore_alt": "f30fa7f8",
}
FIXED = {name: bytes.fromhex(value) for name, value in FIXED.items()}
PREFETCH = ["vprefetchnta", "vprefetch0", "vprefetch1", "vprefetch2",
            "vprefetchenta", "vprefetche0", "vprefetche1", "vprefetche2"]
PREFETCH_VECTOR = {}
for action, group in (("gather", 0), ("scatter", 4)):
    for level, field in (("0", 1), ("1", 2), ("0hint", 0)):
        for suffix in ("dps", "dpd", "qps", "qpd"):
            if level == "0hint" and suffix.startswith("q"):
                continue
            name = f"v{action}pf{level}{suffix}"
            PREFETCH_VECTOR[name] = (group + field, 0xc6 if suffix[0] == "d" else 0xc7,
                                     8 if suffix.endswith("d") else 4, level == "0hint")

SPECIAL = set(FIXED) | set(PREFETCH) | set(PREFETCH_VECTOR) | {
    "clevict0", "clevict1", "delay", "spflt", "undoc", "ud0", "reservednop",
    "pcmpestri64", "pcmpestrm64", "vpcmpestri64", "vpcmpestrm64", "vpcmpltd",
}
PREFIX_BYTES = {value[0] for value in FIXED.values()} | {0x62, 0xc4, 0xc5, 0x66, *range(0x40, 0x50)}
GPR16 = "ax cx dx bx sp bp si di".split() + [f"r{i}w" for i in range(8, 16)]


def vector_prefetch(op, arg, error):
    field, opcode, scale, hint = PREFETCH_VECTOR[op]
    arg = re.sub(r"([1248])\*([yz]mm\d+)", r"\2*\1", arg)
    match = re.fullmatch(r"(?:(?:dword|qword) ptr )?\[(\w+) \+ ([yz]mm)(\d+)(?:\*([1248]))?(?: \+ (-?\d+))?\] \{k([1-7])\}", arg)
    if not match or match[1] not in GPR64:
        raise ValueError(error)
    base, width, index, multiplier, displacement, mask = match.groups()
    if width != ("ymm" if opcode == 0xc6 and scale == 8 and not hint else "zmm"):
        raise ValueError(error)
    b, i, disp = GPR64.index(base), int(index), int(displacement or 0)
    if i >= 32:
        raise ValueError(error)
    mod, tail = 0, b""
    if disp or b & 7 == 5:
        if disp % scale == 0 and -128 <= disp // scale <= 127:
            mod, tail = 1, bytes([(disp // scale) & 255])
        else:
            mod, tail = 2, disp.to_bytes(4, "little", signed=True)
    p0 = 0xf2 ^ ((i & 8) << 3) ^ ((b & 8) << 2)
    p1 = (0x79 if hint else 0x7d) | (0x80 if scale == 8 else 0)
    p2 = (0 if hint else 0x40) | (0 if i & 16 else 8) | int(mask)
    sib = ("1248".index(multiplier or "1") << 6) | ((i & 7) << 3) | (b & 7)
    return bytes([0x62, p0, p1, p2, opcode, (mod << 6) | (field << 3) | 4, sib]) + tail


def encode(op, args, error):
    if op in FIXED:
        return FIXED[op]
    if op in PREFETCH_VECTOR:
        return vector_prefetch(op, args[0], error)
    if op in PREFETCH or op.startswith("clevict"):
        field = PREFETCH.index(op) if op in PREFETCH else 7
        rex, tail, mask = memory_bytes(args[0].removeprefix("byte ptr "), field, 1, error)
        if mask:
            raise ValueError(error)
        prefix = 0x78 if op in PREFETCH else 0x7b if op == "clevict0" else 0x7a
        return bytes([0xc4, 0xe1 ^ (rex << 5), prefix, 0x18 if op in PREFETCH else 0xae]) + tail if rex else bytes([0xc5, prefix | 0x80, 0x18 if op in PREFETCH else 0xae]) + tail
    if op in {"delay", "spflt"}:
        regs = GPR64 if args[0] in GPR64 else GPR32
        if args[0] not in regs:
            raise ValueError(error)
        r = regs.index(args[0])
        prefix = 0x7a if op == "delay" else 0x7b
        if regs is GPR32 and r < 8:
            return bytes([0xc5, prefix | 0x80, 0xae, 0xf0 + r])
        return bytes([0xc4, 0xe1 ^ ((r & 8) << 2), prefix | (0x80 if regs is GPR64 else 0), 0xae, 0xf0 | (r & 7)])
    if op == "vpcmpltd":
        match = re.fullmatch(r"k([0-7])(?: \{k([1-7])\})?", args[0])
        if not match or not all(re.fullmatch(r"zmm\d+", a) for a in args[1:]):
            raise ValueError(error)
        v, rm = int(args[1][3:]), int(args[2][3:])
        return bytes([0x62, 0xf2 ^ ((rm & 16) << 2) ^ ((rm & 8) << 2),
                      1 | ((15 - (v & 15)) << 3), (0 if v & 16 else 8) | int(match[2] or 0),
                      0x74, 0xc0 | (int(match[1]) << 3) | (rm & 7)])
    if op.endswith("64"):
        if not all(re.fullmatch(r"xmm(?:[0-9]|1[0-5])", a) for a in args[:2]) or not args[2].isdigit() or int(args[2]) > 255:
            raise ValueError(error)
        d, rm = int(args[0][3:]), int(args[1][3:])
        rex = ((d & 8) >> 1) | (rm >> 3)
        prefix = bytes([0xc4, 0xe3 ^ (rex << 5), 0xf9]) if op.startswith("v") else bytes([0x66, 0x48 | rex, 0x0f, 0x3a])
        return prefix + bytes([0x61 if "estri" in op else 0x60, 0xc0 | ((d & 7) << 3) | (rm & 7), int(args[2])])
    if op == "ud0" and not args:
        return b"\x0f\xff"
    if op == "undoc" and not args:
        return bytes.fromhex("f30fa6f0")
    a, b = args[::-1] if op == "reservednop" else args
    regs = GPR64 if a in GPR64 else GPR16 if a in GPR16 else GPR32
    if a not in regs or (op == "undoc" and regs is GPR16):
        raise ValueError(error)
    d = regs.index(a)
    if b in regs:
        source = regs.index(b)
        rex = source >> 3
        tail = bytes([0xc0 | ((d & 7) << 3) | (source & 7)])
    else:
        if not b.startswith({16: "word ", 32: "dword ", 64: "qword "}[16 if regs is GPR16 else 32 if regs is GPR32 else 64]):
            raise ValueError(error)
        rex, tail, mask = memory_bytes(b.split(" ptr ")[1], d, 1, error)
        if mask:
            raise ValueError(error)
    rex |= (d & 8) >> 1
    if op == "undoc":
        return bytes([0xc4, 0xe2 ^ (rex << 5), 0xfa if regs is GPR64 else 0x7a, 0xf0]) + tail
    prefix = b"\x66" if regs is GPR16 else b""
    rex |= 8 if regs is GPR64 else 0
    return prefix + (bytes([0x40 | rex]) if rex else b"") + bytes([0x0f, 0xff if op == "ud0" else 0x0d]) + tail


def decode_vector_prefetch(raw):
    if len(raw) < 7 or raw[0] != 0x62 or raw[4] not in (0xc6, 0xc7) or raw[5] & 7 != 4:
        return None
    _, p0, p1, p2, opcode, modrm, sib = raw[:7]
    mod, field = modrm >> 6, (modrm >> 3) & 7
    if mod == 3 or not p2 & 7:
        return None
    scale, hint = (8 if p1 & 0x80 else 4), not bool(p1 & 4)
    op = next((n for n, spec in PREFETCH_VECTOR.items() if spec == (field, opcode, scale, hint)), None)
    if not op:
        return None
    base = GPR64[(sib & 7) | ((~p0 & 0x20) >> 2)]
    index = ((sib >> 3) & 7) | ((~p0 & 0x40) >> 3) | ((~p2 & 8) << 1)
    width = "ymm" if opcode == 0xc6 and scale == 8 and not hint else "zmm"
    size = (0, 1, 4)[mod]
    if len(raw) < 7 + size:
        return None
    disp = int.from_bytes(raw[7:7 + size], "little", signed=True) * (scale if mod == 1 else 1)
    offset = f" + {disp}" if disp else ""
    multiplier = f"{1 << (sib >> 6)}*" if sib >> 6 else ""
    return op, [f"[{base} + {multiplier}{width}{index}{offset}] {{k{p2 & 7}}}"]


def decode(data, offset):
    raw = data[offset:offset + 15]
    for op, encoded in FIXED.items():
        if raw.startswith(encoded):
            return len(encoded), op, []
    if raw.startswith(bytes.fromhex("f30fa6f0")):
        return 4, "undoc", []
    if raw.startswith(b"\x0f\xff") and len(raw) == 2:
        return 2, "ud0", []
    if raw[:1] == b"\x62":
        if len(raw) >= 6 and raw[4] == 0x74 and raw[5] >= 0xc0 and not raw[2] & 4:
            d, v = (raw[5] >> 3) & 7, ((~raw[2] >> 3) & 15) | ((~raw[3] & 8) << 1)
            rm = (raw[5] & 7) | ((~raw[1] & 0x40) >> 2) | ((~raw[1] & 0x20) >> 2)
            dest = f"k{d}" + (f" {{k{raw[3] & 7}}}" if raw[3] & 7 else "")
            candidate = "vpcmpltd", [dest, f"zmm{v}", f"zmm{rm}"]
        else:
            candidate = decode_vector_prefetch(raw)
    elif raw[:1] in (b"\xc4", b"\xc5"):
        short = raw[0] == 0xc5
        pos = 2 if short else 3
        if len(raw) < pos + 2:
            return None
        prefix, code, modrm = raw[pos - 1:pos + 2]
        rex = ((~raw[1] >> 5) & 7) if not short else ((~raw[1] & 0x80) >> 5)
        if code in (0x60, 0x61) and not short and len(raw) >= 6 and modrm >= 0xc0:
            op = "vpcmpestri64" if code == 0x61 else "vpcmpestrm64"
            candidate = op, [f"xmm{((modrm >> 3) & 7) | ((rex & 4) << 1)}",
                             f"xmm{(modrm & 7) | ((rex & 1) << 3)}", str(raw[5])]
        elif code == 0xae and modrm >= 0xf0 and modrm < 0xf8:
            regs = GPR64 if not short and prefix & 0x80 else GPR32
            candidate = ("delay" if prefix & 3 == 2 else "spflt"), [regs[(modrm & 7) | ((rex & 1) << 3)]]
        elif code in (0x18, 0xae) and modrm < 0xc0:
            mem = read_memory(raw[pos + 1:], rex, 1)
            if not mem:
                return None
            op = PREFETCH[(modrm >> 3) & 7] if code == 0x18 else ("clevict0" if prefix & 3 == 3 else "clevict1")
            candidate = op, [mem[1]]
        elif not short and code == 0xf0 and prefix & 3 == 2:
            regs = GPR64 if prefix & 0x80 else GPR32
            reg = regs[((modrm >> 3) & 7) | ((rex & 4) << 1)]
            if modrm >= 0xc0:
                source = regs[(modrm & 7) | ((rex & 1) << 3)]
            else:
                mem = read_memory(raw[4:], rex, 1)
                if not mem:
                    return None
                source = ("qword" if regs is GPR64 else "dword") + " ptr " + mem[1]
            candidate = "undoc", [reg, source]
        else:
            return None
    elif len(raw) >= 7 and raw[0] == 0x66 and 0x48 <= raw[1] <= 0x4f and raw[2:4] == b"\x0f\x3a" and raw[4] in (0x60, 0x61) and raw[5] >= 0xc0:
        op = "pcmpestri64" if raw[4] == 0x61 else "pcmpestrm64"
        candidate = op, [f"xmm{((raw[5] >> 3) & 7) | ((raw[1] & 4) << 1)}",
                         f"xmm{(raw[5] & 7) | ((raw[1] & 1) << 3)}", str(raw[6])]
    else:
        pos = int(raw[:1] == b"\x66")
        rex = 0
        if len(raw) > pos and 0x40 <= raw[pos] <= 0x4f:
            rex = raw[pos] & 15
            pos += 1
        if len(raw) < pos + 3 or raw[pos] != 0x0f or raw[pos + 1] not in (0xff, 0x0d):
            return None
        op = "ud0" if raw[pos + 1] == 0xff else "reservednop"
        modrm = raw[pos + 2]
        if op == "reservednop" and modrm < 0xc0 and (modrm >> 3) & 7 in (0, 1, 2):
            return None
        regs = GPR64 if rex & 8 else GPR16 if raw[0] == 0x66 else GPR32
        reg = regs[((modrm >> 3) & 7) | ((rex & 4) << 1)]
        if modrm >= 0xc0:
            source = regs[(modrm & 7) | ((rex & 1) << 3)]
        else:
            mem = read_memory(raw[pos + 2:], rex, 1)
            if not mem:
                return None
            source = ("qword" if regs is GPR64 else "word" if regs is GPR16 else "dword") + " ptr " + mem[1]
        candidate = op, ([source, reg] if op == "reservednop" else [reg, source])
    if candidate:
        op, args = candidate
        try:
            encoded = encode(op, args, "invalid")
        except ValueError:
            return None
        if raw.startswith(encoded):
            return len(encoded), op, args
    return None
