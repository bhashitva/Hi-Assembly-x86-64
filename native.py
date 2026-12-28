"""Translate compiler-generated Intel assembly before assembly and linking."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

import hindi as h


HEADER = "; Hi-Assembly x86-64"
TARGET = "x86_64-pc-windows-msvc" if sys.platform == "win32" else "x86_64-unknown-linux-gnu"
ROOT = Path(__file__).resolve().parent
SIZES = {"byte": 8, "word": 16, "dword": 32, "qword": 64, "tbyte": 80,
         "xmmword": 128, "ymmword": 256, "zmmword": 512}
PTR = {str(bits).translate(h.TO_HINDI): size for size, bits in SIZES.items()}
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|[a-zA-Z_.$@][\w.$@]*|0[xX][0-9a-fA-F]+|[0-9]+')
REGISTER = re.compile(r"[ऀ-ॿ]+(?:-[ऀ-ॿ०-९]+)+")
DIRECTIVE = re.compile(r"\.(?:[a-zA-Z_][\w.]*)\b")
LABEL = re.compile(r'(?:[a-zA-Z_.$@][\w.$@]*|"[^"]+"):')


def tool(name):
    path = shutil.which(name)
    if path:
        return path
    if sys.platform == "win32":
        return str(Path("C:/Program Files/LLVM/bin", name + ".exe"))
    raise ValueError(f"Install {name} and add it to PATH")


def run(*command):
    result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError(result.stderr.strip() or result.stdout.strip() or f"{command[0]} failed")


def bhash_jar(path):
    value = path or os.environ.get("BHASH_JAR")
    if not value or not Path(value).is_file():
        raise ValueError("Bhash requires --bhash-jar PATH or BHASH_JAR (compiler 0.34.0)")
    return Path(value).resolve()


def operand_to_hindi(text):
    def token(match):
        word = match[0]
        if word.lower() in h.HINDI_REGS:
            return h.HINDI_REGS[word.lower()]
        if word[0].isdigit():
            return str(int(word, 16 if word.lower().startswith("0x") else 10)).translate(h.TO_HINDI)
        return word

    text = re.sub(r"\b(" + "|".join(SIZES) + r")\s+ptr\b",
                  lambda m: str(SIZES[m[1].lower()]), text, flags=re.I)
    return TOKEN.sub(token, text)


def operand_to_intel(text):
    text = re.sub(r"([०-९]+)\s+(?=(?:[ऀ-ॿ-]+:)?\[)",
                  lambda m: PTR[m[1]] + " ptr " if m[1] in PTR else m[0], text)
    text = REGISTER.sub(lambda m: h.REGS.get(m[0], m[0]), text)
    return text.translate(h.TO_ASCII)


def translate_instruction(line, previous):
    word, _, args = line.partition(" ")
    prefixes = []
    while word in h.HINDI_PREFIXES:
        prefixes.append(h.HINDI_PREFIXES[word])
        word, _, args = args.strip().partition(" ")
    op = h.JUMP_ALIASES.get(word, h.TRANSFER_ALIASES.get(word, h.LOGIC_ALIASES.get(word, word)))
    if op not in h.HINDI_OPS:
        raise ValueError(f"Unsupported Intel mnemonic {word}")
    if op in h.ZERO_JUMPS:
        op = h.ZERO_JUMPS[op]
        if previous == "cmp":
            op = h.EQUALITY_JUMPS[op]
    args = operand_to_hindi(args)
    if word == "movabs":
        args = "दीर्घ " + args
    return " ".join([*prefixes, h.HINDI_OPS[op], args]).strip(), op


def translate_assembly(source, language, target):
    """Keep symbols and non-instruction records needed by the native linker."""
    if not re.search(r"(?m)^\s*\.intel_syntax\s+noprefix\b", source):
        raise ValueError("Expected x86-64 Intel assembly with .intel_syntax noprefix")
    lines = [f"{HEADER} {language} {target}"]
    previous = None
    for number, raw in enumerate(source.splitlines(), 1):
        # Compiler comments can follow quoted string data containing a hash.
        line = re.sub(r'"(?:\\.|[^"\\])*"|#.*', lambda m: "" if m[0].startswith("#") else m[0], raw).strip()
        if not line:
            continue
        if LABEL.fullmatch(line):
            lines.append(line)
            previous = None
        elif DIRECTIVE.match(line) or re.fullmatch(r"[\w.@$]+\s*=\s*[-\w.@$]+", line):
            lines.append(";@ " + line)
        else:
            try:
                item, previous = translate_instruction(re.sub(r"\s+", " ", line), previous)
                lines.append(item)
            except ValueError as exc:
                raise ValueError(f"Compiler assembly line {number}: {exc}") from exc
    return "\n".join(lines) + "\n"


def intel_assembly(source):
    """Rebuild compiler assembly from the Hindi instructions and linker records."""
    lines = []
    for number, raw in enumerate(source.splitlines(), 1):
        line = raw.strip()
        if line.startswith(";@ "):
            directive = line[3:].strip()
            if not (DIRECTIVE.match(directive) or re.fullmatch(r"[\w.@$]+\s*=\s*[-\w.@$]+", directive)):
                raise ValueError(f"Invalid linker record on line {number}")
            if re.search(r"(?i)\.(?:include|incbin|macro|irp|irpc|rept)\b", directive):
                raise ValueError(f"Unsupported directive on line {number}")
            lines.append(directive)
            continue
        line = line.partition(";")[0].strip()
        if not line:
            continue
        if LABEL.fullmatch(line):
            lines.append(line)
            continue
        name, _, args = line.partition(" ")
        prefixes = []
        while name in h.PREFIXES:
            prefixes.append(h.PREFIXES[name])
            name, _, args = args.strip().partition(" ")
        if name not in h.OPS:
            raise ValueError(f"Unknown Hindi instruction on line {number}: {name}")
        op = h.OPS[name]
        if op == "mov" and args.startswith("दीर्घ "):
            op, args = "movabs", args.removeprefix("दीर्घ ")
        lines.append(" ".join([*prefixes, op, operand_to_intel(args)]).strip())
    return "\n".join(lines) + "\n"


def compile_source(source, output, jar=None, compiler=None, optimization="0"):
    source = source.resolve()
    suffix = source.suffix.lower()
    language = {".c": "c", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp",
                ".bhash": "bhash", ".rs": "rust", ".ll": "ir", ".s": "intel", ".asm": "intel"}.get(suffix)
    if sys.platform not in ("win32", "linux"):
        raise ValueError("The compiler bridge targets Windows or Linux x86-64")
    if not language and not compiler:
        raise ValueError("Use C, C++, Bhash, Rust, LLVM IR, Intel assembly or --compiler with an x86-64 frontend")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        assembly = Path(temp) / "program.s"
        if language == "intel":
            assembly = source
        elif language == "rust" and not compiler:
            run("rustc", "--crate-type", "lib", "--emit", "asm", "-C", "panic=abort",
                "-C", "llvm-args=-x86-asm-syntax=intel", "-C", "opt-level=" + optimization,
                source, "-o", assembly)
        else:
            if language == "bhash":
                ir = Path(temp) / "program.ll"
                run("java", "-cp", bhash_jar(jar), ROOT / "BhashBridge.java", source, ir)
                source = ir
            frontend = compiler or tool("clang++" if language == "cpp" else "clang")
            options = [] if compiler else ["-target", TARGET, "-fno-addrsig", "-Wno-override-module"]
            run(frontend, *options, "-S", "-O" + optimization, "-masm=intel", source, "-o", assembly)
        listing = translate_assembly(assembly.read_text(encoding="utf-8-sig"), language or "external", TARGET)
        output.write_text(listing, encoding="utf-8")


def build(source, output, jar=None, link=True, extra=()):
    text = source.read_text(encoding="utf-8-sig")
    match = re.fullmatch(re.escape(HEADER) + r" (\w+) ([\w-]+)", text.partition("\n")[0].strip())
    if not match or match[2] != TARGET:
        raise ValueError("Build requires compiler-generated HASM for this host target")
    language = match[1]
    if language == "rust" and link:
        raise ValueError("Use build -c for Rust library code, then link it with the appropriate host runtime")
    output.parent.mkdir(parents=True, exist_ok=True)
    driver = tool("clang++" if language == "cpp" else "clang")
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        directory = Path(temp)
        program = directory / "program.s"
        program.write_text(intel_assembly(text), encoding="utf-8")
        obj = directory / "program.o"
        run(driver, "-target", TARGET, "-c", program, "-o", obj)
        if not link:
            shutil.copyfile(obj, output)
            return
        objects = [obj]
        libraries = []
        if language == "bhash":
            try:
                with ZipFile(bhash_jar(jar)) as archive:
                    for filename in ("bhash_runtime.c", "bhash_runtime.h"):
                        (directory / filename).write_bytes(archive.read("dev/bhash/backend/native/" + filename))
            except (BadZipFile, KeyError) as exc:
                raise ValueError("The compiler JAR must contain the Bhash native runtime") from exc
            runtime = directory / "runtime.o"
            run(driver, "-target", TARGET, "-std=c17", "-O2", "-c", directory / "bhash_runtime.c", "-o", runtime)
            objects.append(runtime)
            libraries += ["-lshell32"] if sys.platform == "win32" else ["-lm"]
        if sys.platform == "win32":
            map_file = output.with_suffix(".map").resolve()
            libraries += ["-fuse-ld=lld", "-Wl,/map:" + str(map_file)]
        run(driver, "-target", TARGET, *objects, *libraries, *extra, "-o", output)
