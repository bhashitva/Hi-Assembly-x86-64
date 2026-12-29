# Using Hindi assembly in a program

[Setup](SETUP.md) · [Instruction names](Hindi-x86-64.xlsx) · [Encoding reference](REFERENCE.md)

For compiling a high-level source file or disassembling an existing executable, start with the [program guide](PROGRAMS.md). This page covers handwritten Hindi assembly and raw code.

Run the commands from the repository root after installing the prerequisites. The examples use `python` for the virtual environment's interpreter. In PowerShell, use `& .\.venv\Scripts\python.exe` in its place if the environment is inactive.

## Write a source file

Save the text as UTF-8 with a `.hasm` extension. Put one instruction or label on each line. Use ordinary commas between operands, a colon after a label and a semicolon before a comment. Spell register letters with hyphens.

Use Devanagari or ASCII digits for decimal numbers. Prefix hexadecimal numbers with `0x`, `0r` or `0X`. The initial zero can also be `०`. The values `२५५`, `255`, `0xFF`, `0rff` and `0XFF` are equal. Place a minus sign before the prefix, as in `-०r१०`. A leading zero alone keeps the number decimal.

~~~asm
रखो आर-8, 0xFF
रखो आर-ए-एक्स, 64 [आर-एस-पी + आर-8*४ - 0r10]
लौटो
~~~

| Hindi | Meaning |
| --- | --- |
| `रखो आर-ए-एक्स, ५` | MOV RAX, 5 |
| `जोड़ो आर-ए-एक्स, आर-सी-एक्स` | Add RCX to RAX |
| `घटाना आर-ए-एक्स, ३` | SUB RAX, 3 |
| `घटाओ आर-ए-एक्स` | DEC RAX, a decrement by one |
| `रखो आर-ए-एक्स, ६४ [आर-बी-एक्स + आर-सी-एक्स*८ + १६]` | Load 64 bits from RBX + RCX × 8 + 16 |
| `लौटो` | Return to the caller |

A width before brackets gives the operand size in bits. An index scale can be 1, 2, 4 or 8. The address in the load example must point to readable memory when the code runs. The assembler checks the encoding and operand syntax.

To look up a spelling without a spreadsheet application, run this command for a mnemonic such as SUB. The reverse lookup uses the Hindi spelling.

~~~sh
python -X utf8 -c "import hindi; print(hindi.HINDI_OPS['sub']); print(hindi.OPS['घटाना'])"
~~~

### Comparisons and branches

Use a label for a branch target inside the same file. The assembler calculates the displacement when the code changes.

~~~asm
तुलना आर-ए-एक्स, आर-बी-एक्स
बराबर-पर-कूदो समान
घटाना आर-ए-एक्स, आर-बी-एक्स
समान:
लौटो
~~~

The same two machine conditions can mean equality or a zero result. After CMP, the disassembler uses `बराबर-पर-कूदो` and `असमान-पर-कूदो` for JE and JNE. After DEC or TEST, it uses `शून्य-पर-कूदो` and `अशून्य-पर-कूदो` for JZ and JNZ. This is a local inference from the preceding instruction. After CMP, signed greater-than uses `बड़ा-पर-कूदो` and unsigned above uses `ऊपर-पर-कूदो`.

## Assemble and inspect a file

Create the output folder before running the CLI. The assembler writes a flat binary, and the disassembler writes UTF-8 source. Both commands take the input path first and the destination path second.

~~~sh
python -c "from pathlib import Path; Path('build').mkdir(exist_ok=True)"
python -X utf8 hindi.py asm sum.hasm build/sum.bin
python -X utf8 hindi.py dis build/sum.bin build/sum.hasm
python -X utf8 hindi.py dis build/sum.bin build/sum-forms.hasm --forms
python -X utf8 hindi.py asm build/sum-forms.hasm build/rebuilt.bin
python -c "from pathlib import Path; assert Path('build/sum.bin').read_bytes() == Path('build/rebuilt.bin').read_bytes()"
~~~

The ordinary listing gives the loop a generated name such as `स्थान१४`. The explicit listing exposes form numbers and may use `सापेक्ष` for a signed offset from the end of a branch. Use labels when changing the length of a routine. A relative offset stays fixed when you edit other instructions.

Use `--forms` for byte-level comparisons. For example, two equivalent MOV directions use different encodings. The form number retains that distinction.

~~~asm
रूप २८२ रखो आर-ए-एक्स, आर-बी-एक्स
रूप २८६ रखो आर-ए-एक्स, आर-बी-एक्स
~~~

