# From a program to Hindi assembly and back

[Overview](../README.md) · [Installation](SETUP.md) · [Handwritten assembly](USAGE.md) · [Instruction reference](REFERENCE.md)

Bhash’s **--emit-hasm** option writes the Hindi listing before assembly and linking. For other languages, use Hi-Assembly’s **compile** and **build** commands. Use **dis** to inspect code in an executable. A single program may have more than one executable section.

## Run the Bhash showcase

Start with the [Bhash source](../examples/factorial.bhash). Its function `क्रमगुणित` starts with `फल = १`, multiplies by each integer from 2 through the limit and returns the result. The main function supplies 5 and prints 120.

The checked-in [compiler listing](../examples/factorial.hasm) and [recovered listing](../examples/factorial.recovered.hasm) let you follow the example without running any tools. To reproduce it, install the [base tools](SETUP.md), a full JDK 17 or newer and the [Bhash 0.35.0 compiler](https://github.com/bhashitva/bhash/releases/tag/bhash-0.35.0). Install the [Bhash LLVM 18 native toolchain](https://github.com/bhashitva/bhash/blob/main/docs/managed-native-toolchain.en.md) for Windows or Linux x86-64. The showcase also needs `llvm-nm` on PATH or in the default Windows LLVM directory. XED is optional for this example.

Download the [compiler JAR](https://github.com/bhashitva/bhash/releases/download/bhash-0.35.0/bhash-compiler-0.35.0.jar) and check it against the [published checksum](https://github.com/bhashitva/bhash/releases/download/bhash-0.35.0/bhash-compiler-0.35.0.jar.sha256). Place the JAR in the repository root, or supply its path.

From the repository root, run the following with the Python interpreter from your environment.

~~~sh
python -X utf8 examples/showcase.py --bhash-jar bhash-compiler-0.35.0.jar
~~~

The script builds and runs the included program, checks that it prints `१२०`, extracts `bfn0` from the executable and prints the multiplication instruction from each listing. The Windows example used Bhash 0.35.0, JDK 26, the Bhash LLVM 18.1.8 SDK, LLVM 23.1.4 for inspection and Python 3.11.9. The exact offsets depend on the compiler and linker.

| File in `build/factorial-demo/` | Contents |
| --- | --- |
| `factorial.hasm` | The whole program before assembly, with symbols and linker records |
| `factorial.exe` on Windows or `factorial` on Linux | The linked executable including the Bhash runtime |
| `factorial.recovered.hasm` | The actual factorial function recovered from the executable |
| `factorial.bin` | The original function bytes reconstructed from the recovered listing |

### Step 1. Compile with Hindi assembly output

~~~sh
java -jar bhash-compiler-0.35.0.jar compile examples/factorial.bhash --target native --debug --emit-hasm --source-root . -o build/factorial.exe
~~~

On Linux use `-o build/factorial`. Bhash writes `build/factorial.hasm` before assembling and linking the executable. The listing covers the program and its compiler-generated helpers. The runtime is compiled separately. The `--source-root .` option keeps machine-specific project paths out of the listing.

The showcase script converts the compiler's header, labels and directives to Devanagari after compilation. If you ran the Java command directly, use this step from the repository root to reproduce the same listing.

~~~sh
python -X utf8 -c "from pathlib import Path; import native; p = Path('build/factorial.hasm'); p.write_text(native.localize_listing(p.read_text(encoding='utf-8-sig')), encoding='utf-8')"
~~~

In the showcase listing, look for `फलन०:`. This is the Hindi spelling of the linker symbol `bfn0`. In the Windows example, the counter lives at `[आर-एस-पी + १०४]` and the running result at `[आर-एस-पी + ११२]`. The condition, multiply and increment are visible in this excerpt.

~~~asm
.खंड२_१:
रखो आर-ए-एक्स, ६४ [आर-एस-पी + १०४]
तुलना आर-ए-एक्स, ६४ [आर-एस-पी + १२०]
बड़ा-पर-कूदो .खंड२_३
रखो आर-ए-एक्स, ६४ [आर-एस-पी + ११२]
सच्चिह्न-गुणा आर-ए-एक्स, ६४ [आर-एस-पी + १०४]
रखो ६४ [आर-एस-पी + ११२], आर-ए-एक्स
रखो आर-ए-एक्स, ६४ [आर-एस-पी + १०४]
जोड़ो आर-ए-एक्स, १
रखो ६४ [आर-एस-पी + १०४], आर-ए-एक्स
कूदो .खंड२_१
~~~

The Hindi target header identifies the source language and platform. Lines beginning with `;@` carry directives such as `;@ .कोड` and `;@ .ढेर_आवंटन ४८`. Ordinary comments start with `;`. The builder resolves `बुलाओ अनुसरण_प्रवेश` to the runtime symbol `bh_trace_enter`.

For names without a Hindi alias, `चिह्न{…}` stores the original character codes in decimal. Inside quoted data, `\{…}` preserves original text using the same codes. For example, `\{९८.१११.१२०}` represents `box`. The builder restores these values before assembly.

The `--debug` option keeps the loop visible and includes source locations on `;@ .स्थान` lines. Without it, LLVM may compute the result at compile time.

### Step 2. Run the executable

On Windows, run `.\build\factorial.exe`. On Linux, run `./build/factorial`. The program prints `१२०`.

### Step 3. Disassemble the executable

~~~sh
python -X utf8 hindi.py dis build/factorial.exe build/factorial.recovered.hasm --function bfn0
python -X utf8 hindi.py asm build/factorial.recovered.hasm build/factorial.bin
~~~

On Linux replace `build/factorial.exe` with `build/factorial`. The disassembler reads the executable’s symbols using `llvm-nm`. On Windows it uses the PE unwind range for `bfn0`. On Linux it uses the function size from the ELF symbol table. The disassembler checks each instruction and compares the complete reassembled range against the original before writing the listing.

In the recovered file, `फलन०:` marks the function entry. The disassembler names the loop target `स्थान१४६:` because it starts 146 bytes into the function. The multiply has form `रूप २०७२`. The loop ends with `रूप ७०१ कूदो सापेक्ष -४४ ; स्थान१४६`. The operand means 44 bytes back from the end of the jump. The comment points to the corresponding label.

## Start with an existing executable

You do not need the source language compiler or Bhash to inspect a program. Supply a Windows x86-64 PE32+ executable or Linux x86-64 ELF64 file with a section table.

~~~sh
python -X utf8 hindi.py dis application.exe build/sections
python -X utf8 hindi.py asm build/sections/00-text.hasm build/text.bin
~~~

The output directory gets one listing per executable section, numbered in file order. Names such as `00-text.hasm` depend on the input. For a single code section you can supply a `.hasm` destination directly. For a named function, use `--function` and, on Windows, optionally `--map path/to/file.map`. Use a map from the same build when the PE symbol table is missing. A stripped executable can still be inspected by section.

This is a linear disassembly. Embedded data, padding and jump tables may look like instructions. The tool retains bytes it cannot decode as `बाइट` entries. Each listing reassembles to its code range. Rebuilding an entire executable also requires its headers, data, imports and relocation information. The extracted bytes are for inspection and comparison. The tool never runs an executable supplied to `dis`.

## Other languages

For C, C++ or LLVM IR, use the matching file extension. The commands below use a complete C source file containing a main function.

~~~sh
python -X utf8 hindi.py compile program.c build/program.hasm
python -X utf8 hindi.py build build/program.hasm build/program.exe
python -X utf8 hindi.py dis build/program.exe build/listings
~~~

For a library function, use `build -c build/program.hasm build/program.obj`. Supply further object files or libraries with repeated `--link-input PATH` options. Rust uses `rustc` to emit assembly for a library crate, then `build -c` to make a native object. Link it with the appropriate runtime.

A compiler for another language can provide the same input if it emits **x86-64 Intel assembly in GNU or LLVM syntax**, including `.intel_syntax noprefix`. Run that compiler's assembly-only command, then use the bridge.

~~~sh
python -X utf8 hindi.py compile program.s build/program.hasm
python -X utf8 hindi.py build -c build/program.hasm build/program.o
~~~

Alternatively, use `--compiler PATH` for a frontend that accepts `-S -O0 -masm=intel INPUT -o OUTPUT`. The compiler must target the host ABI. Managed bytecode, WebAssembly and other architectures first need a native x86-64 backend. Some compiler-specific syntax and extensions require adaptation. The bridge reports a source line for an unrecognized mnemonic instead of guessing. Use trusted compiler output, since the build processes native assembler directives and links executable code.

[CLI and handwritten examples](USAGE.md) · [Bhash compiler release](https://github.com/bhashitva/bhash/releases/tag/bhash-0.35.0)
