"""Structured x86-64 operands and exact encoding selection using iced-x86."""
from collections import defaultdict
from pathlib import Path
import re
import sys

# A workspace-local installation is also supported on Windows.
local = Path(__file__).with_name(".deps")
if local.is_dir():
    sys.path.insert(0, str(local))
import iced_x86 as ix

import hindi as h

K = ix.OpKind
R = ix.Register
D = ix.DecoderOptions
U64 = (1 << 64) - 1
REGISTERS = {name.lower(): value for name, value in vars(R).items() if name.isupper()}
for index in range(8, 16):
    REGISTERS[f"r{index}b"] = REGISTERS[f"r{index}l"]
NAMES = {value: h.register_name(name) for name, value in REGISTERS.items()}
NAMES.update({REGISTERS[name]: text for name, text in h.HINDI_REGS.items() if name in REGISTERS})
REG = {name: number for number, name in NAMES.items()}
REG.update({name: REGISTERS[reg] for name, reg in h.REGS.items() if reg in REGISTERS})
MNEMONICS = {value: name.lower() for name, value in vars(ix.Mnemonic).items() if name.isupper()}
KINDS = {value: name for name, value in vars(ix.OpCodeOperandKind).items() if name.isupper()}
CODES = {value: name for name, value in vars(ix.Code).items() if name.isupper()}
BRANCHES = (K.NEAR_BRANCH16, K.NEAR_BRANCH32, K.NEAR_BRANCH64)
IMMEDIATES = {
    "IMM8": (K.IMMEDIATE8, 8), "IMM8_CONST_1": (K.IMMEDIATE8, 8),
    "IMM4_M2Z": (K.IMMEDIATE8, 4), "IMM16": (K.IMMEDIATE16, 16),
    "IMM32": (K.IMMEDIATE32, 32), "IMM64": (K.IMMEDIATE64, 64),
    "IMM8SEX16": (K.IMMEDIATE8TO16, 8), "IMM8SEX32": (K.IMMEDIATE8TO32, 8),
    "IMM8SEX64": (K.IMMEDIATE8TO64, 8), "IMM32SEX64": (K.IMMEDIATE32TO64, 32),
}
SIGNED = {K.IMMEDIATE8TO16: 8, K.IMMEDIATE8TO32: 8, K.IMMEDIATE8TO64: 8, K.IMMEDIATE32TO64: 32}
STRINGS = {"SEG_RSI": (K.MEMORY_SEG_RSI, K.MEMORY_SEG_ESI),
           "SEG_RDI": (K.MEMORY_SEG_RDI, K.MEMORY_SEG_EDI),
           "ES_RDI": (K.MEMORY_ESRDI, K.MEMORY_ESEDI)}
ROUNDING = {"निकटतम": 1, "नीचे": 2, "ऊपर": 3, "शून्य-की-ओर": 4}
MVEX = {"चदअब": 2, "बअदच": 3, "दअचब": 4, "अअअअ": 5, "बबबब": 6, "चचचच": 7, "दददद": 8,
        "एक": 10, "चार": 11, "दशमलव-१६": 12, "अचिह्नित-८": 13, "सच्चिह्न-८": 14,
        "अचिह्नित-१६": 15, "सच्चिह्न-१६": 16}
PREFIX = {"परमाणु": "has_lock_prefix", "दोहराकर": "has_rep_prefix", "समान-तक": "has_repe_prefix",
          "असमान-तक": "has_repne_prefix", "प्राप्ति": "has_xacquire_prefix", "मुक्ति": "has_xrelease_prefix"}
OPTIONS = [D.NONE, D.KNC, D.MPX, D.AMD, D.FORCE_RESERVED_NOP, D.UDBG, D.PCOMMIT,
           D.NO_MPFX_0FBC, D.NO_MPFX_0FBD, D.NO_PAUSE, D.NO_WBNOINVD, D.UMOV, D.JMPE,
           D.LOADALL286, D.LOADALL386, D.OLD_FPU, D.NO_INVALID_CHECK, D.AMD | D.NO_INVALID_CHECK]
BY_NAME = defaultdict(list)
for code in CODES:
    info = ix.OpCodeInfo(code)
    if info.mode64 and info.is_instruction:
        BY_NAME[MNEMONICS[info.mnemonic]].append(info)


def digits(value):
    return str(value).translate(h.TO_HINDI)


