"""Optional bulk address formatter for repeated EVEX forms."""
import ctypes as c
from functools import lru_cache

import hindi as h
import xed_codec as xc
import forms as f


class AddressLayout(c.Structure):
    _fields_ = [
        ("selector", c.c_char_p), ("before", c.c_char_p), ("after", c.c_char_p), ("suffix", c.c_char_p),
        ("registers", c.c_char_p * 66), ("digit", c.c_char_p * 10),
        ("header", c.c_ubyte * 5), ("tail", c.c_ubyte * 8),
        ("reg_bits", c.c_ubyte), ("tail_len", c.c_ubyte),
        ("form", c.c_int), ("tuple", c.c_int),
    ]


@lru_cache(maxsize=1)
def library():
    path = xc.DLL.with_name("xed_address.dll")
    if not path.is_file() or not xc.library():
        return None
    lib = c.CDLL(str(path))
    if not hasattr(lib, "hindi_address_version") or lib.hindi_address_version() != 2:
        return None
    lib.hindi_address_dis.argtypes = [c.POINTER(AddressLayout), c.c_char_p, c.c_int, c.c_void_p, c.c_int]
    lib.hindi_address_asm.argtypes = [c.POINTER(AddressLayout), c.c_char_p, c.c_void_p, c.c_int]
    return lib


def layout(raw, decoded):
    buf, size, op, form = decoded
    pos = xc.get(buf, "POS_MODRM")
    if pos not in (5, 6) or raw[pos - 5:pos - 4] != b"\x62":
        return None
    if pos == 6 and raw[0] != 0x67:
        return None
    # The batch formatter adds the absolute-address override per line.
    body = xc.render(decoded).replace("पता-३२ ", "", 1)
    before, _, tail = body.partition("[")
    if not tail or ":" in before:
        return None
    after = "]" + tail.partition("]")[2]
    width, sib, _ = xc.address_layout(buf)
    imm = raw[pos + 1 + bool(sib) + width:size]
    if len(imm) > 8:
        return None
    # The tuple multiplier belongs to the instruction, including any broadcast.
    # Recover it from an otherwise identical form with a one-byte displacement.
    probe = bytearray(raw[pos - 5:pos])
    probe[1] = (probe[1] | 0x60) & ~8
    probe[2] |= 4
    probe.extend(((raw[pos] & 0x38) | 0x44, 0x20, 1))
    variant = xc.decode(bytes(probe) + imm)
    if not variant or variant[3] != form:
        return None
    scale = xc.library().xed_decoded_inst_get_memory_displacement(variant[0], 0)
    if scale <= 0:
        return None
    plan = AddressLayout()
    plan.selector = ("रूप एक्स-ई-डी-" + f.digits(form)).encode()
    alternate = (op.startswith("ctest") and raw[pos - 1] in (0xf6, 0xf7) and raw[pos] & 0x38 == 8
                 or op == "shl" and raw[pos] & 0x38 == 0x30
                 or op in ("enqcmd", "enqcmds", "movdir64b") and pos == 6 and raw[3] & 0x80)
    plan.suffix = ".०.१ ".encode() if alternate else b" "
    plan.before = (before + "[").encode()
    plan.after = (after + "\n").encode()
    for name in h.ADDRESS_REGS:
        reg = xc.enum("reg", name) - xc.enum("reg", "rax")
        plan.registers[reg] = h.HINDI_REGS[name].encode()
    for name, width in h.INTEGER_WIDTHS.items():
        if width == 32:
            reg = xc.enum("reg", name) - xc.enum("reg", "eax")
            plan.registers[32 + reg] = h.HINDI_REGS[name].encode()
    plan.registers[64] = h.HINDI_REGS["rip"].encode()
    plan.registers[65] = h.HINDI_REGS["eip"].encode()
    for i in range(10):
        plan.digit[i] = f.digits(i).encode()
    plan.header[:] = raw[pos - 5:pos]
    plan.reg_bits = raw[pos] & 0x38
    plan.tail[:len(imm)] = imm
    plan.tail_len = len(imm)
    plan.form = form
    plan.tuple = scale
    return plan


def disassemble(data):
    lib = library()
    if not lib or len(data) < 512:
        return None
    decoded = xc.decode(data[:15])
    if not decoded:
        return None
    plan = layout(data[:15], decoded)
    if not plan:
        return None
    out = c.create_string_buffer(len(data) * 80)
    size = lib.hindi_address_dis(c.byref(plan), data, len(data), out, len(out))
    return out.raw[:size].decode() if size > 0 else None


def assemble(source):
    lib = library()
    if not lib or "\0" in source or len(source) < 512 or not source.startswith("रूप एक्स-ई-डी-"):
        return None
    first = source.partition("\n")[0]
    if "[" not in first or first.partition(" ")[2].partition(" ")[0].count(".") not in (3, 5):
        return None
    try:
        raw = xc.annotated(first)
        plan = layout(raw, xc.decode(raw))
    except (ValueError, KeyError, OverflowError):
        return None
    if not plan:
        return None
    out = c.create_string_buffer(15 * (source.count("\n") + 1))
    size = lib.hindi_address_asm(c.byref(plan), source.encode(), out, len(out))
    return out.raw[:size] if size > 0 else None
