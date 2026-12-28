"""Intel XED 64-bit encoding and decoding for forms outside iced-x86."""
import ctypes as c
from functools import lru_cache
import os
from pathlib import Path
import re

import forms as f
import hindi as h

# The public Python exports are provided by XED's --py-export build.
ROOT = Path(__file__).resolve().parent
DLL = Path(os.environ.get("HINDI_XED_LIBRARY", ROOT / ".deps" / "xed.dll"))
NEW = set(h.HINDI_OPS) - set(f.BY_NAME) - {"jz", "jnz"}
FLAGS = {"of": 8, "sf": 4, "zf": 2, "cf": 1}
PREFIX = {"ध्वज-रहित": "NF", "ई-वी-ई-एक्स": "MUST_USE_EVEX", "आर-ई-एक्स-२": "REX2",
          "वी-ई-एक्स-३": "VEX_C4", "परमाणु": "LOCK", "शून्य-विस्तार": "ND"}
# XED has a separate mask operand, even when the instruction uses k0.
MASKED = set("""
    vaddbf16 vbitrev vcmpbf16 vcvt2bf162bf8 vcvt2bf162bf8s vcvt2bf162hf8 vcvt2bf162hf8s
    vcvt2bf162uf8 vcvt2bf162uf8s vcvt2ph2bf8 vcvt2ph2bf8s vcvt2ph2hf8 vcvt2ph2hf8s
    vcvt2ps2phx vcvtbf162bf8 vcvtbf162bf8s vcvtbf162hf8 vcvtbf162hf8s vcvtbf162ibs
    vcvtbf162iubs vcvtbf162uf8 vcvtbf162uf8s vcvtbf42hf8 vcvtbf62hf8 vcvtbf82bf16 vcvtbf82ps
    vcvtbiasbf162bf8 vcvtbiasbf162bf8s vcvtbiasbf162hf8 vcvtbiasbf162hf8s vcvtbiasph2bf8
    vcvtbiasph2bf8s vcvtbiasph2hf8 vcvtbiasph2hf8s vcvtbiasps2bf8 vcvtbiasps2bf8s
    vcvtbiasps2hf8 vcvtbiasps2hf8s vcvthf62hf8 vcvthf82bf16 vcvthf82ph vcvthf82ps vcvtph2bf8
    vcvtph2bf8s vcvtph2hf8 vcvtph2hf8s vcvtph2ibs vcvtph2iubs vcvtps2bf8 vcvtps2bf8s
    vcvtps2hf8 vcvtps2hf8s vcvtps2ibs vcvtps2iubs vcvtrops2hf8 vcvtrops2hf8s vcvttbf162ibs
    vcvttbf162iubs vcvttpd2dqs vcvttpd2qqs vcvttpd2udqs vcvttpd2uqqs vcvttph2ibs vcvttph2iubs
    vcvttps2dqs vcvttps2ibs vcvttps2iubs vcvttps2qqs vcvttps2udqs vcvttps2uqqs vdivbf16
    vdpphps vfmadd132bf16 vfmadd213bf16 vfmadd231bf16 vfmsub132bf16 vfmsub213bf16
    vfmsub231bf16 vfnmadd132bf16 vfnmadd213bf16 vfnmadd231bf16 vfnmsub132bf16 vfnmsub213bf16
    vfnmsub231bf16 vfpclassbf16 vgetexpbf16 vgetmantbf16 vmaxbf16 vminbf16 vminmaxbf16
    vminmaxpd vminmaxph vminmaxps vminmaxsd vminmaxsh vminmaxss vmovrsb vmovrsd vmovrsq
    vmovrsw vmulbf16 vpinterleavehb vpinterleavehw vpinterleavelb vpinterleavelw vpmovssdb
    vrcpbf16 vreducebf16 vrndscalebf16 vrsqrtbf16 vscalefbf16 vsqrtbf16 vsubbf16 vunpackb
""".split())


