"""AVX10 conversion and vector forms from the Intel XED operand tables.

Register shapes are listed in VL order. Positive factors divide the vector
width for a memory tuple, negative factors give a fixed scalar byte count.
"""
import re

import forms as f
import hindi as h

GROUPS = {
    ("xx/yy/zz", 1, 0): "vbitrev vunpackb",
    ("xxx/yyy/zzz", 1, 0): "vpinterleavehb vpinterleavehw vpinterleavelb vpinterleavelw vpmldsabflydq",
    ("xx/yx/zy", 2, 0):
        "vcvtbf42hf8 vcvtbf82bf16 vcvthf82bf16",
    ("xx/yy/zz", 0, 0):
        "vcvtbf62hf8 vcvtbf82bf6s vcvthf62hf8 vcvthf82hf6s",
    ("xx/xy/yz", 2, 0):
        "vcvtbf82bf4s vcvthf82bf4s",
    ("xx/yx/zx", 4, 0):
        "vcvtbf82ps vcvthf82ps",
    ("xxx/xyy/xzz", 1, 32):
        "vcvtbiasps2bf8 vcvtbiasps2bf8s vcvtbiasps2hf8 vcvtbiasps2hf8s",
    ("xx/xy/xz", 1, 32):
        "vcvtps2bf8 vcvtps2bf8s vcvtps2hf8 vcvtps2hf8s vcvtrops2hf8 vcvtrops2hf8s",
    ("", -8, 0):
        "vcvttsd2sis vcvttsd2usis",
    ("", -4, 0):
        "vcvttss2sis vcvttss2usis",
    ("xxx/xyy/yzz", 1, 16):
        "vcvt2bf162bf4s vcvt2bf162sns vcvt2bf162uns vcvt2ph2bf4s vcvt2ph2sns vcvt2ph2uns vcvtbiasbf162bf8 vcvtbiasbf162bf8s vcvtbiasbf162hf8 vcvtbiasbf162hf8s",
    ("xxx/yyy/zzz", 1, 16):
        "vcvt2bf162bf8 vcvt2bf162bf8s vcvt2bf162hf8 vcvt2bf162hf8s vcvt2bf162uf8 vcvt2bf162uf8s",
    ("xx/xy/xz", 1, 16):
        "vcvtbf162bf4s vcvtbf162sns vcvtbf162uns vcvtph2bf4s vcvtph2sns vcvtph2uns",
    ("xx/xy/yz", 1, 16):
        "vcvtbf162bf8 vcvtbf162bf8s vcvtbf162hf8 vcvtbf162hf8s vcvtbf162uf8 vcvtbf162uf8s",
    ("xxx/xyy/xzz", 1, 16):
        "vcvtbiasbf162bf4s vcvtbiasph2bf4s",
}
FORMS = {op: (widths.split("/"), factor, broadcast)
         for (widths, factor, broadcast), names in GROUPS.items() for op in names.split()}


def reg_name(value):
    return h.HINDI_REGS[value]


