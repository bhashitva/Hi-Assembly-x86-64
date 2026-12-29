"""Hindi x86-64 assembler, compiler bridge and executable disassembler."""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
import extended
import transfer_encoding
import system_encoding

OPS = {
    "रखो": "mov", "जोड़ो": "add", "घटाओ": "dec", "बढ़ाओ": "inc",
    "तुलना": "cmp", "जाँचो": "test", "कूदो": "jmp",
    "बराबर-पर-कूदो": "je", "असमान-पर-कूदो": "jne",
    "शून्य-पर-कूदो": "jz", "अशून्य-पर-कूदो": "jnz",
    "ऊपर-पर-कूदो": "ja", "ऊपर-या-बराबर-पर-कूदो": "jae",
    "नीचे-पर-कूदो": "jb", "नीचे-या-बराबर-पर-कूदो": "jbe",
    "बड़ा-पर-कूदो": "jg", "बड़ा-या-बराबर-पर-कूदो": "jge",
    "छोटा-पर-कूदो": "jl", "छोटा-या-बराबर-पर-कूदो": "jle",
    "अतिप्रवाह-पर-कूदो": "jo", "बिना-अतिप्रवाह-पर-कूदो": "jno",
    "ऋण-पर-कूदो": "js", "अऋण-पर-कूदो": "jns",
    "सम-पैरिटी-पर-कूदो": "jp", "विषम-पैरिटी-पर-कूदो": "jnp",
    "ई-सी-एक्स-शून्य-पर-कूदो": "jecxz", "आर-सी-एक्स-शून्य-पर-कूदो": "jrcxz",
    "मास्क-शून्य-पर-कूदो": "jkzd", "मास्क-अशून्य-पर-कूदो": "jknzd",
    "दोहराओ": "loop", "बराबर-पर-दोहराओ": "loope", "असमान-पर-दोहराओ": "loopne",
    "लौटो": "ret",
}
TO_ASCII = str.maketrans("०१२३४५६७८९", "0123456789")
TO_HINDI = str.maketrans("0123456789", "०१२३४५६७८९")
NUMBER = r"(?:[0०][xXr][0-9०-९a-fA-F]+|[0-9०-९]+)"
NUMBERS = re.compile(r"(?<![\wऀ-ॿ])" + NUMBER + r"(?![\wऀ-ॿ])")


def number(text):
    """Read a signed decimal or hexadecimal literal without interpreting leading zeroes as octal."""
    if not re.fullmatch("-?" + NUMBER, text):
        raise ValueError("गलत संख्या")
    digits = text.translate(TO_ASCII)
    if digits.lstrip("-").startswith(("0x", "0X", "0r")):
        return int(digits.replace("0r", "0x"), 16)
    return int(digits, 10)


def normalize_numbers(text):
    """Keep the existing encoders' canonical Devanagari spelling, including form witnesses."""
    text = re.sub(r"(?<=[ऀ-ॿ])[0-9]+", lambda m: m[0].translate(TO_HINDI), text)
    return NUMBERS.sub(lambda m: str(number(m[0])).translate(TO_HINDI), text)


LETTERS = dict(zip("abcdefghijklmnopqrstuvwxyz", (
    "ए", "बी", "सी", "डी", "ई", "एफ़", "जी", "एच", "आई", "जे", "के", "एल", "एम",
    "एन", "ओ", "पी", "क्यू", "आर", "एस", "टी", "यू", "वी", "डब्ल्यू", "एक्स", "वाई", "ज़ेड",
)))


def register_name(register):
    """Spell each letter separately and keep a multi-digit index together."""
    parts = re.findall(r"[a-z]|[0-9]+", register.lower())
    return "-".join(LETTERS.get(part, part.translate(TO_HINDI)) for part in parts)


def register_table():
    names = {}
    for reg in "al bl cl dl ah bh ch dh spl bpl sil dil ax bx cx dx sp bp si di".split():
        names[reg] = register_name(reg)
    for stem in "ax bx cx dx sp bp si di".split():
        for prefix in ("e", "r"):
            reg = prefix + stem
            names[reg] = register_name(reg)
    for index in range(8, 32):
        for suffix in ("b", "w", "d", ""):
            reg = f"r{index}{suffix}"
            # The workbook uses R8L through R15L for the low byte.
            spelling = f"r{index}l" if suffix == "b" and index < 16 else reg
            names[reg] = register_name(spelling)
    for reg in "cs ds es fs gs ss rip eip cr0 cr2 cr3 cr4 cr8 dr0 dr1 dr2 dr3 dr6 dr7".split():
        names[reg] = register_name(reg)
    for prefix, count in (("xmm", 32), ("ymm", 32), ("zmm", 32), ("mm", 8),
                          ("k", 8), ("tmm", 8), ("st", 8), ("bnd", 4)):
        for index in range(count):
            reg = f"{prefix}{index}"
            names[reg] = register_name(reg)
    return names


HINDI_REGS = register_table()
REGS = {name: reg for reg, name in HINDI_REGS.items()}
REGS.update({register_name(f"r{i}b"): f"r{i}b" for i in range(8, 16)})
ARITIES = {"mov": "2", "add": "2", "cmp": "2", "test": "2", "inc": "1", "dec": "1", "ret": "01"}
EXTENDED = {}
for filename in ("arithmetic.tsv", "logical.tsv", "transfer.tsv", "remaining.tsv"):
    for row in Path(__file__).with_name(filename).read_text(encoding="utf-8").splitlines():
        mnemonic, name, counts, *encoding = row.split("\t")
        OPS[name] = mnemonic
        ARITIES[mnemonic] = counts
        if encoding:
            family, opcode_map, prefix, opcode, alignment = encoding
            EXTENDED[mnemonic] = (family, int(opcode_map), int(prefix, 16), int(opcode, 16), int(alignment))
HINDI_OPS = {op: name for name, op in OPS.items()}
VECTOR_FORMS = {op for op, spec in EXTENDED.items()
                if spec[0].startswith("evex") or spec[0] in extended.EVEX_MOVES}
