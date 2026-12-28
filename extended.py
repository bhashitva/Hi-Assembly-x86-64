"""Register forms of Knights Corner, ACE and AVX10 instructions missing from LLVM."""
import re

GPR64 = "rax rcx rdx rbx rsp rbp rsi rdi".split() + [f"r{i}" for i in range(8, 16)]
GPR32 = ["e" + reg[1:] for reg in GPR64[:8]] + [reg + "d" for reg in GPR64[8:]]
VEX_FAMILIES = {"kmask2", "kconcat", "kextract", "tzcnti", "kmov"}
EVEX_MOVES = {"bfly", "bitrev", "interleave"}


def conversion_registers(family, args, error):
    """XED assigns conversion operands to ModRM.R, ModRM.B and optionally V."""
    scalar = family == "evexgpr"
    narrow = family.startswith("evexrev")
    if scalar:
        if args[0] not in GPR32 + GPR64 or not re.fullmatch(r"xmm\d+", args[1]):
            raise ValueError(error)
        regs = GPR64 if args[0] in GPR64 else GPR32
        return regs.index(args[0]), 0, int(args[1][3:]), 0x80 if regs is GPR64 else 0
    if not all(re.fullmatch(r"[xyz]mm\d+", a) for a in args):
        raise ValueError(error)
    d, rm = int(args[0][3:]), int(args[-1][3:])
    v = int(args[1][3:]) if len(args) == 3 else 0
    source_width = args[-1][:3]
    if len(args) == 3 and args[1][:3] != source_width:
        raise ValueError(error)
    if args[0][:3] != source_width and args[0][:3] != "xmm":
        raise ValueError(error)
    if narrow:
        d, rm = rm, d
    return d, v, rm, {"xmm": 0, "ymm": 0x20, "zmm": 0x40}[source_width]


def encode_vex(family, opcode, args, error):
    def mask(reg):
        if not re.fullmatch(r"k[0-7]", reg):
            raise ValueError(error)
        return int(reg[1])

    if family == "kextract":
        if args[1] not in GPR64 or not args[2].isdigit() or int(args[2]) > 255:
            raise ValueError(error)
        source = GPR64.index(args[1])
        return bytes([0xc4, 0xe3 ^ ((source & 8) << 2), 0x79, opcode,
                      0xc0 | (mask(args[0]) << 3) | (source & 7), int(args[2])])
    if family == "tzcnti":
        regs = GPR64 if args[0] in GPR64 else GPR32
        if any(reg not in regs for reg in args):
            raise ValueError(error)
        dest, source = map(regs.index, args)
        modrm = 0xc0 | ((dest & 7) << 3) | (source & 7)
        if regs is GPR32 and source < 8:
            return bytes([0xc5, 0xfb ^ ((dest & 8) << 4), opcode, modrm])
        p0 = 0xe1 ^ ((dest & 8) << 4) ^ ((source & 8) << 2)
        return bytes([0xc4, p0, 0xfb if regs is GPR64 else 0x7b, opcode, modrm])
    if family == "kmov" and (args[0] in GPR32 or args[1] in GPR32):
        if args[0] in GPR32:
            dest, source, opcode = GPR32.index(args[0]), mask(args[1]), 0x93
        else:
            dest, source, opcode = mask(args[0]), GPR32.index(args[1]), 0x92
        modrm = 0xc0 | ((dest & 7) << 3) | (source & 7)
        if source >= 8:
            return bytes([0xc4, 0xc1, 0x78, opcode, modrm])
        return bytes([0xc5, 0xf8 ^ ((dest & 8) << 4), opcode, modrm])
    if family == "kconcat":
        if args[0] not in GPR64:
            raise ValueError(error)
        dest, v = GPR64.index(args[0]), mask(args[1])
    else:
        dest, v = mask(args[0]), 0
    prefix = (0xf8 ^ ((dest & 8) << 4)) - (v << 3)
    return bytes([0xc5, prefix, opcode, 0xc0 | ((dest & 7) << 3) | mask(args[-1])])


def decode_vex(table, raw):
    if len(raw) < 4 or raw[0] not in (0xc4, 0xc5):
        return None
    short = raw[0] == 0xc5
    start = 2 if short else 3
    if len(raw) <= start + 1 or raw[start + 1] < 0xc0:
        return None
    prefix, opcode, modrm = raw[start - 1:start + 2]
    d = ((modrm >> 3) & 7) | ((~raw[1] & 0x80) >> 4)
    rm = (modrm & 7) | (0 if short else (~raw[1] & 0x20) >> 2)
    for op, spec in table.items():
        family = spec[0]
        if family not in VEX_FAMILIES or (spec[3] != opcode and not (family == "kmov" and opcode in (0x92, 0x93))):
            continue
        if family == "kextract" and len(raw) >= 6:
            args = [f"k{d}", GPR64[rm], str(raw[5])]
        elif family == "tzcnti":
            regs = GPR64 if not short and prefix & 0x80 else GPR32
            args = [regs[d], regs[rm]]
        elif family == "kconcat":
            args = [GPR64[d], f"k{(~prefix >> 3) & 15}", f"k{rm}"]
        elif family == "kmov" and opcode == 0x92:
            args = [f"k{d}", GPR32[rm]]
        elif family == "kmov" and opcode == 0x93:
            args = [GPR32[d], f"k{rm}"]
        elif family in {"kmask2", "kmov"}:
            args = [f"k{d}", f"k{rm}"]
        else:
            continue
        try:
            encoded = encode_vex(family, opcode, args, "invalid")
        except ValueError:
            continue
        if raw.startswith(encoded):
            return len(encoded), op, args
    return None