def address_bytes(address, scale, field):
    # Use the standard encoder for all SIB, address-size and displacement cases.
    ins = f.ix.Instruction()
    ins.code = f.ix.Code.MOV_R64_RM64
    ins.op0_register = f.R.RAX
    ins.op1_kind = f.K.MEMORY
    relative = f.memory(ins, "MEM", address, 0)
    if relative is not None:
        ins.memory_displacement = (len(f.encode(ins, 0)) + relative) & f.U64
    elif ins.memory_displ_size == 1 or (ins.memory_base and ins.memory_displ_size):
        value = f.signed(ins.memory_displacement, 32)
        if value % scale == 0 and -128 <= value // scale <= 127:
            ins.memory_displacement = (value // scale) & f.U64
            ins.memory_displ_size = 1
        else:
            ins.memory_displ_size = 4 if f.ix.RegisterExt.is_gpr32(ins.memory_base) else 8
    raw = f.encode(ins, 0)
    pos = raw.index(0x8b)
    rex = raw[pos - 1]
    return raw[:pos - 1], rex, bytes([raw[pos + 1] | ((field & 7) << 3)]) + raw[pos + 2:]


def encode(op, args):
    family, mp, pp, opcode, _ = h.EXTENDED[op]
    widths, factor, bc = FORMS[op]
    args = args.copy()
    immediate = b""
    if mp == 3 and args:
        immediate = bytes([f.number(args.pop())])
    if len(args) != (3 if family.startswith("evex3") or family in ("bfly", "interleave") else 2):
        raise ValueError("गलत संकार्य संख्या")
    mask = 0
    match = re.fullmatch(r"([^ ]+) \{(के-[१-७])\}( \{शून्य\})?", args[0])
    if match:
        if not family.endswith("mask") and family not in ("bitrev", "interleave"):
            raise ValueError("मास्क स्वीकार्य नहीं है")
        args[0] = match[1]
        mask = f.number(match[2].split("-")[1]) | (0x80 if match[3] else 0)
    scalar = family == "evexgpr"
    rev = family == "evexrev"
    rm_index = 0 if rev else len(args) - 1
    mem = "[" in args[rm_index]
    sa = args[-1].endswith(" {अपवाद-रहित}")
    if sa:
        if not scalar or mem:
            raise ValueError("गलत विशेषक")
        args[-1] = args[-1].removesuffix(" {अपवाद-रहित}")
    regs = [h.REGS.get(arg, "") for arg in args]
    if scalar:
        if regs[0] not in h.INTEGER_WIDTHS or h.INTEGER_WIDTHS[regs[0]] not in (32, 64):
            raise ValueError("गलत रजिस्टर")
        reg = f.REG[args[0]]
        d = f.ix.RegisterExt.number(reg)
        pp |= 0x80 if f.ix.RegisterExt.is_gpr64(reg) else 0
        widths = ["gx"]
    else:
        if not all((mem and j == rm_index) or re.fullmatch(r"[xyz]mm\d+", reg) for j, reg in enumerate(regs)):
            raise ValueError("गलत रजिस्टर")
        d = int(regs[-1 if rev else 0][3:])
    matches = [i for i, shape in enumerate(widths)
               if len(shape) == len(args) and all((mem and j == rm_index) or
               (scalar and j == 0) or regs[j].startswith(width + "mm")
               for j, width in enumerate(shape))]
    v = int(regs[1][3:]) if len(args) == 3 else 0
    if not matches or (mem and not factor):
        raise ValueError("गलत आकार")
    prefixes = b""
    if mem:
        address, _, tag = args[rm_index].partition(" {प्रसारण-")
        bits = address.split("[", 1)[0].strip().split()
        size = f.number(bits[0]) if bits and bits[0].isdigit() else None
        if tag:
            count = f.number(tag.removesuffix("}"))
            matches = [i for i in matches if bc and count * bc == 128 << i and size in (None, bc)]
        elif size:
            matches = [i for i in matches if size == (-factor * 8 if scalar else (128 << i) // factor)]
        if len(matches) != 1:
            raise ValueError("स्मृति आकार स्पष्ट करें")
        length = matches[0]
        scale = bc // 8 if tag else -factor if scalar else (16 << length) // factor
        prefixes, rex, tail = address_bytes(address, scale, d)
        rm_bits = ((rex & 1) << 5) | ((rex & 2) << 5)
    else:
        length = matches[0]
        rm = int(regs[rm_index][3:])
        rm_bits = ((rm & 8) << 2) | ((rm & 16) << 2)
        tail = bytes([0xc0 | ((d & 7) << 3) | (rm & 7)])
    p0 = (0xf0 | mp) ^ ((d & 8) << 4) ^ (d & 16) ^ rm_bits
    p1 = pp | 4 | ((15 - (v & 15)) << 3)
    p2 = (length << 5) | (0 if v & 16 else 8) | mask
    if sa or (mem and tag):
        p2 |= 16
    return prefixes + bytes([0x62, p0, p1, p2, opcode]) + tail + immediate


def decode(data, offset):
    raw = data[offset:offset + 15]
    start = 0
    while start < len(raw) and raw[start] in (0x67, 0x26, 0x2e, 0x36, 0x3e, 0x64, 0x65):
        start += 1
    if len(raw) < start + 6 or raw[start] != 0x62:
        return None
    p0, p1, p2, opcode, modrm = raw[start + 1:start + 6]
    if not p1 & 4:
        return None
    for op, (widths, factor, bc) in FORMS.items():
        family, mp, pp, code, _ = h.EXTENDED[op]
        scalar = family == "evexgpr"
        if (p0 & 15, p1 & (3 if scalar else 0x83), opcode) != (mp, pp, code):
            continue
        length = (p2 >> 5) & 3
        if length == 3 or (scalar and length):
            continue
        shape = widths[length] if not scalar else "gx"
        d = ((modrm >> 3) & 7) | ((~p0 & 0x80) >> 4) | (~p0 & 16)
        v = ((~p1 >> 3) & 15) | ((~p2 & 8) << 1)
        rev = family == "evexrev"
        rm_index = 0 if rev else len(shape) - 1
        args = [reg_name(width + "mm" + str(v)) for width in shape if width != "g"]
        if scalar:
            if d > 15:
                continue
            index = (f.R.RAX if p1 & 0x80 else f.R.EAX) + d
            args.insert(0, f.NAMES[index])
        else:
            dest = -1 if rev else 0
            args[dest] = reg_name(shape[dest] + "mm" + str(d))
        size = start + 6
        if modrm >= 0xc0:
            rm = (modrm & 7) | ((~p0 & 0x40) >> 2) | ((~p0 & 0x20) >> 2)
            args[rm_index] = reg_name(shape[rm_index] + "mm" + str(rm))
            if scalar and p2 & 16:
                args[-1] += " {अपवाद-रहित}"
        else:
            if not factor or (p2 & 16 and not bc):
                continue
            scale = bc // 8 if p2 & 16 else -factor if scalar else (16 << length) // factor
            rex = 0x48 | ((~p0 & 0x20) >> 5) | ((~p0 & 0x40) >> 5)
            proxy = raw[:start] + bytes([rex, 0x8b]) + raw[start + 5:]
            ins = f.ix.Decoder(64, proxy).decode()
            if ins.is_invalid:
                continue
            size = ins.len + 3
            if ins.memory_displ_size == 1:
                ins.memory_displacement = (f.signed(ins.memory_displacement, 8) * scale) & f.U64
            address = f.memory_text(ins).split("[", 1)[1]
            segment = f.NAMES[ins.segment_prefix] + ":" if ins.has_segment_prefix else ""
            args[rm_index] = f.digits(scale * 8) + " " + segment + "[" + address
            if p2 & 16:
                args[rm_index] += " {प्रसारण-" + f.digits((16 << length) // scale) + "}"
        if p2 & 7:
            args[0] += " {के-" + f.digits(p2 & 7) + "}" + (" {शून्य}" if p2 & 128 else "")
        if mp == 3:
            if size >= len(raw):
                continue
            args.append(f.digits(raw[size]))
            size += 1
        try:
            if encode(op, args) == raw[:size]:
                return size, op, args
        except (ValueError, OverflowError, IndexError):
            continue
    return None