# Accept earlier source files without emitting the old spellings.
OPS.update({"शून्यपर": "je", "अशून्यपर": "jne"})
ZERO_JUMPS = {"je": "jz", "jne": "jnz", "jz": "jz", "jnz": "jnz"}
EQUALITY_JUMPS = {"jz": "je", "jnz": "jne"}
SIGNED_JUMPS = {"jg", "jge", "jl", "jle"}
UNSIGNED_JUMPS = {"ja", "jae", "jb", "jbe"}
FLAG_JUMPS = SIGNED_JUMPS | UNSIGNED_JUMPS | set(ZERO_JUMPS) | {"jo", "jno", "js", "jns", "jp", "jnp"}
JUMPS = FLAG_JUMPS | {"jmp", "jecxz", "jrcxz", "loop", "loope", "loopne"}
MASK_JUMPS = {"jkzd": 0, "jknzd": 1}
MASK_REGS = {register_name(f"k{i}"): i for i in range(8)}
JUMP_ALIASES = {
    "jc": "jb", "jnae": "jb", "jnb": "jae", "jnc": "jae", "jna": "jbe", "jnbe": "ja",
    "jng": "jle", "jnge": "jl", "jnl": "jge", "jnle": "jg", "jpe": "jp", "jpo": "jnp",
    "loopz": "loope", "loopnz": "loopne",
}
ARITHMETIC_ALIASES = {
    "cmpaexadd": "cmpnbxadd", "cmpaxadd": "cmpnbexadd",
    "cmpgexadd": "cmpnlxadd", "cmpgxadd": "cmpnlexadd",
    "cmpexadd": "cmpzxadd", "cmpnexadd": "cmpnzxadd",
}
LOGIC_ALIASES = {
    "sal": "shl", "ctesta": "ctestnbe", "ctestae": "ctestnb",
    "ctestg": "ctestnle", "ctestge": "ctestnl", "cteste": "ctestz", "ctestne": "ctestnz",
    "knot": "knotw", "kortest": "kortestw", "kmov": "kmovw",
}
TRANSFER_ALIASES = {
    "cfcmova": "cfcmovnbe", "cfcmovae": "cfcmovnb", "cfcmove": "cfcmovz",
    "cfcmovg": "cfcmovnle", "cfcmovge": "cfcmovnl", "cfcmovne": "cfcmovnz",
    "movabs": "mov", "xlat": "xlatb", "fwait": "wait", "retfq": "retf", "retn": "ret", "retq": "ret",
}
SYSTEM_ALIASES = {
    "ccmpa": "ccmpnbe", "ccmpae": "ccmpnb", "ccmpg": "ccmpnle",
    "ccmpge": "ccmpnl", "ccmpe": "ccmpz", "ccmpne": "ccmpnz",
    "fcompi": "fcomip", "fucompi": "fucomip", "xstorerng": "xstore",
    "icebp": "int1", "ud2b": "ud1", "ud2a": "ud2",
}
for prefix in ("cmov", "set"):
    for alias, canonical in JUMP_ALIASES.items():
        if alias.startswith("j"):
            TRANSFER_ALIASES[prefix + alias[1:]] = prefix + canonical[1:]
    TRANSFER_ALIASES[prefix + "z"] = prefix + "e"
    TRANSFER_ALIASES[prefix + "nz"] = prefix + "ne"
STRING_TRANSFERS = {op for op in ARITIES if re.fullmatch(r"(?:movs|lods|stos|ins|outs|cmps|scas)[bwdq]", op)}
STRING_TESTS = {op for op in STRING_TRANSFERS if op.startswith(("cmps", "scas"))}
PREFIXES = {"दोहराकर": "rep", "समान-तक": "repe", "असमान-तक": "repne", "परमाणु": "lock"}
PREFIXES.update({"ध्वज-रहित": "{nf}", "ई-वी-ई-एक्स": "{evex}", "आर-ई-एक्स-२": "{rex2}",
                 "वी-ई-एक्स-३": "{vex3}", "वी-ई-एक्स-२": "{vex2}"})
HINDI_PREFIXES = {op: name for name, op in PREFIXES.items()}
APX_ARITIES = {
    **dict.fromkeys("add adc adcx adox sub sbb and or xor imul shl shr sar rol ror rcl rcr".split(), 3),
    **dict.fromkeys("inc dec neg not".split(), 2),
    **{op: 3 for op in HINDI_OPS if op.startswith("cmov")},
    "shld": 4, "shrd": 4,
}
LOCKABLE = {"cmpxchg", "cmpxchg8b", "cmpxchg16b", "xadd", "add", "adc", "sub", "sbb",
            "and", "or", "xor", "inc", "dec", "neg", "not", "btc", "btr", "bts", "xchg"}
WAIT_FORMS = {"fnsave": "fsave", "fnstcw": "fstcw", "fnstenv": "fstenv", "fnstsw": "fstsw",
              "fnclex": "fclex", "fninit": "finit", "fndisi": "fdisi", "fneni": "feni", "fnsetpm": "fsetpm"}
SHIFTS = {"sal", "shl", "shr", "sar", "rol", "ror", "rcl", "rcr"}
BIT_COUNTS = SHIFTS | {"shld", "shrd", "rorx", "bt", "bts", "btr", "btc"}
DEFAULT_FLAGS = {"कैरी": "cf", "शून्य": "zf", "चिह्न": "sf", "अतिप्रवाह": "of"}
HINDI_FLAGS = {flag: name for name, flag in DEFAULT_FLAGS.items()}
HEADER = ".intel_syntax noprefix\n.text\n"
MEMORY_SIZES = {"8": "byte", "16": "word", "32": "dword", "48": "fword", "64": "qword", "80": "tbyte",
                "128": "xmmword", "256": "ymmword", "512": "zmmword"}