def number(text):
    if not re.fullmatch(r"-?[०-९]+", text):
        raise ValueError("देवनागरी संख्या चाहिए")
    return int(text.translate(h.TO_ASCII))


def signed(value, bits):
    return (value + (1 << (bits - 1))) % (1 << bits) - (1 << (bits - 1))


def encode(ins, ip):
    encoder = ix.Encoder(64)
    encoder.encode(ins, ip)
    return encoder.take_buffer()


def decode(data, ip, options):
    decoder = ix.Decoder(64, data, ip=ip, options=options)
    ins = decoder.decode()
    if ins.is_invalid or MNEMONICS[ins.mnemonic] not in h.HINDI_OPS:
        raise ValueError("असमर्थित निर्देश")
    return ins, decoder.get_constant_offsets(ins)


def register_ok(kind, reg):
    group = kind.split("_")[0]
    if group in ("R8", "R16", "R32", "R64"):
        return ix.RegisterExt.is_gpr(reg) and ix.RegisterExt.size(reg) * 8 == int(group[1:])
    if group in ("XMM", "XMMP3", "YMM", "ZMM", "ZMMP3", "K", "KP1", "MM", "BND", "TMM", "CR", "DR", "TR", "SEG"):
        name = {"KP1": "k", "XMMP3": "xmm", "ZMMP3": "zmm", "SEG": "segment_register"}.get(group, group.lower())
        return getattr(ix.RegisterExt, "is_" + name)(reg)
    if kind == "STI_OPCODE":
        return ix.RegisterExt.is_st(reg)
    return reg == getattr(R, kind, R.NONE)


def split_operands(text):
    return [part.strip() for part in text.split(",")] if text else []


def memory(ins, kind, text, ip):
    match = re.fullmatch(r"([०-९]*)\s*(?:([ऀ-ॿ-]+):)?\[([^\[\]]+)\]", text)
    if not match:
        raise ValueError("गलत स्मृति संकार्य")
    bits, segment, address = match.groups()
    if segment:
        reg = REG.get(segment, R.NONE)
        if not ix.RegisterExt.is_segment_register(reg):
            raise ValueError("गलत खंड")
        ins.segment_prefix = reg
    base = index = R.NONE
    scale = 1
    displacement = 0
    # A minus without whitespace can also be the separator in a register name.
    address = re.sub(r"\s*([+*])\s*", r"\1", address.strip())
    address = re.sub(r"\s+-\s*", "+-", address)
    for term in address.split("+"):
        term = term.strip()
        reg, star, factor = term.partition("*")
        if reg in REG:
            value = REG[reg]
            if star or ix.RegisterExt.is_vector_register(value) or base != R.NONE:
                if index != R.NONE:
                    raise ValueError("दो सूचकांक")
                index = value
                scale = number(factor) if star else 1
            else:
                base = value
        elif not star:
            displacement += number(term)
        else:
            raise ValueError("गलत सूचकांक")
    if base and not (ix.RegisterExt.is_gpr32(base) or ix.RegisterExt.is_gpr64(base) or base in (R.EIP, R.RIP)):
        raise ValueError("गलत आधार")
    if index and not (ix.RegisterExt.is_gpr32(index) or ix.RegisterExt.is_gpr64(index) or ix.RegisterExt.is_vector_register(index)):
        raise ValueError("गलत सूचकांक")
    if scale not in (1, 2, 4, 8):
        raise ValueError("गलत गुणक")
    if kind == "MEM_OFFS" and (base or index):
        raise ValueError("निरपेक्ष पता चाहिए")
    if kind.startswith("MEM_VSIB") and not ix.RegisterExt.is_vector_register(index):
        raise ValueError("वेक्टर सूचकांक चाहिए")
    ins.memory_base, ins.memory_index, ins.memory_index_scale = base, index, scale
    addr32 = base == R.EIP or ix.RegisterExt.is_gpr32(base) or ix.RegisterExt.is_gpr32(index)
    if base in (R.RIP, R.EIP):
        if index or not -(1 << 31) <= displacement < (1 << 31):
            raise ValueError("गलत सापेक्ष पता")
        ins.memory_displ_size = 4 if addr32 else 8
        # Determine the end of this instruction, including trailing immediates.
        ins.memory_displacement = ip
        return displacement
    if not base and not index:
        ins.memory_displ_size = 4 if kind != "MEM_OFFS" and 0x80000000 <= displacement <= 0xffffffff else 8
    elif displacement:
        ins.memory_displ_size = 1 if -128 <= displacement < 128 else (4 if addr32 else 8)
    if not -(1 << 63) <= displacement <= U64:
        raise ValueError("पता सीमा से बाहर है")
    ins.memory_displacement = displacement & U64
    return None