@lru_cache(maxsize=1)
def library():
    if not DLL.is_file():
        return None
    x = c.CDLL(str(DLL))
    x.xed_get_version.restype = c.c_char_p
    if x.xed_get_version().strip(b'"') != b"v2026.11.29":
        raise ValueError("Intel XED v2026.11.29 चाहिए")
    x.xed_iclass_enum_t2str.restype = c.c_char_p
    x.xed_iform_enum_t2str.restype = c.c_char_p
    x.xed_error_enum_t2str.restype = c.c_char_p
    x.xed_decoded_inst_get_memory_displacement.restype = c.c_int64
    x.xed_tables_init()
    return x


@lru_cache(maxsize=None)
def enum(kind, name):
    spelling = name if kind == "address_width" else name.upper()
    value = getattr(library(), f"str2xed_{kind}_enum_t")(spelling.encode("ascii"))
    if not value:
        raise ValueError("अज्ञात XED मान")
    return value


def request():
    # Oversized, aligned storage for the pinned xed_decoded_inst_t. Only the
    # library accesses the structure. Encoder requests use the same type.
    buf = (c.c_uint64 * 512)()
    state = (c.c_int * 2)(enum("machine_mode", "LONG_64"), enum("address_width", "64b"))
    library().xed_decoded_inst_zero_set_mode(buf, state)
    return buf


def field(buf, name, value):
    library().xed3_set_generic_operand(buf, enum("operand", name), value)


def get(buf, name):
    value = c.c_uint32()
    library().xed3_get_generic_operand(buf, enum("operand", name), c.byref(value))
    return value.value


def decode(data):
    if not library() or not data:
        return None
    x = library()
    buf = request()
    x.xed_decoded_inst_set_input_chip_py(buf, enum("chip", "ALL"))
    if x.xed_decode(buf, bytes(data[:15]), min(15, len(data))):
        return None
    length = x.xed_decoded_inst_get_length_py(buf)
    op = x.xed_iclass_enum_t2str(x.xed_decoded_inst_get_iclass_py(buf)).decode().lower()
    form = x.xed_decoded_inst_get_iform_enum_py(buf)
    name = x.xed_iform_enum_t2str(form).decode()
    if op not in h.HINDI_OPS:
        op = h.SYSTEM_ALIASES.get(op, h.TRANSFER_ALIASES.get(op, op))
    if op not in h.HINDI_OPS:
        return None
    if op not in NEW and not (get(buf, "REX2") or "_APX" in name or get(buf, "NF")):
        return None
    return buf, length, op, form


def encode_request(buf):
    output = c.create_string_buffer(15)
    length = c.c_uint32()
    if library().xed_encode(buf, output, 15, c.byref(length)):
        return None
    return output.raw[:length.value]


def address(text, force32=False):
    match = re.fullmatch(r"([०-९]*)\s*(?:([ऀ-ॿ-]+):)?\[([^\[\]]+)\]", text)
    if not match:
        raise ValueError("गलत पता")
    bits, segment, expression = match.groups()
    if segment and h.REGS.get(segment) not in ("cs", "ds", "es", "fs", "gs", "ss"):
        raise ValueError("गलत खंड")
    width = f.number(bits) if bits else 0
    if width and width % 8:
        raise ValueError("गलत स्मृति आकार")
    expression = h.encode_address(expression, "गलत पता")
    base = index = None
    scale, disp = 1, 0
    for term in expression.split(" + "):
        name, star, factor = term.partition("*")
        if name in h.HINDI_REGS:
            if star or base:
                index = h.HINDI_REGS[name]
                scale = int(factor) if star else 1
            else:
                base = h.HINDI_REGS[name]
        else:
            disp = int(term)
    addr32 = any(h.REGS.get(r) == "eip" or h.INTEGER_WIDTHS.get(h.REGS.get(r)) == 32 for r in (base, index))
    if force32 and (base or index) and not addr32:
        raise ValueError("३२-बिट पता चाहिए")
    addr32 = addr32 or force32
    if not base and not index:
        if not addr32 and 0xffffffff80000000 <= disp <= f.U64:
            disp -= 1 << 64
        elif addr32 and 0x80000000 <= disp <= 0xffffffff:
            disp -= 1 << 32
    return base, index, segment, scale, disp, addr32, width


