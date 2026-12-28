# Hi-Assembly x86-64

Write x86-64 assembly in Hindi and turn raw machine code back into a Devanagari listing. The assembler reads UTF-8 source, uses destination-first operands and spells each register letter separately. For example, RAX is `आर-ए-एक्स`.

**[हिंदी में शुरू करें](docs/HI.md)** · [Installation](docs/SETUP.md) · [Usage and C integration](docs/USAGE.md) · [Instruction reference](docs/REFERENCE.md) · [Download the workbook](docs/Hindi-x86-64.xlsx)

```asm
रखो आर-ए-एक्स, ०
रखो आर-सी-एक्स, ५
चक्र:
जोड़ो आर-ए-एक्स, आर-सी-एक्स
घटाओ आर-सी-एक्स
अशून्य-पर-कूदो चक्र
लौटो
```

This [example](sum.hasm) sums 1 through 5 and returns 15 in RAX. The CLI produces a flat sequence of code bytes. For a callable function, the [C example](docs/USAGE.md#call-hindi-assembly-from-c) puts those bytes in an object file with a named symbol and links it into a program.

## Quick start

Install Git, Python 3.11 and LLVM with `clang`, `llvm-objcopy` and `llvm-objdump`. The Windows checks used Python 3.11.9, LLVM 23.1.4 and iced-x86 1.21.0. The [setup guide](docs/SETUP.md) covers Windows, Linux, offline installation and optional Intel XED support.

```sh
git clone https://github.com/bhashitva/Hi-Assembly-x86-64.git
cd Hi-Assembly-x86-64
python -m venv .venv
```

Activate the environment with `. .venv/bin/activate` on Linux or use `.venv\Scripts\python.exe` in place of `python` in PowerShell. On systems that use `python3.11`, use that name to create the environment.

```sh
python -m pip install -r requirements.txt
python -X utf8 hindi.py asm sum.hasm sum.bin
python -X utf8 hindi.py dis sum.bin decoded.hasm
python -X utf8 hindi.py asm decoded.hasm rebuilt.bin
python -c "from pathlib import Path; a=Path('sum.bin').read_bytes(); assert a==Path('rebuilt.bin').read_bytes(); print(a.hex(' '))"
```

Expected output

```text
48 c7 c0 00 00 00 00 48 c7 c1 05 00 00 00 48 01 c8 48 ff c9 75 f8 c3
```

The disassembler checks the reassembled bytes before writing the listing. It reconstructs local labels from byte offsets. In this example, `चक्र` becomes `स्थान१४`. The original comments and label names are lost when assembling.

## What you can do

- **Write and inspect routines.** Use `asm` to assemble a source file and `dis` to inspect a raw code fragment. Use `--forms` on disassembly to see the selected opcode and operand forms.
- **Call a function from C.** The [worked example](docs/USAGE.md#call-hindi-assembly-from-c) accepts a 64-bit argument and handles Windows x64 and Linux System V register conventions.
- **Translate instruction names.** The [workbook](docs/Hindi-x86-64.xlsx) contains 2,118 entries including aliases, plus a register sheet. The [reference](docs/REFERENCE.md) explains memory, branches, vector operations, APX and encoding choices.
- **Check newer encodings.** Intel XED adds newer forms outside iced-x86. The [setup guide](docs/SETUP.md#optional-intel-xed-support) explains how to build the pinned version.

The tool operates in 64-bit mode. Supply an instruction stream that starts at an instruction boundary. For an executable or object file, extract a known code range first. The CLI has no linker, relocation handling or executable loader. Execution requires a compatible processor, operating system and calling convention.

## Verification

```sh
python -X utf8 -m unittest -v test_forms
```

The base installation runs six tests and skips 13 that require XED or its optional native libraries. The full Windows setup passed all 19 tests. The [reference](docs/REFERENCE.md) documents the larger register, address and immediate sweeps and their coverage limits.

## Project layout

| File | Purpose |
| --- | --- |
| [hindi.py](hindi.py) | CLI, Hindi vocabulary, labels, LLVM assembly and disassembly |
| [forms.py](forms.py) | iced-x86 encoding selection and byte-preserving output |
| [xed_codec.py](xed_codec.py) | Optional Intel XED adapter |
| [arithmetic.tsv](arithmetic.tsv), [logical.tsv](logical.tsv), [transfer.tsv](transfer.tsv), [remaining.tsv](remaining.tsv) | Instruction names, operand counts and encoding data |
| [examples/](examples/) | Hindi function, native wrapper and C caller |
| [test_forms.py](test_forms.py) | Regression tests, including explicit forms and round trips |

Keep the Python files and TSV tables together. The project reads the tables relative to its source files.