def operand(ins, index, kind, text, ip):
    if kind in IMMEDIATES:
        value = number(text)
        opkind, width = IMMEDIATES[kind]
        if kind == "IMM8_CONST_1" and value != 1:
            raise ValueError("एक चाहिए")
        if index and opkind == K.IMMEDIATE8 and ins.op_kind(index - 1) in (K.IMMEDIATE8, K.IMMEDIATE16):
            opkind = K.IMMEDIATE8_2ND
        if not -(1 << (width - 1)) <= value < (1 << (width - int(opkind in SIGNED))):
            raise ValueError("संख्या सीमा से बाहर है")
        ins.set_op_kind(index, opkind)
        ins.set_immediate_u64(index, value & U64)
    elif kind.startswith(("BR", "XBEGIN")):
        bits = 16 if kind.startswith("BR16") else 32 if kind.startswith("BR32") else 64
        ins.set_op_kind(index, {16: K.NEAR_BRANCH16, 32: K.NEAR_BRANCH32, 64: K.NEAR_BRANCH64}[bits])
        if not text.startswith("सापेक्ष "):
            raise ValueError("सापेक्ष लक्ष्य चाहिए")
        value = number(text.split()[1])
        width = int(kind[-1]) * 8
        if signed(value, width) != value:
            raise ValueError("लक्ष्य सीमा से बाहर है")
        ins.near_branch64 = ip
        size = len(encode(ins, ip))
        ins.near_branch64 = (ip + size + value) & U64
    elif kind in STRINGS:
        ins.set_op_kind(index, STRINGS[kind][int(text == "३२")])
    elif "[" in text:
        if not (kind.startswith("MEM") or "_MEM" in kind or kind == "SIBMEM"):
            raise ValueError("रजिस्टर चाहिए")
        ins.set_op_kind(index, K.MEMORY)
        return memory(ins, kind, text, ip)
    else:
        reg = REG.get(text, R.NONE)
        if not reg or not register_ok(kind, reg):
            raise ValueError("गलत रजिस्टर")
        ins.set_op_kind(index, K.REGISTER)
        ins.set_op_register(index, reg)
    return None


def broadcast_count(ins):
    return ix.MemorySizeExt.size(ins.op_code().memory_size) // ix.MemorySizeExt.size(ins.memory_size)


def decorators(ins, args):
    info = ins.op_code()
    for i, arg in enumerate(args):
        for tag in re.findall(r"\{([^{}]+)\}", arg):
            if tag in REG and ix.RegisterExt.is_k(REG[tag]) and info.can_use_op_mask_register:
                ins.op_mask = REG[tag]
            elif tag == "शून्य" and info.can_use_zeroing_masking:
                ins.zeroing_masking = True
            elif tag.startswith("प्रसारण-") and info.can_broadcast:
                ins.is_broadcast = True
                if number(tag.removeprefix("प्रसारण-")) != broadcast_count(ins):
                    raise ValueError("गलत प्रसारण")
            elif tag in ROUNDING and info.can_use_rounding_control:
                ins.rounding_control = ROUNDING[tag]
            elif tag == "अपवाद-रहित" and info.can_suppress_all_exceptions:
                ins.suppress_all_exceptions = True
            elif tag in MVEX and info.encoding == ix.EncodingKind.MVEX:
                ins.mvex_reg_mem_conv = MVEX[tag]
            elif tag == "हटाओ" and info.mvex_can_use_eviction_hint:
                ins.is_mvex_eviction_hint = True
            else:
                raise ValueError("गलत विशेषक")
        args[i] = re.sub(r"\s*\{[^{}]+\}", "", arg)
    if (info.require_op_mask_register or ins.zeroing_masking) and not ins.has_op_mask:
        raise ValueError("मास्क चाहिए")


