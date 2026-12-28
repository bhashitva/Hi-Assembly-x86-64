# Hi-Assembly x86-64

**See a program in Hindi assembly before it becomes machine code, or recover Hindi assembly from an existing x86-64 executable.**

[Run the factorial showcase](docs/PROGRAMS.md#run-the-bhash-showcase) · [Installation](docs/SETUP.md) · [हिंदी में शुरू करें](docs/HI.md) · [Instruction workbook](docs/Hindi-x86-64.xlsx)

## Follow one program from source to executable and back

The [Bhash source](examples/factorial.bhash) computes 5! and prints **१२०**. These are the actual Windows listings from the showcase. You can read them here without installing a compiler.

| Stage | File | What to look for |
| --- | --- | --- |
| 1. Source | [factorial.bhash](examples/factorial.bhash) | `फल = फल * क` multiplies the running result by the counter. |
| 2. Before assembly | [factorial.hasm](examples/factorial.hasm) | Find `bfn0:` and the loop under `.LBB2_1:`. Bhash writes this file before assembling the program. |
| 3. Machine code | `factorial.exe` | The linker resolves function calls and includes the Bhash runtime. Running the program prints `१२०`. |
| 4. After disassembly | [factorial.recovered.hasm](examples/factorial.recovered.hasm) | The disassembler recovered the 231-byte function from the executable and verified that reassembling it reproduced every byte. |

The multiplication appears in both files.

```text
सच्चिह्न-गुणा आर-ए-एक्स, ६४ [आर-एस-पी + १०४]
रूप २०७२ सच्चिह्न-गुणा आर-ए-एक्स, ६४ [आर-एस-पी + १०४]
```

The first line comes from Bhash’s `--emit-hasm` option. The second includes the exact encoding form from the executable. The compiler listing carries labels, linker symbols and data. The recovered listing describes the bytes that actually exist in the executable, including numeric branch displacements.

## Run the showcase

Install [Python, LLVM and iced-x86](docs/SETUP.md), a JDK 17 or newer and the [Bhash 0.35.0 compiler JAR](https://github.com/bhashitva/bhash/releases/tag/bhash-0.35.0). Install the Bhash LLVM 18 native toolchain and LLVM's inspection tools. Run these commands from a shell with the tools available.

```sh
git clone https://github.com/bhashitva/Hi-Assembly-x86-64.git
cd Hi-Assembly-x86-64
python -m pip install -r requirements.txt
python -X utf8 examples/showcase.py --bhash-jar path/to/bhash-compiler-0.35.0.jar
```

The script runs `java -jar bhash-compiler-0.35.0.jar compile` with `--target native --debug --emit-hasm` and writes its files under `build/factorial-demo/`. The [step-by-step guide](docs/PROGRAMS.md) explains the individual commands, the compiler prerequisites and how to inspect every executable section.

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
