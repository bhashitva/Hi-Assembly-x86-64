# Hi-Assembly x86-64

**See a program in Hindi assembly before it becomes machine code, or recover Hindi assembly from an existing x86-64 executable.**

[Run the factorial showcase](docs/PROGRAMS.md#run-the-bhash-showcase) · [Installation](docs/SETUP.md) · [हिंदी में शुरू करें](docs/HI.md) · [HASM file format](docs/HASM.md) · [Instruction dictionary](docs/INSTRUCTIONS.html) · [Instruction workbook](docs/Hindi-x86-64.xlsx)

हिंदी में पढ़ें · [HASM फ़ाइल का प्रारूप](docs/HASM-hi.md) · [x86-64 निर्देशों की संदर्शिका](docs/INSTRUCTIONS-hi.html)

## Download the v1.0.0 release files

| PDF | English | हिंदी |
| --- | --- | --- |
| HASM format | [HASM.pdf](https://github.com/bhashitva/Hi-Assembly-x86-64/releases/download/v1.0.0/HASM.pdf) | [HASM-hi.pdf](https://github.com/bhashitva/Hi-Assembly-x86-64/releases/download/v1.0.0/HASM-hi.pdf) |
| x86-64 instruction reference | [INSTRUCTIONS.pdf](https://github.com/bhashitva/Hi-Assembly-x86-64/releases/download/v1.0.0/INSTRUCTIONS.pdf) | [INSTRUCTIONS-hi.pdf](https://github.com/bhashitva/Hi-Assembly-x86-64/releases/download/v1.0.0/INSTRUCTIONS-hi.pdf) |

[Download the instruction and register workbook (Excel)](https://github.com/bhashitva/Hi-Assembly-x86-64/releases/download/v1.0.0/Hindi-x86-64.xlsx)

Keep both PDFs for a language in the same folder with their original names so the format guide's instruction indexes can open the reference.

## Follow one program from source to executable and back

The [Bhash source](examples/factorial.bhash) computes 5! and prints **१२०**. These are the actual Windows listings from the showcase. You can read them here without installing a compiler.

| Stage | File | What to look for |
| --- | --- | --- |
| 1. Source | [factorial.bhash](examples/factorial.bhash) | `फल = फल * क` multiplies the running result by the counter. |
| 2. Before assembly | [factorial.hasm](examples/factorial.hasm) | Find `फलन०:` and the loop under `.खंड२_१:`. Bhash writes the labels, directives and comments in Devanagari. |
| 3. Machine code | `factorial.exe` | Bhash links the program with its runtime. Running it prints `१२०`. |
| 4. Rebuild from Hindi assembly | `factorial-rebuilt.exe` | Hi-Assembly assembles `factorial.hasm` and links the Bhash runtime. The second executable also prints `१२०`. |
| 5. After disassembly | [factorial.recovered.hasm](examples/factorial.recovered.hasm) | Find `फलन०:` and the loop at `स्थान१४६:`. Reassembly reproduced all 231 bytes of the function. |

The multiplication appears in both files.

```text
सच्चिह्न-गुणा आर-ए-एक्स, ६४ [आर-एस-पी + १०४]
रूप २०७२ सच्चिह्न-गुणा आर-ए-एक्स, ६४ [आर-एस-पी + १०४]
```

The first line comes directly from Bhash’s `--emit-hasm` listing. The second includes the exact encoding form from the executable. The compiler listing carries labels, linker symbols and data. The recovered listing describes the bytes that actually exist in the executable, including numeric branch displacements.

## Run the showcase

Install [Python, LLVM and iced-x86](docs/SETUP.md), a JDK 17 or newer and the Bhash LLVM 18 native toolchain. Download [Bhash 0.36.0](https://github.com/bhashitva/bhash/releases/tag/bhash-0.36.0) and place its compiler JAR in the Hi-Assembly repository root. The [step-by-step guide](docs/PROGRAMS.md#run-the-bhash-showcase) includes the download and checksum links.

```sh
git clone https://github.com/bhashitva/Hi-Assembly-x86-64.git
cd Hi-Assembly-x86-64
python -m pip install -r requirements.txt
python -X utf8 examples/showcase.py --bhash-jar bhash-compiler-0.36.0.jar
```

The script invokes Bhash with `--target native --debug --emit-hasm`, then [builds a second executable from the emitted file](docs/PROGRAMS.md#step-3-build-an-executable-from-factorialhasm). It checks that both print `१२०`. The output directory is `build/factorial-demo/`.

## Use your own program

```sh
python -X utf8 hindi.py compile program.c build/program.hasm
python -X utf8 hindi.py build build/program.hasm build/program.exe
python -X utf8 hindi.py dis build/program.exe build/listings
```

On Linux, use `build/program` as the executable name. The three commands can run independently. For an existing executable, start with `dis`. The output directory receives one `.hasm` file per executable section. Supply `--function NAME` to isolate one routine when a linker map or symbol table is available.

The compiler bridge supports C, C++, standalone Bhash programs, Rust library code and LLVM IR. For other languages, use a compiler that can emit x86-64 Intel assembly, then pass the `.s` file to `compile`. The [guide](docs/PROGRAMS.md#other-languages) explains the required syntax and how to provide runtime libraries. The executable reader supports Windows PE32+ and Linux ELF64 on x86-64.

## Write Hindi assembly directly

For handwritten routines and raw byte streams, use `asm` and `dis`. See the [Hindi syntax and C calling example](docs/USAGE.md) and the [encoding reference](docs/REFERENCE.md).

```sh
python -X utf8 hindi.py asm sum.hasm sum.bin
python -X utf8 hindi.py dis sum.bin decoded.hasm
python -X utf8 hindi.py asm decoded.hasm rebuilt.bin
python -c "from pathlib import Path; assert Path('sum.bin').read_bytes() == Path('rebuilt.bin').read_bytes()"
```

The [sum routine](sum.hasm) returns 15 in RAX, spelled `आर-ए-एक्स`. This workflow produces 23 raw instruction bytes. Use `build` for the compiler listing that carries the information needed to link a program.

## Verify the installation

```sh
python -X utf8 -m unittest -v test_forms test_program
```

The base installation runs 10 tests. The full Windows configuration with the optional [Intel XED libraries](docs/SETUP.md#optional-intel-xed-support) runs 23. The [reference](docs/REFERENCE.md) records the larger register, address and immediate sweeps, including the limits of their coverage.