def memory(buf, value, width, disp_size, op):
    base, index, segment, scale, disp, addr32, size = value
    x = library()
    x.xed_encoder_request_set_effective_address_size(buf, 32 if addr32 else 64)
    x.xed_encoder_request_set_mem0(buf)
    for name, reg in (("base0", base), ("index", index), ("seg0", segment)):
        if reg:
            getattr(x, "xed_encoder_request_set_" + name)(buf, enum("reg", h.REGS[reg]))
    if index:
        x.xed_encoder_request_set_scale(buf, scale)
    if disp or not base or disp_size or base in (h.HINDI_REGS["rip"], h.HINDI_REGS["eip"]):
        if not -(1 << 31) <= disp <= (0xffffffff if addr32 else 0x7fffffff):
            raise ValueError("पता सीमा से बाहर है")
        # A one-byte request takes the encoded byte, not the scaled address delta.
        x.xed_encoder_request_set_memory_displacement(buf, c.c_int64(0 if disp_size == 1 else disp), disp_size or 4)
    if op == "prefetchrst2":
        x.xed_encoder_request_set_memory_operand_length(buf, 64)
    elif size or width:
        x.xed_encoder_request_set_memory_operand_length(buf, (size or width) // 8)


def prepare(text):
    parts = text.split()
    flags = {}
    force32 = False
    while parts and (parts[0] in PREFIX or parts[0] == "पता-३२"):
        prefix = parts.pop(0)
        if prefix == "पता-३२":
            force32 = True
        else:
            flags[PREFIX[prefix]] = 1
    if not parts or parts[0] not in h.OPS:
        raise ValueError("गलत निर्देश")
    op = h.OPS[parts.pop(0)]
    if op not in NEW and not flags and not any(re.search(r"आर-(?:१[६-९]|२[०-९]|३[०१])", a) for a in parts):
        if len(f.split_operands(" ".join(parts))) != h.APX_ARITIES.get(op):
            raise ValueError("XED रूप नहीं है")
    tail = " ".join(parts)
    if op.startswith(("ccmp", "ctest")):
        default, tail = h.conditional_flags(tail, "गलत ध्वज")
        flags["DFV"] = sum(FLAGS.get(k, 0) for k in default[5:-1].split(","))
    args = f.split_operands(tail)
    mask = "k0"
    broadcast = None
    for i, arg in enumerate(args):
        for tag in re.findall(r"\{([^{}]+)\}", arg):
            if tag in h.MASK_REGS and i == 0:
                mask = h.REGS[tag]
            elif tag == "शून्य" and i == 0:
                flags["ZEROING"] = 1
            elif tag == "अपवाद-रहित":
                flags["SAE"] = 1
            elif (op in ("vcvttbf162ibs", "vcvttbf162iubs")
                  and re.fullmatch(r"वैकल्पिक(?:-[०-३])?", tag)):
                flags["BCRC"] = 1
                flags["LLRC"] = f.number(tag.split("-")[1]) if "-" in tag else 2
            elif tag in f.ROUNDING:
                flags.update(SAE=1, ROUNDC=f.ROUNDING[tag])
            elif tag.startswith("प्रसारण-"):
                flags["BCAST"] = 1
                broadcast = f.number(tag.removeprefix("प्रसारण-"))
            else:
                raise ValueError("गलत विशेषक")
        args[i] = re.sub(r"\s*\{[^{}]+\}", "", arg)
    if flags.get("ZEROING") and mask == "k0":
        raise ValueError("मास्क चाहिए")
    if op in MASKED or mask != "k0":
        args.insert(1, h.HINDI_REGS[mask])
    if op in ("bsrmovf", "bsrmovh", "bsrmovl") and "बी-एस-आर-०" not in args:
        args.insert(0, "बी-एस-आर-०")
    if op == "top1pd" and (len(args) != 3 or args[1] not in h.REGS or
                           not re.fullmatch(r"zmm\d+", h.REGS[args[1]]) or int(h.REGS[args[1]][3:]) % 2):
        raise ValueError("सम क्रमांक वाला ज़ेड-एम-एम चाहिए")
    operands = []
    sizes = []
    vectors = []
    for arg in args:
        if arg == "बी-एस-आर-०":
            operands.append("bsr0")
        elif arg in h.REGS:
            reg = h.REGS[arg]
            operands.append(reg)
            if reg in h.INTEGER_WIDTHS:
                sizes.append(h.INTEGER_WIDTHS[reg])
            if reg.startswith(("xmm", "ymm", "zmm")):
                vectors.append({"x": 0, "y": 1, "z": 2}[reg[0]])
        elif "[" in arg:
            operands.append(address(arg, force32))
        else:
            operands.append(f.number(arg))
    width = max(sizes, default=32)
    if not sizes or (op in h.SHIFTS and operands and operands[-1] == "cl" and not isinstance(operands[0], str)):
        width = next((arg[6] for arg in operands if isinstance(arg, tuple) and arg[6] in (8, 16, 32, 64)), 32)
    if op == "crc32" and len(operands) == 2:
        width = operands[1][6] if isinstance(operands[1], tuple) else h.INTEGER_WIDTHS.get(operands[1], width)
    if op.startswith(("tcvtrow", "tilemov")):
        width = 32
    elif op in ("urdmsr", "uwrmsr", "rdmsr", "wrmsrns"):
        width = 64
    vl = max(vectors, default=0)
    if op.startswith("v"):
        for arg in operands:
            if isinstance(arg, tuple) and arg[6] in (128, 256, 512):
                vl = max(vl, {128: 0, 256: 1, 512: 2}[arg[6]])
        if broadcast:
            element = next((arg[6] for arg in operands if isinstance(arg, tuple)), 0)
            if element * broadcast in (128, 256, 512):
                vl = max(vl, {128: 0, 256: 1, 512: 2}[element * broadcast])
    if op.startswith("bsrmov"):
        vl = 2
    if force32 and not any(isinstance(arg, tuple) for arg in operands):
        raise ValueError("स्मृति संकार्य चाहिए")
    return op, operands, flags, width, vl, broadcast

def set_operands(buf, op, operands, width, imm_size, disp_size):
    x = library()
    x.xed_encoder_request_set_iclass(buf, enum("iclass", op))
    x.xed_encoder_request_set_effective_operand_width(buf, width)
    nreg = 0
    for i, arg in enumerate(operands):
        if isinstance(arg, tuple):
            name = "MEM0"
            memory(buf, arg, width if not op.startswith("v") else 0, disp_size, op)
        elif isinstance(arg, int):
            name = "IMM0"
            if op == "jmpabs":
                if not -(1 << 63) <= arg <= f.U64:
                    raise ValueError("संख्या सीमा से बाहर है")
                name = "ABSBR"
                x.xed_encoder_request_set_absbr(buf)
                x.xed_encoder_request_set_branch_displacement(buf, c.c_int64(arg), 8)
            else:
                if not -(1 << (imm_size - 1)) <= arg < 1 << imm_size:
                    raise ValueError("संख्या सीमा से बाहर है")
                x.xed_encoder_request_set_uimm0_bits(buf, c.c_uint64(arg), imm_size)
        else:
            name = "REG" + str(nreg)
            nreg += 1
            x.xed_encoder_request_set_reg(buf, enum("operand", name), enum("reg", arg))
        x.xed_encoder_request_set_operand_order(buf, i, enum("operand", name))


def compressed_displacement(raw, delta):
    """Use XED's tuple scale for this exact instruction, including broadcasts."""
    result = decode(raw)
    if not result or get(result[0], "DISP_WIDTH") != 8:
        return None
    pos = get(result[0], "POS_DISP")
    probe = decode(raw[:pos] + b"\x01" + raw[pos + 1:])
    if not probe:
        return None
    scale = library().xed_decoded_inst_get_memory_displacement(probe[0], 0)
    if scale <= 0 or delta % scale or not -128 <= delta // scale <= 127:
        return None
    return raw[:pos] + bytes([(delta // scale) & 255]) + raw[pos + 1:]


def encode(text, form=None, displacement=None):
    if not library():
        raise ValueError("XED उपलब्ध नहीं है")
    op, operands, flags, width, vl, broadcast = prepare(text)
    if form is not None:
        if not 0 < form < library().xed_iform_enum_t_last():
            raise ValueError("गलत XED रूप")
        name = library().xed_iform_enum_t2str(form).decode()
        if "_APX" in name and op != "jmpabs":
            flags["MUST_USE_EVEX"] = 1
        if op in ("bsrmovh", "bsrmovl") and name.endswith("_BSR0") and operands[0] == "bsr0":
            operands.reverse()
    if op.startswith(("ccmp", "ctest")) or op in ("add", "sub", "adc", "sbb", "and", "or", "xor", "imul"):
        imm_sizes = [8, min(width, 32)] if width > 8 else [8]
    elif op in ("urdmsr", "uwrmsr", "rdmsr", "wrmsrns"):
        imm_sizes = [32]
    elif op == "jmpabs":
        imm_sizes = [64]
    else:
        imm_sizes = [8]
    mem = next((arg for arg in operands if isinstance(arg, tuple)), None)
    disp_sizes = [0]
    if displacement is not None:
        if not mem or displacement not in (0, 1, 4):
            raise ValueError("गलत विस्थापन आकार")
        disp_sizes = [displacement]
    elif mem and mem[0] and mem[0] not in (h.HINDI_REGS["rip"], h.HINDI_REGS["eip"]) and mem[4]:
        disp_sizes = [1, 4]
    if op in h.APX_ARITIES and len(operands) == h.APX_ARITIES[op] and op != "imul":
        flags["ND"] = 1
    if op.startswith("set") and flags.get("ND"):
        flags["MUST_USE_EVEX"] = 1
    for imm_size in imm_sizes:
        for disp_size in disp_sizes:
            buf = request()
            field(buf, "VL", vl)
            for name, value in flags.items():
                field(buf, name, value)
            try:
                set_operands(buf, op, operands, width, imm_size, disp_size)
            except ValueError:
                continue
            raw = encode_request(buf)
            if not raw:
                continue
            if flags.get("BCRC"):
                if raw[0] != 0x62 or mem or vl != 2:
                    continue
                # EVEX.b fixes the vector length at 512. The two L bits can
                # still differ in otherwise equivalent encodings.
                raw = raw[:3] + bytes([(raw[3] & 0x9f) | 0x10 | (flags["LLRC"] << 5)]) + raw[4:]
            if op.startswith("set") and flags.get("ND"):
                evex = int(raw[0] == 0x67)
                if raw[evex] == 0x62:
                    pos = evex + 3
                    raw = raw[:pos] + bytes([raw[pos] | 0x10]) + raw[pos + 1:]
            if mem and disp_size == 1:
                raw = compressed_displacement(raw, mem[4])
                if not raw:
                    continue
            result = decode(raw)
            if not result or result[1] != len(raw) or result[2] != op:
                continue
            # XED normally shortens a shift by one to its implicit-count form.
            if (form is not None and result[3] != form and op in h.SHIFTS
                    and operands[-1] == 1 and not get(result[0], "POS_IMM")):
                pos = get(result[0], "POS_MODRM")
                if pos and raw[pos - 1] in (0xd0, 0xd1) and len(raw) < 15:
                    raw = raw[:pos - 1] + bytes([raw[pos - 1] - 0x10]) + raw[pos:] + b"\x01"
                    result = decode(raw)
                    if not result or result[1] != len(raw) or result[2] != op:
                        continue
            if form is not None and result[3] != form:
                continue
            decoded = result[0]
            if any(get(decoded, name) != value for name, value in flags.items()
                   if name not in ("MUST_USE_EVEX", "VEX_C4", "BCAST")):
                continue
            # Keep /4 as the default so the alternate selector always means /6.
            if op == "shl":
                pos = get(decoded, "POS_MODRM")
                if raw[pos] & 0x38 == 0x30:
                    raw = raw[:pos] + bytes([raw[pos] ^ 0x10]) + raw[pos + 1:]
            if mem:
                if displacement is not None and get(decoded, "DISP_WIDTH") != 8 * displacement:
                    continue
                size = library().xed_decoded_inst_get_memory_operand_length(decoded, 0) * 8
                if mem[6] and mem[6] != size and not (op == "prefetchrst2" and mem[6] == 8):
                    continue
                expected = (64 if op in ("vcvttps2qqs", "vcvttps2uqqs") else 128) << vl
                if broadcast and (not get(decoded, "BCRC") or size * broadcast != expected):
                    continue
                disp = library().xed_decoded_inst_get_memory_displacement(decoded, 0)
                if disp != mem[4] and not (mem[5] and disp & 0xffffffff == mem[4] & 0xffffffff):
                    continue
            return raw
    raise ValueError("XED में गलत संकार्य या विशेषक")

def render(result):
    buf, length, op, form = result
    x = library()
    text = c.create_string_buffer(512)
    if not x.xed_format_context(enum("syntax", "INTEL"), buf, text, len(text), c.c_uint64(0), None, None):
        raise ValueError("XED संकार्य नहीं पढ़ सका")
    raw = text.value.decode("ascii").strip()
    prefixes = []
    if get(buf, "LOCK"):
        prefixes.append("परमाणु")
    if op.startswith(("set", "imul")) and x.xed_decoded_inst_is_apx_zu(buf):
        prefixes.append("शून्य-विस्तार")
    if "{nf}" in raw:
        prefixes.append("ध्वज-रहित")
    if get(buf, "REX2") and op not in ("jmpabs", "popp", "pushp"):
        prefixes.append("आर-ई-एक्स-२")
    if ("_APX" in x.xed_iform_enum_t2str(form).decode() and not prefixes
            and (op not in NEW or op in ("movrs", "tileloaddrs", "tileloaddrst1", "urdmsr", "uwrmsr"))):
        prefixes.append("ई-वी-ई-एक्स")
    # XED can print multiple segment, size and APX prefixes before the mnemonic.
    raw = re.sub(r"\bsetzu", "set", raw).replace("imulzu", "imul")
    mnemonic = re.search(rf"\b{re.escape(op)}\b", raw, re.IGNORECASE)
    if not mnemonic:
        raise ValueError("XED निर्देश नाम नहीं पढ़ सका")
    args = raw[mnemonic.end():].strip()
    default = ""
    if op.startswith(("ccmp", "ctest")):
        args = re.sub(r"^\{dfv=[^}]*\}\s*", "", args)
        dfv = get(buf, "DFV")
        default = "{ध्वज=" + ("+".join(h.HINDI_FLAGS[k] for k, bit in FLAGS.items() if dfv & bit) or "०") + "} "
    args = re.sub(r"^bsr0,\s*", "", args)
    result_args = []
    for arg in f.split_operands(args):
        operand = arg.split("{")[0].strip()
        if "[" in operand:
            size = x.xed_decoded_inst_get_memory_operand_length(buf, 0) * 8
            segment = re.search(r"\b([cdefgs]s):", operand)
            address = operand.partition("[")[2].partition("]")[0]
            address = re.sub(r"0x[0-9a-f]+", lambda m: str(int(m[0], 16)), address)
            address = address.replace("+", " + ").replace("-", " - ").strip()
            address = re.sub(r"(\w+)\*([1248])", r"\2*\1", address)
            if address.startswith("- "):
                address = "-" + address[2:]
            if address.isdigit():
                if x.xed_decoded_inst_get_memop_address_width(buf, 0) == 32:
                    prefixes.append("पता-३२")
                else:
                    address = str(f.signed(int(address), 64))
            address = h.decode_address(address, "XED पता")
            seg = h.HINDI_REGS[segment[1]] + ":" if segment else ""
            word = (f.digits(size) + " " if size and op != "prefetchrst2" else "") + seg + "[" + address + "]"
        elif operand == "bsr0":
            word = "बी-एस-आर-०"
        elif op == "top1pd" and operand.endswith("+1"):
            word = h.HINDI_REGS[operand.removesuffix("+1")]
        elif operand in h.HINDI_REGS:
            word = h.HINDI_REGS[operand]
        elif operand:
            value = int(operand, 0)
            if get(buf, "POS_IMM") and get(buf, "IMM0SIGNED"):
                value = f.signed(value, get(buf, "IMM_WIDTH"))
            word = f.digits(value)
        else:
            word = result_args.pop() if result_args else ""
        for tag in re.findall(r"\{([^{}]+)\}", arg):
            if tag in h.HINDI_REGS:
                word += " {" + h.HINDI_REGS[tag] + "}"
            elif tag == "z":
                word += " {शून्य}"
            elif tag.startswith("1to"):
                word += " {प्रसारण-" + f.digits(int(tag[3:])) + "}"
            elif tag in ("rn-sae", "rd-sae", "ru-sae", "rz-sae", "sae"):
                word += " {" + {"rn-sae": "निकटतम", "rd-sae": "नीचे", "ru-sae": "ऊपर",
                                "rz-sae": "शून्य-की-ओर", "sae": "अपवाद-रहित"}[tag] + "}"
        result_args.append(word)
    if op in ("vcvttbf162ibs", "vcvttbf162iubs") and get(buf, "BCRC") and "[" not in args:
        ll = get(buf, "LLRC")
        suffix = "" if ll == 2 else "-" + f.digits(ll)
        result_args[-1] += " {वैकल्पिक" + suffix + "}"
    return " ".join([*prefixes, h.HINDI_OPS[op], default + ", ".join(result_args)]).strip()


def address_layout(buf):
    """Encoded SIB presence/scale and the four address extension bits."""
    sib = 1 + get(buf, "SIBSCALE") if get(buf, "HAS_SIB") else 0
    extension = sum(get(buf, flag) << i for i, flag in enumerate(("REXB", "REXX", "REXB4", "REXX4")))
    return get(buf, "DISP_WIDTH") // 8, sib, extension


def alternate_opcode(op, opcode, modrm):
    if op.startswith("ctest") and opcode in (0xf6, 0xf7):
        return modrm ^ 0x08
    if op == "shl" and opcode in (0xc0, 0xc1, 0xd0, 0xd1, 0xd2, 0xd3):
        return modrm ^ 0x10
    raise ValueError("गलत वैकल्पिक रूप")


def with_register_alternate(raw):
    original = decode(raw)
    pos = get(original[0], "POS_MODRM")
    if not pos or raw[pos] < 0xc0:
        raise ValueError("गलत वैकल्पिक रूप")
    modified = alternate_opcode(original[2], raw[pos - 1], raw[pos])
    candidate = raw[:pos] + bytes([modified]) + raw[pos + 1:]
    decoded = decode(candidate)
    if not decoded or decoded[3] != original[3] or render(decoded) != render(original):
        raise ValueError("वैकल्पिक रूप और संकार्य में अंतर")
    return candidate


def with_address_layout(raw, sib, extension, order=0, alternate=0):
    """Select an equivalent physical addressing form without changing its operands."""
    if (not 0 <= sib <= 4 or not 0 <= extension < 16 or order not in (0, 1)
            or alternate not in (0, 1)):
        raise ValueError("गलत पता रूप")
    original = decode(raw)
    buf = original[0]
    pos = get(buf, "POS_MODRM")
    if pos < 2:
        raise ValueError("गलत पता रूप")
    header = bytearray(raw[:pos])
    if order:
        if header[:2] != b"\x66\x67":
            raise ValueError("गलत उपसर्ग क्रम")
        header[:2] = b"\x67\x66"
    if pos >= 5 and header[-5] == 0x62:
        header[-4] = (header[-4] & 0x97) | ((~extension & 3) << 5) | ((extension & 4) << 1)
        header[-3] = (header[-3] & 0xfb) | ((~extension & 8) >> 1)
    elif pos >= 4 and header[-4] == 0xc4 and extension < 4:
        header[-3] = (header[-3] & 0x9f) | ((~extension & 3) << 5)
    elif extension != address_layout(buf)[2]:
        raise ValueError("गलत पता विस्तार")
    modrm = raw[pos]
    if alternate:
        # XED accepts both /0 and /1 for CTEST and both /4 and /6 for SHL.
        if original[2] in ("enqcmd", "enqcmds", "movdir64b") and header[:2] == b"\x67\x62":
            header[3] ^= 0x80
        else:
            modrm = alternate_opcode(original[2], header[-1], modrm)
    has_sib = get(buf, "HAS_SIB")
    base = raw[pos + 1] & 7 if has_sib else modrm & 7
    index = raw[pos + 1] & 0x38 if has_sib else 0x20
    if sib:
        header.extend(((modrm & 0xf8) | 4, ((sib - 1) << 6) | index | base))
    else:
        header.append((modrm & 0xf8) | base)
    candidate = bytes(header) + raw[pos + 1 + has_sib:]
    result = decode(candidate)
    if (not result or result[1] != len(candidate) or result[3] != original[3]
            or render(result) != render(original)):
        raise ValueError("पता और रूप में अंतर")
    return candidate


def describe(data, decoded, explicit=False):
    _, length, op, form = decoded
    raw = bytes(data[:length])
    body = render(decoded)
    try:
        canonical = encode(body, form)
        if canonical == raw:
            return ("रूप एक्स-ई-डी-" + f.digits(form) + " " if explicit else "") + body
        if "[" not in body and op.startswith(("ctest", "shl")) and with_register_alternate(canonical) == raw:
            return "रूप एक्स-ई-डी-" + f.digits(form) + ".वैकल्पिक " + body
        if "[" in body:
            size, sib, extension = address_layout(decoded[0])
            fixed = encode(body, form, size)
            if fixed == raw:
                return f"रूप एक्स-ई-डी-{f.digits(form)}.{f.digits(size)} {body}"
            order = int(raw.startswith(b"\x67\x66") and fixed.startswith(b"\x66\x67"))
            alternate = 0
            if op.startswith(("ctest", "shl")):
                requested = raw[get(decoded[0], "POS_MODRM")]
                canonical = fixed[get(decode(fixed)[0], "POS_MODRM")]
                alternate = int((requested & 0x38) != (canonical & 0x38))
            elif op in ("enqcmd", "enqcmds", "movdir64b") and raw.startswith(b"\x67\x62"):
                alternate = int(bool((raw[3] ^ fixed[3]) & 0x80))
            if with_address_layout(fixed, sib, extension, order, alternate) == raw:
                fields = [form, size, sib, extension]
                if order or alternate:
                    fields.append(order)
                if alternate:
                    fields.append(alternate)
                return "रूप एक्स-ई-डी-" + ".".join(map(f.digits, fields)) + " " + body
    except (ValueError, KeyError, OverflowError):
        pass
    # Keep ignored bits or an alternate opcode when XED selects another encoding.
    return "रूप एक्स-ई-डी-" + f.digits(form) + ":" + ".".join(f.digits(n) for n in raw) + " " + body


def annotated(text):
    if not library():
        raise ValueError("XED उपलब्ध नहीं है")
    selector, body = text.removeprefix("रूप एक्स-ई-डी-").split(None, 1)
    spec, sep, extra = selector.partition(":")
    alternate = spec.endswith(".वैकल्पिक")
    if alternate:
        spec = spec.removesuffix(".वैकल्पिक")
    fields = [f.number(n) for n in spec.split(".")]
    if len(fields) not in (1, 2, 4, 5, 6) or ((sep or alternate) and len(fields) != 1) or (sep and alternate):
        raise ValueError("गलत XED रूप")
    form = fields[0]
    if sep:
        if not 1 <= len(extra.split(".")) <= 15:
            raise ValueError("गलत XED विन्यास")
        raw = bytes(f.number(n) for n in extra.split("."))
    else:
        raw = encode(body, form, *fields[1:2])
        if alternate:
            raw = with_register_alternate(raw)
        if len(fields) >= 4:
            raw = with_address_layout(raw, *fields[2:])
    decoded = decode(raw)
    if not decoded or decoded[1] != len(raw) or decoded[3] != form or (sep and render(decoded) != body):
        raise ValueError("XED रूप और संकार्य में अंतर")
    return raw
