"""Bulk Hindi formatting for XED forms with a single trailing immediate."""
import ctypes as c
from functools import lru_cache
import re

import xed_address
import xed_codec as xc


class ImmediateLayout(c.Structure):
    _fields_ = [
        ("before", c.c_char_p), ("after", c.c_char_p), ("header", c.c_ubyte * 15),
        ("position", c.c_int), ("width", c.c_int), ("is_signed", c.c_int),
    ]


@lru_cache(maxsize=1)
def library():
    lib = xed_address.library()
    if not lib or not hasattr(lib, "hindi_immediate_dis"):
        return None
    args = [c.POINTER(ImmediateLayout), c.c_char_p, c.c_int, c.c_void_p, c.c_int]
    lib.hindi_immediate_dis.argtypes = args
    lib.hindi_immediate_asm.argtypes = [args[0], c.c_char_p, c.c_void_p, c.c_int]
    return lib


def layout(raw, decoded):
    buf, length, op, form = decoded
    position = xc.get(buf, "POS_IMM")
    width = xc.get(buf, "IMM_WIDTH") // 8
    if op == "jmpabs":
        position = xc.get(buf, "POS_DISP")
        width = 8
    if not position or width not in (1, 2, 4, 8) or position + width != length:
        return None
    zero = raw[:position] + bytes(width)
    anchor = xc.decode(zero)
    if not anchor or anchor[3] != form:
        return None
    line = xc.describe(zero, anchor, explicit=True)
    # A stand-alone zero denotes the literal, including when it precedes a
    # register. Register names, flags and memory expressions have other syntax.
    fields = re.split(r"(?<= )०(?=,|$)", line)
    if len(fields) != 2 or xc.annotated(line) != zero:
        return None
    plan = ImmediateLayout()
    plan.before = fields[0].encode()
    plan.after = (fields[1] + "\n").encode()
    plan.header[:position] = zero[:position]
    plan.position = position
    plan.width = width
    plan.is_signed = xc.get(buf, "IMM0SIGNED")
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
    count = len(data) // (plan.position + plan.width)
    out = c.create_string_buffer(count * (len(plan.before) + len(plan.after) + 61))
    size = lib.hindi_immediate_dis(c.byref(plan), data, len(data), out, len(out))
    return out.raw[:size].decode() if size > 0 else None


def assemble(source):
    lib = library()
    if not lib or len(source) < 512 or "\0" in source or not source.startswith("रूप एक्स-ई-डी-"):
        return None
    first = source.partition("\n")[0]
    if ":" in first.partition(" ")[2].partition(" ")[0]:
        return None
    try:
        raw = xc.annotated(first)
        plan = layout(raw, xc.decode(raw))
    except (ValueError, KeyError, OverflowError):
        return None
    if not plan:
        return None
    out = c.create_string_buffer(15 * (source.count("\n") + 1))
    size = lib.hindi_immediate_asm(c.byref(plan), source.encode(), out, len(out))
    return out.raw[:size] if size > 0 else None