def encode(spec, args, error):
    family, opcode_map, prefix, opcode, alignment = spec
    if family in VEX_FAMILIES:
        return encode_vex(family, opcode, args, error)
    dest = args[0]
    mask = 0
    if (family in {"knc", "kmask", "kunary", "bitrev", "interleave"} or family.endswith("mask")) and " {" in dest:
        masked = re.fullmatch(r"([xyz]mm\d+) \{k([1-7])\}( \{z\})?", dest)
        if not masked:
            raise ValueError(error)
        dest, mask = masked[1], int(masked[2])
        if masked[3]:
            if family not in {"bitrev", "interleave"} and not family.endswith("mask"):
                raise ValueError(error)
            mask |= 0x80
    if family.startswith("evex"):
        d, v, rm, length = conversion_registers(family, [dest, *args[1:]], error)
        if family == "evexgpr":
            prefix |= length
            length = 0
    elif family == "ace":
        if not dest.startswith("tmm") or not all(a.startswith("zmm") for a in args[1:3]):
            raise ValueError(error)
        d, rm, v = int(dest[3:]), int(args[1][3:]), int(args[2][3:])
        if rm % alignment:
            raise ValueError(error)
        length = 0x40
    elif family in EVEX_MOVES:
        sources = args[1:2] if family == "bitrev" else args[1:3]
        if not re.fullmatch(r"[xyz]mm\d+", dest) or any(not a.startswith(dest[:3]) for a in sources):
            raise ValueError(error)
        d, rm = int(dest[3:]), int(sources[-1][3:])
        v = 0 if family == "bitrev" else int(sources[0][3:])
        length = {"x": 0, "y": 0x20, "z": 0x40}[dest[0]]
    else:
        source = args[-2] if opcode_map == 3 else args[-1]
        if not dest.startswith("zmm") or not source.startswith("zmm"):
            raise ValueError(error)
        d, rm = int(dest[3:]), int(source[3:])
        if family == "kunary":
            v = 0
        elif family == "kmask" and args[1].startswith("k"):
            v = int(args[1][1:])
        elif family == "knc" and args[1].startswith("zmm"):
            v = int(args[1][3:])
        else:
            raise ValueError(error)
        length = 0
    # R, X, B, R' and V' hold inverted high register bits.
    p0 = 0xf0 | opcode_map
    p0 ^= ((d & 8) << 4) | ((rm & 16) << 2) | ((rm & 8) << 2) | (d & 16)
    p1 = prefix | ((15 - (v & 15)) << 3)
    if family == "ace" or family in EVEX_MOVES or family.startswith("evex"):
        p1 |= 4
    p2 = length | (0 if v & 16 else 8) | mask
    raw = bytes([0x62, p0, p1, p2, opcode, 0xc0 | ((d & 7) << 3) | (rm & 7)])
    if opcode_map == 3:
        if not args[-1].isdigit() or int(args[-1]) > 255:
            raise ValueError(error)
        raw += bytes([int(args[-1])])
    return raw


def decode(table, data, offset):
    raw = data[offset:offset + 7]
    if raw[:1] in (b"\xc4", b"\xc5"):
        return decode_vex(table, raw)
    if len(raw) < 6 or raw[0] != 0x62 or raw[5] < 0xc0:
        return None
    _, p0, p1, p2, opcode, modrm = raw[:6]
    for op, spec in table.items():
        family, opcode_map, prefix, code, _ = spec
        if family == "evexgpr":
            prefix |= p1 & 0x80
        if (p0 & 15, p1 & 0x83, opcode) != (opcode_map, prefix, code):
            continue
        if bool(p1 & 4) != (family == "ace" or family in EVEX_MOVES or family.startswith("evex")):
            continue
        d = ((modrm >> 3) & 7) | ((~p0 & 0x80) >> 4) | (~p0 & 16)
        rm = (modrm & 7) | ((~p0 & 0x40) >> 2) | ((~p0 & 0x20) >> 2)
        v = ((~p1 >> 3) & 15) | ((~p2 & 8) << 1)
        if family == "evexgpr":
            regs = GPR64 if p1 & 0x80 else GPR32
            if d >= len(regs):
                return None
            args = [regs[d], f"xmm{rm}"]
        elif family.startswith("evex"):
            width = {0: "xmm", 0x20: "ymm", 0x40: "zmm"}.get(p2 & 0x60)
            if not width:
                return None
            if family.startswith("evexrev"):
                d, rm = rm, d
            dest = width + str(d)
            if p2 & 7:
                dest += f" {{k{p2 & 7}}}" + (" {z}" if p2 & 0x80 else "")
            args = [dest, width + str(rm)]
            if family.startswith("evex3"):
                args.insert(1, width + str(v))
        elif family == "ace":
            args = [f"tmm{d}", f"zmm{rm}", f"zmm{v}"]
        elif family in EVEX_MOVES:
            width = {0: "xmm", 0x20: "ymm", 0x40: "zmm"}.get(p2 & 0x60)
            if not width:
                return None
            dest = width + str(d)
            if p2 & 7:
                dest += f" {{k{p2 & 7}}}" + (" {z}" if p2 & 0x80 else "")
            args = [dest, width + str(rm)]
            if family == "bfly":
                args.append(width + str(v))
            elif family == "interleave":
                args.insert(1, width + str(v))
        else:
            dest = f"zmm{d}" + (f" {{k{p2 & 7}}}" if p2 & 7 else "")
            args = [dest, f"zmm{rm}"]
            if family != "kunary":
                args.insert(1, f"k{v}" if family == "kmask" else f"zmm{v}")
        if opcode_map == 3:
            if len(raw) < 7:
                return None
            args.append(str(raw[6]))
        try:
            encoded = encode(spec, args, "invalid")
        except ValueError:
            return None
        if raw.startswith(encoded):
            return len(encoded), op, args
    return None