def build(info, args, prefixes, ip):
    ins = ix.Instruction()
    ins.code = info.code
    for prefix in prefixes:
        if prefix in PREFIX:
            setattr(ins, PREFIX[prefix], True)
        elif prefix.startswith("खंड-"):
            ins.segment_prefix = REG[prefix.removeprefix("खंड-")]
        elif prefix != "पता-३२":
            raise ValueError("गलत उपसर्ग")
    args = args.copy()
    decorators(ins, args)
    if (info.encoding == ix.EncodingKind.MVEX and not ins.mvex_reg_mem_conv
            and not ins.rounding_control and not ins.suppress_all_exceptions):
        ins.mvex_reg_mem_conv = (ix.MvexRegMemConv.MEM_CONV_NONE if any("[" in arg for arg in args)
                                 else ix.MvexRegMemConv.REG_SWIZZLE_NONE)
    kinds = [KINDS[k] for k in info.op_kinds()]
    for index, kind in enumerate(kinds):
        if kind in STRINGS or kind == "SEG_RBX_AL":
            args.insert(index, "३२" if "पता-३२" in prefixes else "६४")
    if len(args) != len(kinds):
        raise ValueError("गलत संकार्य संख्या")
    relative = None
    for index, (kind, arg) in enumerate(zip(kinds, args)):
        if kind == "SEG_RBX_AL":
            ins.set_op_kind(index, K.MEMORY)
            ins.memory_base, ins.memory_index = (R.EBX if arg == "३२" else R.RBX), R.AL
            continue
        displacement = operand(ins, index, kind, arg, ip)
        if ins.op_kind(index) == K.MEMORY:
            bits = arg.split("[", 1)[0].split(":")[0].strip().split()
            if bits and bits[0].isdigit() and number(bits[0]) != ix.MemorySizeExt.size(ins.memory_size) * 8:
                raise ValueError("गलत स्मृति आकार")
        if displacement is not None:
            relative = displacement
    if relative is not None:
        size = len(encode(ins, ip))
        ins.memory_displacement = (ip + size + relative) & (0xffffffff if ins.memory_base == R.EIP else U64)
    return ins


def memory_text(ins):
    base, index = ins.memory_base, ins.memory_index
    terms = [NAMES[base]] if base else []
    if index:
        factor = "*" + digits(ins.memory_index_scale) if ins.memory_index_scale != 1 or not base else ""
        terms.append(NAMES[index] + factor)
    offset = ins.memory_displacement
    if ins.is_ip_rel_memory_operand:
        offset = signed(offset - ins.next_ip, 32)
    elif terms or ins.memory_displ_size != 8:
        offset = signed(offset, 32 if terms else ins.memory_displ_size * 8)
    address = " + ".join(terms)
    if offset or not terms:
        if terms:
            address += " - " if offset < 0 else " + "
            offset = abs(offset)
        address += digits(offset)
    bits = ix.MemorySizeExt.size(ins.memory_size) * 8
    return (digits(bits) + " " if bits else "") + "[" + address + "]"


def render(ins, op=None):
    op = op or MNEMONICS[ins.mnemonic]
    prefixes = []
    if ins.has_xacquire_prefix:
        prefixes.append("प्राप्ति")
    elif ins.has_xrelease_prefix:
        prefixes.append("मुक्ति")
    elif ins.has_repne_prefix:
        prefixes.append("असमान-तक")
    elif ins.has_rep_prefix:
        prefixes.append("समान-तक" if op in h.STRING_TESTS else "दोहराकर")
    if ins.has_lock_prefix:
        prefixes.append("परमाणु")
    if ins.has_segment_prefix:
        prefixes.append("खंड-" + NAMES[ins.segment_prefix])
    args = []
    kinds = [KINDS[k] for k in ins.op_code().op_kinds()]
    for i, kind in enumerate(kinds):
        k = ins.op_kind(i)
        if kind in STRINGS or kind == "SEG_RBX_AL":
            if k in (K.MEMORY_SEG_EDI, K.MEMORY_SEG_ESI, K.MEMORY_ESEDI) or ins.memory_base == R.EBX:
                if "पता-३२" not in prefixes:
                    prefixes.append("पता-३२")
            continue
        if k == K.REGISTER:
            text = NAMES[ins.op_register(i)]
        elif k == K.MEMORY:
            text = memory_text(ins)
            if ins.is_broadcast:
                text += " {प्रसारण-" + digits(broadcast_count(ins)) + "}"
        elif k in BRANCHES:
            text = "सापेक्ष " + digits(signed(ins.near_branch_target - ins.next_ip, 16 if k == K.NEAR_BRANCH16 else 32))
        else:
            value = ins.immediate(i)
            text = digits(signed(value, SIGNED[k]) if k in SIGNED else value)
        if not i and ins.has_op_mask:
            text += " {" + NAMES[ins.op_mask] + "}"
            if ins.zeroing_masking:
                text += " {शून्य}"
        if i == ins.op_count - 1:
            for name, value in ROUNDING.items():
                if ins.rounding_control == value:
                    text += " {" + name + "}"
            if ins.suppress_all_exceptions:
                text += " {अपवाद-रहित}"
            for name, value in MVEX.items():
                if ins.mvex_reg_mem_conv == value:
                    text += " {" + name + "}"
            if ins.is_mvex_eviction_hint:
                text += " {हटाओ}"
        args.append(text)
    return " ".join([*prefixes, h.HINDI_OPS[op], ", ".join(args)]).strip()