The byte sequences are `48 89 D8` and `48 8B C3`. A colon followed by decimal bytes in a form preserves an encoding with otherwise unrepresentable bits. The assembler checks the bytes against the instruction and operands. To edit such a line, remove the entire form selector and let the assembler select a fresh encoding. See the [reference](REFERENCE.md) for XED forms, memory widths and alternate choices.

## Call Hindi assembly from C

The [Hindi routine](../examples/sum_to.hasm) computes the sum from 1 through a supplied limit. It starts with zero in RAX, checks RCX for zero, and adds the counter before decrementing it. The zero check prevents the counter from wrapping when the caller supplies zero. The routine returns in RAX and changes only volatile registers and flags. It uses no stack storage and makes no calls.

The [wrapper](../examples/sum_to.S) exports the symbol `hindi_sum_to` and includes the raw file with `.incbin`. Windows x64 already passes the first integer argument in RCX. Linux System V passes it in RDI, so the wrapper moves RDI to RCX. The [C caller](../examples/check.c) declares `uint64_t hindi_sum_to(uint64_t n)` and checks four results. Use small inputs for this linear-time example. Arithmetic wraps at 64 bits.

### Windows x64

Use an x64 Visual Studio developer shell with LLVM on PATH, the C++ build tools and the Windows SDK installed. Run these commands in PowerShell from the project root.

~~~powershell
New-Item -ItemType Directory -Force build
& .\.venv\Scripts\python.exe -X utf8 hindi.py asm examples/sum_to.hasm build/sum_to.bin
clang -target x86_64-pc-windows-msvc -c examples/sum_to.S -o build/sum_to.obj
clang -target x86_64-pc-windows-msvc -fuse-ld=lld examples/check.c build/sum_to.obj -o build/check.exe
.\build\check.exe
~~~

Use a Clang installation that includes `lld-link`, or omit `-fuse-ld=lld` to use the Visual Studio linker.

### Linux x86-64

Use an active Python environment and the native C toolchain.

~~~sh
mkdir -p build
python -X utf8 hindi.py asm examples/sum_to.hasm build/sum_to.bin
clang -c examples/sum_to.S -o build/sum_to.o
clang examples/check.c build/sum_to.o -o build/check
./build/check
~~~

Both builds should print the following and exit with status zero.

~~~text
sum_to(0) = 0
sum_to(1) = 1
sum_to(5) = 15
sum_to(100) = 5050
~~~

After changing the Hindi file, repeat the assembly, wrapper compilation and link steps. The wrapper embeds a copy of the bytes at compile time. Keep the argument registers and return convention consistent with the C declaration.

## Inspect code from an object file

For the Linux object built above, the text section contains only the wrapper and the Hindi function. Extract it and disassemble the bytes.

~~~sh
llvm-objcopy -O binary --only-section=.text build/sum_to.o build/linux-text.bin
python -X utf8 hindi.py dis build/linux-text.bin build/linux-text.hasm
~~~

The first line is `रखो आर-सी-एक्स, आर-डी-आई`, the Linux argument move. Inspect an unfamiliar object with `llvm-objdump -d --x86-asm-syntax=intel file.o` first. Choose a known instruction range. General objects can contain multiple functions, padding, data and unresolved relocations. Raw disassembly cannot recover symbol names or apply relocations. A whole EXE or ELF file includes headers that the CLI would interpret as instruction bytes.

## Newer instructions and diagnostics

With [Intel XED installed](SETUP.md#optional-intel-xed-support), try the following in a separate source file.

~~~asm
शून्य-विस्तार नीचे-पर-लगाओ ए-एल
वेक्टर-जोड़ो-बी-एफ़-१६ ज़ेड-एम-एम-१ {के-२} {शून्य}, ज़ेड-एम-एम-३, १६ [आर-२० + आर-२१*४ + ३२] {प्रसारण-३२}
~~~

Use `dis --forms` with the input and output paths to inspect the resulting `एक्स-ई-डी` forms. Encoding and disassembly can be done on a machine that lacks these CPU features. To run a routine, confirm that its instructions and register state are supported by the processor and operating system. The `asm` and `dis` commands only read and write files.

For an error, check the reported line, spelling, operand width and available backend. Inspect the form number if an instruction was copied from a disassembly. Unsupported instructions, truncated bytes or an encoding that cannot be reproduced exactly can stop disassembly. The [setup guide](SETUP.md#troubleshooting) covers missing dependencies.

[Microsoft x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention) · [System V x86-64 ABI](https://gitlab.com/x86-psABIs/x86-64-ABI) · [LLVM objcopy](https://llvm.org/docs/CommandGuide/llvm-objcopy.html)