SIZE_BITS = {name: bits for bits, name in MEMORY_SIZES.items()}
ADDRESS_REGS = set("rax rbx rcx rdx rsi rdi rsp rbp".split()) | {f"r{i}" for i in range(8, 32)}
INTEGER_WIDTHS = {reg: 64 for reg in ADDRESS_REGS}
INTEGER_WIDTHS.update({reg: 8 for reg in "al bl cl dl ah bh ch dh spl bpl sil dil".split()})
for stem in "ax bx cx dx sp bp si di".split():
    INTEGER_WIDTHS[stem] = 16
    INTEGER_WIDTHS["e" + stem] = 32
for index in range(8, 32):
    for suffix, bits in (("b", 8), ("w", 16), ("d", 32)):
        INTEGER_WIDTHS[f"r{index}{suffix}"] = bits


def check_immediate(op, args, error):
    # LLVM can silently truncate an out-of-range byte or word literal.
    if op in {"int", "xabort", "hreset"}:
        if not args[0].isdigit() or int(args[0]) > 255:
            raise ValueError(error)
        return
    if op == "jmpabs":
        if not re.fullmatch(r"-?[0-9]+", args[0]) or not -(1 << 63) <= int(args[0]) < 1 << 64:
            raise ValueError(error)
        return
    if op in {"enter", "ret", "retf"} and args:
        if not args[0].isdigit() or int(args[0]) > 65535:
            raise ValueError(error)
        if op == "enter" and (not args[1].isdigit() or int(args[1]) > 255):
            raise ValueError(error)
        return
    if op in {"in", "out"}:
        port = args[1] if op == "in" else args[0]
        if port != "dx" and (not port.isdigit() or int(port) > 255):
            raise ValueError(error)
        return
    if op == "push" and re.fullmatch(r"-?[0-9]+", args[0]):
        if not -(2**31) <= int(args[0]) < 2**31:
            raise ValueError(error)
        return
    if op in {"mov", "movabs"} and args[0] in ADDRESS_REGS:
        return
    if op in BIT_COUNTS or op in {"extrq", "insertq"}:
        for arg in args[1:]:
            if re.fullmatch(r"-?[0-9]+", arg) and not 0 <= int(arg) <= 255:
                raise ValueError(error)
        return
    if not args or not re.fullmatch(r"-?[0-9]+", args[-1]):
        return
    destination = args[0].split()[0]
    width = INTEGER_WIDTHS.get(destination, int(SIZE_BITS.get(destination, 8)))
    if op.startswith(("v", "p", "k")):
        width = 8
    value = int(args[-1])
    low = -(1 << (min(width, 32) - 1))
    high = (1 << (31 if width == 64 else min(width, 32))) - 1
    if not low <= value <= high:
        raise ValueError(error)


def conditional_flags(text, error):
    """Translate the default flags used when an APX condition is false."""
    match = re.fullmatch(r"\{ध्वज=([^{}]+)\}\s+(.+)", text)
    if not match:
        return "{dfv=}", text
    names = [] if match[1] == "०" else match[1].split("+")
    if len(set(names)) != len(names) or any(name not in DEFAULT_FLAGS for name in names):
        raise ValueError(error)
    flags = ",".join(DEFAULT_FLAGS[name] for name in names)
    return "{dfv=" + flags + "}", match[2]


def address_offset(value, reg, error):
    """A 32-bit effective address wraps modulo 2**32."""
    if (reg == "eip" or INTEGER_WIDTHS.get(reg) == 32) and 2**31 <= value < 2**32:
        value -= 2**32
    if not -(2**31) <= value < 2**31:
        raise ValueError(error)
    return value


def encode_address(text, error):
    """Translate a base, an optional scaled index and a signed displacement."""
    text = text.strip()
    if text in REGS:
        base = REGS[text]
        if base in ADDRESS_REGS | {"rip", "eip"} or INTEGER_WIDTHS.get(base) == 32:
            return base
        raise ValueError(error)
    if re.fullmatch(r"-?[०-९]+", text):
        number = int(text.translate(TO_ASCII))
        if not -(2**63) <= number < 2**64:
            raise ValueError(error)
        return str(number)
    index_only = re.fullmatch(r"([अ-ह][ऀ-ॿ-]*)\s*\*\s*([१२४८])(?:\s*([+-])\s*([०-९]+))?", text)
    if index_only:
        name, factor, sign, offset = index_only.groups()
        reg = REGS.get(name, "")
        if reg in {"rsp", "esp"} or (reg not in ADDRESS_REGS and INTEGER_WIDTHS.get(reg) != 32 and not reg.startswith(("xmm", "ymm", "zmm"))):
            raise ValueError(error)
        disp = int((sign + offset).translate(TO_ASCII)) if offset else 0
        disp = address_offset(disp, reg, error)
        return f"{reg}*{factor.translate(TO_ASCII)} + {disp}"
    match = re.fullmatch(
        r"([ऀ-ॿ-]+)(?:\s*\+\s*([अ-ह][ऀ-ॿ-]*)(?:\s*\*\s*([१२४८]))?)?"
        r"(?:\s*([+-])\s*([०-९]+))?", text)
    if not match:
        raise ValueError(error)
    base, index, scale, sign, offset = match.groups()
    base = REGS.get(base)
    if base not in ADDRESS_REGS | {"rip", "eip"} and INTEGER_WIDTHS.get(base) != 32:
        raise ValueError(error)
    result = base
    if index:
        index = REGS.get(index, "")
        if base in {"rip", "eip"} or index in {"rsp", "esp"} or (
                INTEGER_WIDTHS.get(index) != INTEGER_WIDTHS[base] and not index.startswith(("xmm", "ymm", "zmm"))):
            raise ValueError(error)
        result += " + " + index
        if scale:
            result += "*" + scale.translate(TO_ASCII)
    if offset:
        displacement = int((sign + offset).translate(TO_ASCII))
        displacement = address_offset(displacement, base, error)
        result += f" + {displacement}"
    return result