def parse(text):
    words = text.split()
    prefixes = []
    while words and (words[0] in PREFIX or words[0].startswith("खंड-") or words[0] == "पता-३२"):
        prefixes.append(words.pop(0))
    if not words or words[0] not in h.OPS:
        raise ValueError("गलत निर्देश")
    op = h.OPS[words.pop(0)]
    return op, split_operands(" ".join(words)), prefixes


def normalized(op):
    if op in h.ZERO_JUMPS:
        return h.ZERO_JUMPS[op]
    return op


def matches(info, op):
    return normalized(MNEMONICS[info.mnemonic]) == normalized(op)


def encoding_options(ins, raw):
    """Iced can encode both VEX lengths and ignored W/L fields explicitly."""
    enc = ix.Encoder(64)
    if ins.encoding == ix.EncodingKind.VEX:
        enc.prevent_vex2 = raw[0] == 0xc4
        enc.vex_wig = (raw[2] >> 7) if enc.prevent_vex2 else 0
        enc.vex_lig = (raw[2 if enc.prevent_vex2 else 1] >> 2) & 1
    elif ins.encoding == ix.EncodingKind.EVEX:
        enc.evex_wig = raw[2] >> 7
        enc.evex_lig = (raw[3] >> 5) & 3
    elif ins.encoding == ix.EncodingKind.MVEX:
        enc.mvex_wig = raw[2] >> 7
    return enc


def model_bytes(ins, ip, disp=None, flags=0):
    if disp is not None:
        ins.memory_displ_size = disp
    enc = ix.Encoder(64)
    enc.prevent_vex2 = bool(flags & 1)
    enc.vex_wig = enc.evex_wig = enc.mvex_wig = (flags >> 1) & 1
    enc.vex_lig = (flags >> 2) & 1
    enc.evex_lig = (flags >> 2) & 3
    enc.encode(ins, ip)
    return enc.take_buffer()


def describe(ins, raw, op=None):
    """Preserve the decoded form and only those encoding choices that matter."""
    text = render(ins, op)
    code = digits(ins.code)
    mnemonic, args, prefixes = parse(text)
    try:
        parsed = build(ins.op_code(), args, prefixes, ins.ip)
        if encode(parsed, ins.ip) == raw:
            return "रूप " + code + " " + text
        disp = ins.memory_displ_size
        enc = encoding_options(ins, raw)
        flags = int(enc.prevent_vex2) | ((enc.vex_wig | enc.evex_wig | enc.mvex_wig) << 1)
        flags |= (enc.vex_lig | enc.evex_lig) << 2
        if model_bytes(parsed, ins.ip, disp, flags) == raw:
            return f"रूप {code}.{digits(disp)}.{digits(flags)} {text}"
    except (ValueError, OverflowError):
        pass
    # Some redundant prefixes and reserved bits have no encoder representation.
    # A checked witness is accepted only with the same decoded form and operands.
    witness = ".".join(digits(byte) for byte in raw)
    return f"रूप {code}:{witness} {text}"


def annotated(text, ip):
    if text.startswith("रूप एक्स-ई-डी-"):
        import xed_codec
        return xed_codec.annotated(text)
    selector, body = text.removeprefix("रूप ").split(None, 1)
    spec, sep, witness = selector.partition(":")
    fields = [number(v) for v in spec.split(".")]
    if len(fields) not in (1, 3) or fields[0] not in CODES:
        raise ValueError("गलत रूप")
    info = ix.OpCodeInfo(fields[0])
    op, args, prefixes = parse(body)
    if not info.mode64 or not matches(info, op):
        raise ValueError("निर्देश और रूप में अंतर")
    if sep:
        if len(fields) != 1 or not 1 <= len(witness.split(".")) <= 15:
            raise ValueError("गलत विन्यास")
        data = bytes(number(v) for v in witness.split("."))
        for options in (info.decoder_option, *OPTIONS, info.decoder_option | D.NO_INVALID_CHECK):
            try:
                ins, _ = decode(data, ip, options)
            except ValueError:
                continue
            if ins.len == len(data) and ins.code == info.code and render(ins, op) == body:
                return data
        raise ValueError("विन्यास और संकार्य में अंतर")
    ins = build(info, args, prefixes, ip)
    if len(fields) == 3:
        if fields[1] not in (0, 1, 4, 8) or not 0 <= fields[2] <= 15:
            raise ValueError("गलत रूप")
        return model_bytes(ins, ip, *fields[1:])
    return encode(ins, ip)


