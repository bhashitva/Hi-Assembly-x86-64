"""Optional native acceleration of repeated explicit XED forms.

The regular codec handles the first instruction. The native loop handles
subsequent lines with the same literal text and register layout. Other
forms, alternative byte annotations and mixed listings retain the slow path.
"""
import ctypes as c
from functools import lru_cache
import re

import hindi as h
import xed_codec as xc


class Layout(c.Structure):
    _fields_ = [
        ("literal", c.c_char_p * 5), ("names", c.c_char_p * 512),
        ("slots", c.c_int * 4), ("first", c.c_int * 4), ("count", c.c_int * 4),
        ("n", c.c_int), ("mask", c.c_int), ("zero", c.c_int), ("form", c.c_int),
    ]


@lru_cache(maxsize=1)
def library():
    path = xc.DLL.with_name("xed_batch.dll")
    if not path.is_file() or not xc.library():
        return None
    lib = c.CDLL(str(path))
    lib.hindi_xed_dis.argtypes = [c.POINTER(Layout), c.c_char_p, c.c_int, c.c_void_p, c.c_int]
    lib.hindi_xed_asm.argtypes = [c.POINTER(Layout), c.c_char_p, c.c_int, c.c_char_p, c.c_void_p, c.c_int]
    return lib


@lru_cache(maxsize=1)
def vocabulary():
    names = {}
    for reg, name in h.HINDI_REGS.items():
        if reg in h.INTEGER_WIDTHS or reg.startswith(("tmm", "xmm", "ymm", "zmm", "k")):
            names[xc.enum("reg", reg)] = name.encode()
    return names


@lru_cache(maxsize=None)
def group(reg):
    if reg in h.INTEGER_WIDTHS:
        bits = h.INTEGER_WIDTHS[reg]
        options = [r for r, width in h.INTEGER_WIDTHS.items() if width == bits]
    else:
        family = reg.rstrip("0123456789")
        options = [r for r in h.HINDI_REGS if r.rstrip("0123456789") == family]
    values = sorted(xc.enum("reg", r) for r in options)
    if values[-1] - values[0] + 1 != len(values):
        raise ValueError("असमर्थित रजिस्टर समूह")
    return values[0], len(values)


def layout(line, result):
    buf, _, op, form = result
    if ":" in line:
        return None
    if op in xc.MASKED:
        line = re.sub(r" \{के-[१-७]\}(?: \{शून्य\})?", "", line)
    if op in ("movrs", "urdmsr", "uwrmsr", "pop2", "pop2p", "push2", "push2p"):
        return None
    if "[" in line and (not op.startswith("v") or op == "vpmovssdb"):
        return None
    value = Layout()
    value.form = form
    for i, token in vocabulary().items():
        value.names[i] = token
    taken = set()
    if op in xc.MASKED:
        value.mask = xc.enum("operand", "REG1")
        taken.add(value.mask)
        value.zero = int(not op.startswith(("vcmp", "vfpclass")))
    slots = [xc.enum("operand", "REG" + str(i)) for i in range(5)]
    registers = {i: xc.library().xed_decoded_inst_get_reg(buf, i) for i in slots}
    pos = 0
    for match in re.finditer(r"[^ ,{}]+", line):
        if line.rfind("[", 0, match.start()) > line.rfind("]", 0, match.start()):
            continue
        reg = h.REGS.get(match[0])
        if reg is None or (reg == "cl" and op in h.SHIFTS and match.end() == len(line)):
            continue
        number = xc.enum("reg", reg)
        slot = next((k for k, v in registers.items() if k not in taken and v == number), None)
        if slot is None or value.n >= 4:
            return None
        i = value.n
        value.literal[i] = line[pos:match.start()].encode()
        value.slots[i] = slot
        value.first[i], value.count[i] = group(reg)
        value.n += 1
        taken.add(slot)
        pos = match.end()
    if not value.n:
        return None
    value.literal[value.n] = (line[pos:] + "\n").encode()
    return value


def disassemble(data):
    lib = library()
    if not lib or len(data) < 512:
        return None
    result = xc.decode(data[:15])
    if not result:
        return None
    line = xc.describe(data[:15], result, explicit=True)
    plan = layout(line, result)
    if not plan:
        return None
    out = c.create_string_buffer(len(data) * 64)
    size = lib.hindi_xed_dis(c.byref(plan), data, len(data), out, len(out))
    return out.raw[:size].decode() if size > 0 else None


def assemble(source):
    lib = library()
    if not lib or len(source) < 512 or "\0" in source or not source.startswith("रूप एक्स-ई-डी-"):
        return None
    first = source.partition("\n")[0]
    try:
        raw = xc.annotated(first)
        plan = layout(first, xc.decode(raw))
    except (ValueError, KeyError, OverflowError):
        return None
    if not plan:
        return None
    text = source.encode()
    out = c.create_string_buffer((source.count("\n") + 1) * 15)
    size = lib.hindi_xed_asm(c.byref(plan), raw, len(raw), text, out, len(out))
    if size < 0:
        return None
    return out.raw[:size]