def decode_address(text, error):
    if re.fullmatch(r"-?[0-9]+", text):
        return text.translate(TO_HINDI)
    index_only = re.fullmatch(r"([1248])\*([a-z]\w*)(?: ([+-]) ([0-9]+))?", text)
    if index_only and index_only[2] in HINDI_REGS:
        factor, index, sign, offset = index_only.groups()
        suffix = f" {sign} {offset.translate(TO_HINDI)}" if offset else ""
        return HINDI_REGS[index] + "*" + factor.translate(TO_HINDI) + suffix
    match = re.fullmatch(
        r"(\w+)(?: \+ (?:([1248])\*)?([a-z]\w*))?(?: ([+-]) ([0-9]+))?", text)
    if not match or match[1] not in HINDI_REGS or (match[3] and match[3] not in HINDI_REGS):
        raise ValueError(error)
    base, scale, index, sign, offset = match.groups()
    result = HINDI_REGS[base]
    if index:
        result += " + " + HINDI_REGS[index]
        if scale and scale != "1":
            result += "*" + scale.translate(TO_HINDI)
    if offset:
        result += " " + sign + " " + offset.translate(TO_HINDI)
    return result


def encode_operand(value, error):
    if value in REGS:
        reg = REGS[value]
        return f"st({reg[2:]})" if reg.startswith("st") else reg
    if re.fullmatch(r"-?[०-९]+", value):
        number = int(value.translate(TO_ASCII))
        if not -(2**63) <= number < 2**64:
            raise ValueError(error)
        return str(number)
    memory = re.fullmatch(r"([०-९]*)\s*(?:([ऀ-ॿ-]+):)?\[([^\[\]]+)\](?:\s*\{([^{}]+)\})?", value)
    if memory:
        bits, segment, address, mask = memory.groups()
        size = MEMORY_SIZES.get(bits.translate(TO_ASCII))
        if (bits and not size) or (segment and REGS.get(segment) not in {"fs", "gs"}) or (
                mask and not MASK_REGS.get(mask)):
            raise ValueError(error)
        prefix = (size + " ptr " if size else "") + (REGS[segment] + ":" if segment else "")
        return prefix + "[" + encode_address(address, error) + "]" + (" {" + REGS[mask] + "}" if mask else "")
    masked = re.fullmatch(r"([^\s{}]+)\s*\{([^{}]+)\}\s*(\{शून्य\})?", value)
    if masked:
        dest, mask, zero = masked.groups()
        if dest in REGS and mask in MASK_REGS and MASK_REGS[mask]:
            return REGS[dest] + " {" + REGS[mask] + "}" + (" {z}" if zero else "")
    raise ValueError(error)


def decode_operand(value, error):
    if value == "st":
        return HINDI_REGS["st0"]
    if re.fullmatch(r"st\([0-7]\)", value):
        return HINDI_REGS["st" + value[3]]
    if value in HINDI_REGS:
        return HINDI_REGS[value]
    if re.fullmatch(r"-?[0-9]+", value):
        return value.translate(TO_HINDI)
    memory = re.fullmatch(r"(?:(\w+) ptr )?(?:(fs|gs):)?\[([^\[\]]+)\](?: \{(k[1-7])\})?", value)
    if memory:
        size, segment, address, mask = memory.groups()
        if size and size not in SIZE_BITS:
            raise ValueError(error)
        prefix = (SIZE_BITS[size].translate(TO_HINDI) + " " if size else "") + (HINDI_REGS[segment] + ":" if segment else "")
        return prefix + "[" + decode_address(address, error) + "]" + (" {" + HINDI_REGS[mask] + "}" if mask else "")
    masked = re.fullmatch(r"(\w+) \{(k[1-7])\}( \{z\})?", value)
    if masked and masked[1] in HINDI_REGS:
        return HINDI_REGS[masked[1]] + " {" + HINDI_REGS[masked[2]] + "}" + (" {शून्य}" if masked[3] else "")
    raise ValueError(error)