def assemble_operand_form(text, ip=0):
    if text.startswith("रूप "):
        return annotated(text, ip)
    op, args, prefixes = parse(text)
    choices = []
    for info in BY_NAME[h.EQUALITY_JUMPS.get(op, op)]:
        if info.decoder_option not in (D.NONE, D.MPX, D.KNC, D.UDBG):
            continue
        try:
            ins = build(info, args, prefixes, ip)
            data = encode(ins, ip)
            result, _ = decode(data, ip, info.decoder_option)
            if result.code == info.code and result.len == len(data):
                choices.append(data)
        except (ValueError, OverflowError, KeyError):
            continue
    if not choices:
        raise ValueError("गलत निर्देश या संकार्य")
    return min(choices, key=len)


def read(data, ip, udbg=False):
    options = [D.UDBG, *OPTIONS] if udbg else OPTIONS
    if data[:1] == b"\x62" and len(data) > 2 and not data[2] & 4:
        options = [D.KNC, D.KNC | D.NO_INVALID_CHECK, *options]
    if data[:1] in (b"\x0f", b"\x66", b"\xf2", b"\xf3"):
        options = [D.MPX, *options]
    for option in options:
        try:
            return decode(data, ip, option)[0]
        except ValueError:
            continue
    raise ValueError(f"असमर्थित निर्देश (0x{ip:x})")


def disassemble(data, directory, udbg=False):
    """Keep code identity through the entire listing, including mixed extensions."""
    lines = []
    ip = 0
    previous = None
    targets = set()
    decoded = []
    llvm_sizes = None
    import xed_codec
    while ip < len(data):
        xed = xed_codec.decode(data[ip:ip + 15])
        if xed:
            decoded.append((ip, None, xed_codec.describe(data[ip:ip + 15], xed, explicit=True)))
            ip += xed[1]
            continue
        try:
            ins = read(data[ip:ip + 15], ip, udbg)
        except ValueError:
            # Newer APX and vendor extensions are provided by the LLVM path.
            item = h.special_instruction(data, ip)
            if item:
                size = item[0]
            else:
                if llvm_sizes is None:
                    entries, _ = h.instruction_listing(data, directory, udbg=udbg)
                    offsets = [offset for offset, _ in entries] + [len(data)]
                    llvm_sizes = {a: b - a for a, b in zip(offsets, offsets[1:])}
                if ip not in llvm_sizes:
                    raise ValueError(f"असमर्थित निर्देश (0x{ip:x})")
                size = llvm_sizes[ip]
            text = h.disassemble_llvm(data[ip:ip + size], directory, udbg=udbg).strip()
            decoded.append((ip, None, text))
            ip += size
            continue
        if any(ins.op_kind(i) in BRANCHES for i in range(ins.op_count)):
            targets.add(ins.near_branch_target)
        decoded.append((ip, ins, None))
        ip += ins.len
    for ip, ins, text in decoded:
        if ins is None:
            lines.append(text)
            previous = None
            continue
        op = MNEMONICS[ins.mnemonic]
        if op in h.ZERO_JUMPS:
            op = h.ZERO_JUMPS[op]
            if previous == "cmp" and ip not in targets:
                op = h.EQUALITY_JUMPS[op]
        line = describe(ins, data[ip:ip + ins.len], op)
        if previous == "cmp" and ip not in targets:
            if op in h.SIGNED_JUMPS:
                line += " ; सच्चिह्न तुलना"
            elif op in h.UNSIGNED_JUMPS:
                line += " ; अचिह्नित तुलना"
        lines.append(line)
        previous = op
    source = "\n".join(lines) + "\n"
    if h.assemble(source, directory) != data:
        raise ValueError("इन बाइटों के लिए हूबहू पुनः संयोजन संभव नहीं है")
    return source
