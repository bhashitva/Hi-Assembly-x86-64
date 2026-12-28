# From a program to Hindi assembly and back

[Overview](../README.md) · [Installation](SETUP.md) · [Handwritten assembly](USAGE.md) · [Instruction reference](REFERENCE.md)

Use **compile** to see the instructions before assembly. Use **build** to turn that listing into a linked program. Use **dis** to inspect code in an executable. A single program may have more than one executable section.

## Run the Bhash showcase

Start with the [Bhash source](../examples/factorial.bhash). Its function `क्रमगुणित` starts with `फल = १`, multiplies by each integer from 2 through the limit and returns the result. The main function supplies 5 and prints 120.

The checked-in [compiler listing](../examples/factorial.hasm) and [recovered listing](../examples/factorial.recovered.hasm) let you follow the example without running any tools. To reproduce it, install the [base tools](SETUP.md), a full JDK 17 or newer and the [Bhash 0.34.0 compiler](https://github.com/bhashitva/bhash/releases/tag/bhash-0.34.0). The bridge calls the compiler's Java APIs directly, so use this version. The build also needs a native C toolchain. On Windows, use an x64 Visual Studio developer shell with LLVM, `lld-link`, the C++ build tools and the Windows SDK. Linux needs the x86-64 C development headers, libraries and linker. XED is optional for this example.

Download the [compiler JAR](https://github.com/bhashitva/bhash/releases/download/bhash-0.34.0/bhash-compiler-0.34.0.jar) and check it against the [published checksum](https://github.com/bhashitva/bhash/releases/download/bhash-0.34.0/bhash-compiler-0.34.0.jar.sha256). Place the JAR in the repository root, or supply its path. The SHA-256 of the JAR used for this showcase was `8f8ac2799220962dd55eabb91758217dbcefbf3777faa687d13be6e53190799b`.

From the repository root, run the following with the Python interpreter from your environment.

~~~sh
python -X utf8 examples/showcase.py --bhash-jar bhash-compiler-0.34.0.jar
~~~

The script builds and runs the included program, checks that it prints `१२०`, extracts `bfn0` from the executable and prints the multiplication instruction from each listing. The Windows example used Bhash 0.34.0, JDK 26, LLVM 23.1.4 and Python 3.11.9. The exact offsets depend on the compiler and linker.

| File in `build/factorial-demo/` | Contents |
| --- | --- |
| `factorial.hasm` | The whole program before assembly, with symbols and linker records |
| `factorial.exe` on Windows or `factorial` on Linux | The linked executable including the Bhash runtime |
| `factorial.map` on Windows | The linker map used to locate the function |
| `factorial.recovered.hasm` | The actual factorial function recovered from the executable |
| `factorial.bin` | The original function bytes reconstructed from the recovered listing |

### Step 1. Stop before machine code

~~~sh
python -X utf8 hindi.py compile examples/factorial.bhash build/factorial.hasm --bhash-jar bhash-compiler-0.34.0.jar
~~~

The [Java bridge](../BhashBridge.java) asks Bhash to parse and type-check the program and emit LLVM IR. Clang uses `-S -masm=intel` to generate x86-64 instructions as text. The bridge translates those instructions to Hindi. At this point the output is a `.hasm` file, and the program has no object file or executable yet.

Look for `bfn0:`, the name Bhash assigned to the first function. In the Windows example, the counter lives at `[आर-एस-पी + १०४]` and the running result at `[आर-एस-पी + ११२]`. The condition, multiply and increment are visible in this excerpt.

~~~asm
.LBB2_1:
रखो आर-ए-एक्स, ६४ [आर-एस-पी + १०४]
तुलना आर-ए-एक्स, ६४ [आर-एस-पी + १२०]
बड़ा-पर-कूदो .LBB2_3
रखो आर-ए-एक्स, ६४ [आर-एस-पी + ११२]
सच्चिह्न-गुणा आर-ए-एक्स, ६४ [आर-एस-पी + १०४]
रखो ६४ [आर-एस-पी + ११२], आर-ए-एक्स
रखो आर-ए-एक्स, ६४ [आर-एस-पी + १०४]
जोड़ो आर-ए-एक्स, १
रखो ६४ [आर-एस-पी + १०४], आर-ए-एक्स
कूदो .LBB2_1
~~~

The compiler listing starts with a target header. Lines beginning with `;@` carry assembler directives, such as the section, unwind records and string data. Preserve these lines and the compiler's label names when editing instructions. Ordinary comments start with `;`. A call such as `बुलाओ bh_trace_enter` refers to the runtime and is resolved later.

The default `-O0` keeps the loop visible. Try `-O1` in a separate output file to see why the listing changes. LLVM can compute the answer at compile time and replace the loop with a constant.

### Step 2. Build the executable from the HASM file

Windows PowerShell

~~~powershell
python -X utf8 hindi.py build build/factorial.hasm build/factorial.exe --bhash-jar bhash-compiler-0.34.0.jar
.\build\factorial.exe
~~~

Linux x86-64

~~~sh
python -X utf8 hindi.py build build/factorial.hasm build/factorial --bhash-jar bhash-compiler-0.34.0.jar
./build/factorial
~~~

The build reads the Hindi file, translates the instructions back to Intel syntax and sends that text to Clang's assembler. It compiles the standalone Bhash C runtime from the JAR and links both objects. You can edit the Hindi file between steps, and the build will use the edit. It never reads the original Bhash source during this step.

Use `build -c` for the program object alone. A separate linker then needs the runtime and any external libraries. The bridge supports ordinary standalone Bhash programs. Features requiring foreign providers, networking, databases, authentication or Python bindings need their own build integration.

### Step 3. Disassemble the executable

~~~sh
python -X utf8 hindi.py dis build/factorial.exe build/factorial.recovered.hasm --function bfn0
python -X utf8 hindi.py asm build/factorial.recovered.hasm build/factorial.bin
~~~

On Linux replace `build/factorial.exe` with `build/factorial`. The disassembler uses the Windows linker map beside the executable and the PE unwind ranges. On Linux it reads the function symbol and size using `llvm-nm`. The disassembler checks each instruction and compares the complete reassembled range against the original before writing the listing.

In the recovered file, the multiply has form `रूप २०७२`. The loop ends with `रूप ७०१ कूदो सापेक्ष -४४`, a jump back 44 bytes measured from the end of the instruction. The disassembler can determine that offset from the bytes alone. It cannot recover the original Bhash variable names, source comments or the compiler's temporary label names.

## Start with an existing executable

You do not need the source language compiler or Bhash to inspect a program. Supply a Windows x86-64 PE32+ executable or Linux x86-64 ELF64 file with a section table.

~~~sh
python -X utf8 hindi.py dis application.exe build/sections
python -X utf8 hindi.py asm build/sections/00-text.hasm build/text.bin
~~~

The output directory gets one listing per executable section, numbered in file order. Names such as `00-text.hasm` depend on the input. For a single code section you can supply a `.hasm` destination directly. For a named function, use `--function` and, on Windows, optionally `--map path/to/file.map`. Use a map from the same build. A stripped executable can still be inspected by section.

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

[CLI and handwritten examples](USAGE.md) · [Bhash compiler release](https://github.com/bhashitva/bhash/releases/tag/bhash-0.34.0)