def llvm(tool, *args, source=None):
    executable = shutil.which(tool) or Path("C:/Program Files/LLVM/bin", tool + ".exe")
    result = subprocess.run([executable, *args], input=source, capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError(result.stderr.strip())
    return result.stdout


def object_file(body, path):
    llvm("clang", "-target", "x86_64-unknown-linux-gnu", "-c", "-x", "assembler",
         "-", "-o", path, source=HEADER + body)


def mask_branch(op, register, label, short, number):
    # Knights Corner encodes the mask index in the inverted VEX.vvvv field.
    field = (15 - register) << 3
    if short:
        # Use LLVM's branch relaxation and reject a displacement that needs more than a byte.
        jump = "jne" if op == "jknzd" else "je"
        return (f".Lmask{number}:\n.byte 0xc4, 0xe0, {field}\n"
                f"{jump} {label}\n.org .Lmask{number} + 5")
    return f".byte 0xc5, {0x80 | field}, {0x84 + MASK_JUMPS[op]}\n.long {label} - . - 4"


LABEL_NAME = re.compile(r"[अ-ह][अ-हऀ-ः़-्०-९]*")


def check_label(name, labels, number):
    if not LABEL_NAME.fullmatch(name) or name in labels or name in REGS:
        raise ValueError(f"पंक्ति {number} पर गलत या दोहराया गया लेबल")


def assemble_llvm(source, directory, overrides=None):
    import xed_codec
    lines = []
    labels = {}
    references = {}
    short_transactions = []
    for number, raw in enumerate(source.splitlines(), 1):
        line = unicodedata.normalize("NFC", raw.partition(";")[0].strip())
        if not line:
            continue
        if overrides and number in overrides:
            lines.append(".byte " + ",".join(map(str, overrides[number])))
            continue
        error = f"पंक्ति {number} पर गलत निर्देश या संकार्य"
        if line.endswith(":"):
            name = line[:-1]
            check_label(name, labels, number)
            labels[name] = f".L{len(labels)}"
            lines.append(labels[name] + ":")
            continue
        prefix = ""
        parts = line.split(None, 1)
        if parts[0] in PREFIXES:
            if len(parts) != 2:
                raise ValueError(error)
            prefix = PREFIXES[parts[0]]
            parts = parts[1].split(None, 1)
        op = OPS.get(parts[0])
        operand_text = parts[1] if len(parts) == 2 else ""
        if op in xed_codec.NEW and xed_codec.library():
            # Validate new forms through XED even if LLVM accepts a reserved
            # register combination. The listing uses the same operands in both paths.
            try:
                raw = xed_codec.encode(line)
            except (ValueError, KeyError, OverflowError) as exc:
                raise ValueError(f"पंक्ति {number} पर {exc}") from exc
            lines.append(".byte " + ",".join(map(str, raw)))
            continue
        if prefix in {"rep", "repe", "repne"} and (op not in STRING_TRANSFERS or operand_text):
            raise ValueError(error)
        if prefix in {"repe", "repne"} and op not in STRING_TESTS:
            raise ValueError(error)
        if prefix == "lock" and op not in LOCKABLE:
            raise ValueError(error)
        if op and op.startswith(("ctest", "ccmp")):
            flags, operand_text = conditional_flags(operand_text, error)
        store_form = op == "bndmov" and operand_text.startswith("भंडारण ")
        if store_form:
            operand_text = operand_text.removeprefix("भंडारण ").strip()
        stack_width = None
        if op in {"push", "pop", "enter", "leave", "ret", "retf"}:
            match = re.fullmatch(r"(१६|६४)-बिट(?:\s+(.+))?", operand_text)
            if match and (match[2] or op in {"leave", "ret", "retf"}):
                stack_width, operand_text = match[1], match[2] or ""
        operands = [item.strip() for item in operand_text.split(",")] if operand_text else []
        if op in VECTOR_FORMS:
            import conversion
            if prefix:
                raise ValueError(error)
            raw = conversion.encode(op, operands)
            lines.append(".byte " + ",".join(map(str, raw)))
            continue
        if op in {"call", "jmp"} and len(operands) == 1 and (operands[0] in REGS or "[" in operands[0]):
            args = [encode_operand(operands[0], error)]
            if args[0].startswith("["):
                args[0] = "qword ptr " + args[0]
            lines.append(op + " " + args[0])
        elif op == "xbegin" and len(operands) == 1 and operands[0].startswith("लघु "):
            references[number] = (len(lines), operands[0].removeprefix("लघु ").strip())
            lines.append(f".byte 0x66, 0xc7, 0xf8\n.word {{label}} - . - 2\n.Ltx{number}:")
            short_transactions.append(number)
        elif op in {"call", "xbegin"} and len(operands) == 1:
            references[number] = (len(lines), operands[0])
            lines.append(op)
        elif op in JUMPS and len(operands) == 1:
            target = operands[0]
            if op in FLAG_JUMPS | {"jmp"} and target.startswith("दीर्घ "):
                op = "{disp32} " + op
                target = target.removeprefix("दीर्घ ").strip()
            references[number] = (len(lines), target)
            lines.append(op)
        elif op in MASK_JUMPS and len(operands) == 2 and operands[0] in MASK_REGS:
            target = operands[1]
            short = target.startswith("लघु ")
            references[number] = (len(lines), target.removeprefix("लघु ").strip())
            lines.append(mask_branch(op, MASK_REGS[operands[0]], "{label}", short, number))
        elif op in ARITIES and (str(len(operands)) in ARITIES[op] or APX_ARITIES.get(op) == len(operands)):
            wide = op == "mov" and any(arg.startswith("दीर्घ ") for arg in operands)
            if wide:
                operands = [arg.removeprefix("दीर्घ ").strip() for arg in operands]
            args = [encode_operand(value, error) for value in operands]
            if args and op not in {"enter", "in", "out", "push", "ret", "retf", "int", "xabort", "hreset", "jmpabs"} and re.fullmatch(r"-?\d+", args[0]):
                raise ValueError(error)
            if prefix == "lock" and "[" not in args[0]:
                raise ValueError(error)
            if op == "mov" and args[0] in ADDRESS_REGS and re.fullmatch(r"-?[0-9]+", args[1]):
                if wide or not -(2**31) <= int(args[1]) < 2**31:
                    op = "movabs"
            elif wide:
                if not any(re.search(r"\[-?[0-9]+\]", arg) for arg in args):
                    raise ValueError(error)
                op = "movabs"
            if op == "lea" and "[" in args[1]:
                args[1] = args[1].split(" ptr ")[-1]
            if op.startswith("fcmov"):
                if len(args) == 1:
                    args.insert(0, "st(0)")
            if op in {"fcomi", "fcomip", "fucomi", "fucomip"} and len(args) == 1:
                args.insert(0, "st(0)")
            if op in {"fcom", "fcomp", "fucom", "fucomp"} and not args:
                args.append("st(1)")
            if op == "fxch" and not args:
                args.append("st(1)")
            if op in {"pushf", "popf"}:
                op += "w"
            check_immediate(op, args, error)
            if op in {"push", "pop"} and args[0] in {"fs", "gs"}:
                opcode = 0xa0 + (8 if args[0] == "gs" else 0) + (op == "pop")
                lines.append((".byte 0x66\n" if stack_width == "१६" else "") + f".byte 0x0f, {opcode}")
                continue
            if op == "push" and stack_width == "१६" and re.fullmatch(r"-?\d+", args[0]):
                value = int(args[0])
                if not -32768 <= value <= 65535:
                    raise ValueError(error)
                if -128 <= value <= 127:
                    lines.append(f".byte 0x66, 0x6a, {value}")
                else:
                    lines.append(f".byte 0x66, 0x68\n.word {value}")
                continue
            if stack_width and op not in {"enter", "leave", "ret", "retf"}:
                raise ValueError(error)
            if stack_width == "१६":
                lines.append(".byte 0x66")
            elif stack_width == "६४" and op == "retf":
                op = "retfq"
            if op in SHIFTS and len(args) == 1:
                args.append("1")
            if op.startswith(("ctest", "ccmp")):
                op += " " + flags
            if op == "imul" and len(args) == 2 and re.fullmatch(r"-?\d+", args[1]):
                args.insert(1, args[0])
            if op in system_encoding.SPECIAL:
                raw = system_encoding.encode(op, args, error)
                lines.append(".byte " + ",".join(map(str, raw)))
            elif op in transfer_encoding.SPECIAL:
                raw = transfer_encoding.encode(op, args, error, store_form)
                lines.append(".byte " + ",".join(map(str, raw)))
            elif op in EXTENDED:
                raw = extended.encode(EXTENDED[op], args, error)
                lines.append(".byte " + ",".join(map(str, raw)))
            else:
                lines.append(f"{prefix} {op} {', '.join(args)}".strip())
        else:
            raise ValueError(error)
    for number, (index, name) in references.items():
        if name not in labels:
            raise ValueError(f"पंक्ति {number} पर अज्ञात लेबल {name}")
        if "{label}" in lines[index]:
            lines[index] = lines[index].replace("{label}", labels[name])
        else:
            lines[index] += " " + labels[name]
    obj = directory / "code.o"
    binary = directory / "code.bin"
    # A .word fixup can silently truncate a forward reference. Check the
    # full distances after LLVM has relaxed all the intervening jumps.
    if short_transactions:
        lines.append('.section .txdist,"a"')
        for number in short_transactions:
            target = labels[references[number][1]]
            lines.append(f".long {target} - .Ltx{number}")
    object_file("\n".join(lines) + "\n", obj)
    if short_transactions:
        distances = directory / "distances.bin"
        llvm("llvm-objcopy", "-O", "binary", "--only-section=.txdist", obj, distances)
        raw = distances.read_bytes()
        for index, number in enumerate(short_transactions):
            distance = int.from_bytes(raw[4 * index:4 * index + 4], "little", signed=True)
            if not -32768 <= distance <= 32767:
                raise ValueError(f"पंक्ति {number} पर लघु लक्ष्य सीमा से बाहर है")
    llvm("llvm-objcopy", "-O", "binary", "--only-section=.text", obj, binary)
    return binary.read_bytes()


def read_mask_jump(data, offset):
    short = data[offset:offset + 2] == b"\xc4\xe0"
    size = 5 if short else 7
    raw = data[offset:offset + size]
    if len(raw) != size:
        return None
    field, opcode = raw[2:4] if short else raw[1:3]
    if not short and raw[0] != 0xc5:
        return None
    if field & 0xc7 != (0x40 if short else 0xc0) or opcode not in ((0x74, 0x75) if short else (0x84, 0x85)):
        return None
    op = "jknzd" if opcode & 1 else "jkzd"
    register = register_name(f"k{7 - ((field >> 3) & 7)}")
    displacement = int.from_bytes(raw[4 if short else 3:], "little", signed=True)
    target = offset + size + displacement
    return size, op, register, target


def special_instruction(data, offset):
    if data[offset] in (0x62, 0x67, 0x26, 0x2e, 0x36, 0x3e, 0x64, 0x65):
        import conversion
        item = conversion.decode(data, offset)
        if item:
            return item
    return (read_mask_jump(data, offset) or extended.decode(EXTENDED, data, offset)
            or transfer_encoding.decode(data, offset) or system_encoding.decode(data, offset))


def instruction_listing(data, directory, *, udbg=False):
    # Replace only recognized extension instructions at decoder boundaries
    # with equal-length padding to preserve all relative branch offsets.
    obj = directory / "code.o"
    code = bytearray(data)
    special = {}
    while True:
        object_file(".byte " + ",".join(map(str, code)) + "\n", obj)
        listing = llvm("llvm-objdump", "-d", "--x86-asm-syntax=intel", "--no-show-raw-insn",
                       "--no-print-imm-hex", "--no-symbolize-operands", obj)
        entries = [(int(o, 16), t) for o, t in re.findall(r"(?m)^\s*([0-9a-f]+):\s*(.+)$", listing)]
        changed = False
        skip_until = 0
        for offset, text in entries:
            if offset < skip_until:
                continue
            # The debug opcodes overlap FEMMS and the 3DNow! opcode map.
            if (not udbg and code[offset:offset + 2] in (b"\x0f\x0e", b"\x0f\x0f")
                    and not text.startswith("<unknown>")):
                continue
            if not text.startswith("<unknown>") and code[offset] not in transfer_encoding.PREFIX_BYTES | system_encoding.PREFIX_BYTES | {0x67, 0x26, 0x2e, 0x36, 0x3e, 0x64, 0x65}:
                continue
            item = special_instruction(code, offset)
            if item is None and text.startswith("<unknown>"):
                if changed:
                    break
                raise ValueError(f"असमर्थित निर्देश (0x{offset:x})")
            if item is None:
                continue
            special[offset] = item
            skip_until = offset + item[0]
            code[offset:skip_until] = b"\x90" * item[0]
            changed = True
        if not changed:
            return entries, special


def comparison_mnemonic(op, operands, instruction):
    """Recover the immediate LLVM folds into a comparison predicate mnemonic."""
    integer_predicate = (op.startswith("vpcmp") and len(instruction) >= 7 and instruction[0] == 0x62
                         and instruction[1] & 7 == 3 and instruction[4] in (0x1e, 0x1f, 0x3e, 0x3f))
    if op in HINDI_OPS and (not integer_predicate or len(operands) == 4):
        return op, operands
    for stem, endings in (("vcmp", ("bf16", "pd", "ps", "ph", "sd", "ss", "sh")),
                          ("cmp", ("pd", "ps", "sd", "ss")), ("vpcmp", ("ub", "uw", "ud", "uq", "b", "w", "d", "q")),
                          ("vpcom", ("ub", "uw", "ud", "uq", "b", "w", "d", "q"))):
        if not op.startswith(stem):
            continue
        for ending in endings:
            if op.endswith(ending) and stem + ending in HINDI_OPS:
                return stem + ending, operands + [str(instruction[-1])]
    return op, operands


def disassemble_llvm(data, directory, *, udbg=False):
    if not data:
        return ""
    entries, special = instruction_listing(data, directory, udbg=udbg)
    instructions = {}
    targets = set()
    skip_until = 0
    prefixes = {}
    lock_offset = None
    for index, (offset, text) in enumerate(entries):
        end = entries[index + 1][0] if index + 1 < len(entries) else len(data)
        if offset < skip_until:
            continue
        if offset in special:
            if len(special[offset]) == 3:
                size, op, args = special[offset]
                skip_until = offset + size
                op = LOGIC_ALIASES.get(op, op)
                operands = args if op in VECTOR_FORMS else [decode_operand(arg, op) for arg in args]
                if op == "bndmov" and data[offset + 2] == 0x1b and args[0].startswith("bnd"):
                    operands[0] = "भंडारण " + operands[0]
                instructions[offset] = (op, operands)
                continue
            size, op, register, target = special[offset]
            skip_until = offset + size
            targets.add(target)
            label = "स्थान" + str(target).translate(TO_HINDI)
            instructions[offset] = (op, [register, ("लघु " if size == 5 else "") + label])
            continue
        parts = text.partition("#")[0].split(None, 1)
        if parts[0] == "lock" and len(parts) == 1:
            lock_offset = offset
            continue
        if lock_offset is not None:
            prefixes[lock_offset] = "lock"
            offset, lock_offset = lock_offset, None
        if parts[0] in HINDI_PREFIXES:
            prefixes[offset] = parts[0]
            parts = parts[1].split(None, 1)
        elif data[offset] == 0xd5 and parts[0] != "jmpabs":
            prefixes[offset] = "{rex2}"
        wide = parts[0] == "movabs"
        op = JUMP_ALIASES.get(parts[0], parts[0])
        op = ARITHMETIC_ALIASES.get(op, op)
        op = LOGIC_ALIASES.get(op, op)
        op = TRANSFER_ALIASES.get(op, op)
        op = SYSTEM_ALIASES.get(op, op)
        operand_text = parts[1] if len(parts) == 2 else ""
        if op.startswith(("ctest", "ccmp")):
            match = re.fullmatch(r"\{dfv=([^}]*)\}\s+(.+)", operand_text)
            if not match:
                raise ValueError(f"असमर्थित ध्वज (0x{offset:x})")
            names = [HINDI_FLAGS[flag] for flag in match[1].split(",") if flag]
            operand_text = match[2]
        args = operand_text.split(",") if operand_text else []
        if op == "urdmsr" and len(args) == 2:
            # XED and LLVM 23 use opposite orders for the register form.
            import xed_codec
            xed = xed_codec.decode(data[offset:end])
            if xed and xed[2] == op:
                operands = xed_codec.render(xed).split(None, 1)[1]
                instructions[offset] = (op, [arg.strip() for arg in operands.split(",")])
                continue
        if op == "sha256rnds2" and args[-1].strip() == "xmm0":
            args.pop()
        op, args = comparison_mnemonic(op, args, data[offset:end])
        if op not in HINDI_OPS:
            raise ValueError(f"असमर्थित निर्देश {op} (0x{offset:x})")
        if op in STRING_TRANSFERS and (op not in {"movsd", "cmpsd"} or "es:" in operand_text):
            args = []
            if op in STRING_TESTS and prefixes.get(offset) == "rep":
                prefixes[offset] = "repe"
        elif op in JUMPS | {"call", "xbegin"} and operand_text.startswith("0x"):
            target = int(args[0].split()[0], 0)
            targets.add(target)
            args = ["स्थान" + str(target).translate(TO_HINDI)]
            if op == "xbegin" and data[offset] == 0x66:
                args[0] = "लघु " + args[0]
            long_jump = (op in FLAG_JUMPS and data[offset] == 0x0f) or (op == "jmp" and data[offset] == 0xe9)
            if long_jump and -128 <= target - offset - 2 <= 127:
                args[0] = "दीर्घ " + args[0]
        else:
            if op in {"call", "jmp"} and operand_text.startswith("["):
                args[0] = "tbyte ptr " + args[0]
            if op in {"int", "xabort", "hreset"} and args[0].startswith("-"):
                args[0] = str(int(args[0]) & 255)
            args = [decode_operand(arg.strip(), f"असमर्थित संकार्य (0x{offset:x})") for arg in args]
            if wide and len(args) == 2 and re.fullmatch(r"-?[०-९]+", args[1]):
                if -(2**31) <= int(args[1].translate(TO_ASCII)) < 2**31:
                    args[1] = "दीर्घ " + args[1]
            elif wide:
                args = ["दीर्घ " + arg if "[" in arg else arg for arg in args]
            if op.startswith(("ctest", "ccmp")) and names:
                args[0] = "{ध्वज=" + "+".join(names) + "} " + args[0]
            if op in SHIFTS and len(args) == 1:
                args.append("१")
            if op in {"push", "pop", "enter", "leave", "ret", "retf"}:
                if data[offset] == 0x66 and (op in {"enter", "leave", "ret", "retf"} or
                                              args[0] in {HINDI_REGS["fs"], HINDI_REGS["gs"]} or
                                              re.fullmatch(r"-?[०-९]+", args[0])):
                    args = ["१६-बिट " + args[0], *args[1:]] if args else ["१६-बिट"]
                elif parts[0] == "retfq":
                    args = ["६४-बिट " + args[0]] if args else ["६४-बिट"]
        instructions[offset] = (op, args)
    if lock_offset is not None or not targets <= instructions.keys() | {len(data)}:
        raise ValueError("छलाँग का लक्ष्य निर्देश की सीमा पर नहीं है")
    lines = []
    previous = None
    for address in [*instructions, len(data)]:
        if address in targets:
            lines.append("स्थान" + str(address).translate(TO_HINDI) + ":")
        if address in instructions:
            op, args = instructions[address]
            if previous == "wait" and op in WAIT_FORMS and address not in targets:
                lines.pop()
                op = WAIT_FORMS[op]
            if op in ZERO_JUMPS:
                # A direct jump to this instruction can bypass the preceding CMP.
                op = ZERO_JUMPS[op]
                if previous == "cmp" and address not in targets:
                    op = EQUALITY_JUMPS[op]
            line = " ".join([HINDI_OPS[op], ", ".join(args)]).strip()
            if address in prefixes:
                line = HINDI_PREFIXES[prefixes[address]] + " " + line
            if previous == "cmp" and address not in targets:
                if op in SIGNED_JUMPS:
                    line += " ; सच्चिह्न तुलना"
                elif op in UNSIGNED_JUMPS:
                    line += " ; अचिह्नित तुलना"
            lines.append(line)
            previous = op
    source = "\n".join(lines) + "\n"
    if assemble_llvm(source, directory) != data:
        raise ValueError("इन बाइटों के लिए हूबहू पुनः संयोजन संभव नहीं है")
    return source


def assemble(source, directory):
    if re.search(r"[0-9xXr]", source):
        source = "\n".join(normalize_numbers(line.partition(";")[0]) for line in source.splitlines())
    # A completely specified listing has no relocations. It can be encoded
    # directly, including relative offsets outside the input byte stream.
    if len(source) >= 512 and source.startswith("रूप एक्स-ई-डी-"):
        import xed_address
        import xed_batch
        import xed_immediate
        encoded = xed_immediate.assemble(source) or xed_address.assemble(source) or xed_batch.assemble(source)
        if encoded is not None:
            return encoded
    lines = [unicodedata.normalize("NFC", raw.partition(";")[0].strip()) for raw in source.splitlines()]
    if all(not line or line.endswith(":") or line.startswith(("रूप ", "बाइट ")) for line in lines):
        import forms
        data = bytearray()
        labels = set()
        for number, line in enumerate(lines, 1):
            if line.endswith(":"):
                check_label(line[:-1], labels, number)
                labels.add(line[:-1])
                continue
            if line:
                try:
                    if line.startswith("बाइट "):
                        data.append(forms.number(line.removeprefix("बाइट ")))
                    else:
                        data.extend(forms.annotated(line, len(data)))
                except (ValueError, KeyError, OverflowError) as error:
                    raise ValueError(f"पंक्ति {number} पर {error}") from error
        return bytes(data)
    try:
        return assemble_llvm(source, directory)
    except ValueError as original:
        import forms
        import xed_codec
        overrides = {}
        for number, line in enumerate(lines, 1):
            if not line or line.endswith(":"):
                continue
            if xed_codec.library() and not line.startswith("रूप "):
                try:
                    overrides[number] = xed_codec.encode(line)
                    continue
                except (ValueError, KeyError, OverflowError):
                    pass
            try:
                overrides[number] = forms.assemble_operand_form(line)
            except (ValueError, KeyError, OverflowError) as error:
                if line.startswith("रूप "):
                    raise ValueError(f"पंक्ति {number} पर {error}") from error
        if not overrides:
            raise original
        return assemble_llvm(source, directory, overrides)


def disassemble(data, directory, *, udbg=False, show_forms=False):
    if not data:
        return ""
    if show_forms and len(data) >= 512:
        import xed_address
        import xed_batch
        import xed_immediate
        listing = xed_immediate.disassemble(data) or xed_address.disassemble(data) or xed_batch.disassemble(data)
        if listing is not None and assemble(listing, directory) == data:
            return listing
    if not show_forms:
        try:
            return disassemble_llvm(data, directory, udbg=udbg)
        except (ValueError, IndexError, KeyError, OverflowError):
            pass
    import forms
    return forms.disassemble(data, directory, udbg)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    for name, help_text in (
        ("compile", "emit Hindi assembly from source, LLVM IR or Intel assembly"),
        ("build", "assemble and link compiler-generated HASM"),
        ("asm", "assemble a flat Hindi listing to raw code bytes"),
        ("dis", "disassemble raw bytes or extract executable sections from PE/ELF"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("source", type=Path)
        command.add_argument("output", type=Path)
        if name in ("compile", "build"):
            command.add_argument("--bhash-jar", type=Path, help="Bhash compiler JAR with native runtime")
        if name == "compile":
            command.add_argument("--compiler", help="alternative frontend accepting -S -masm=intel")
            command.add_argument("-O", choices=["0", "1", "2", "3", "s"], default="0")
        if name == "build":
            command.add_argument("-c", "--object", action="store_true", help="write just the object file")
            command.add_argument("--link-input", type=Path, action="append", default=[], help="additional object or library")
        if name == "dis":
            command.add_argument("--udbg", action="store_true", help="prefer RDUDBG and WRUDBG for raw bytes")
            command.add_argument("--forms", action="store_true", help="show encoding forms for raw bytes")
            command.add_argument("--function", help="extract a named function from a PE or ELF file")
            command.add_argument("--map", type=Path, help="Windows linker map for --function")
    args = parser.parse_args()
    try:
        if args.source.resolve() == args.output.resolve():
            raise ValueError("Choose a different output path")
        if args.mode == "compile":
            import native
            native.compile_source(args.source, args.output, args.bhash_jar, args.compiler, args.O)
            return
        if args.mode == "build":
            import native
            native.build(args.source, args.output, args.bhash_jar, not args.object, args.link_input)
            return
        if args.mode == "dis":
            raw = args.source.read_bytes()
            if args.map and not args.function:
                raise ValueError("--map requires --function")
            if raw.startswith((b"MZ", b"\x7fELF")) or args.function or args.map:
                import executable
                executable.extract(args.source, args.output, args.function, args.map)
                return
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
            if args.mode == "asm":
                source = args.source.read_text(encoding="utf-8-sig")
                if source.startswith(("; Hi-Assembly x86-64 ", "; हिंदी-असेंबली ")):
                    raise ValueError("Use build for a compiler listing, or build -c for an object file")
                data = assemble(source, Path(temp))
            else:
                data = disassemble(raw, Path(temp), udbg=args.udbg, show_forms=args.forms).encode("utf-8")
            args.output.write_bytes(data)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    sys.modules["hindi"] = sys.modules[__name__]
    main()
