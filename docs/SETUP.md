# Installation and verification

[Overview](../README.md) · [Usage](USAGE.md) · [Instruction reference](REFERENCE.md)

For compiling high-level programs, see the [program guide](PROGRAMS.md). The Bhash showcase additionally needs a full JDK 17 or newer, the Bhash 0.36.0 compiler JAR and the Bhash LLVM 18 native toolchain.

## Prerequisites

| Component | Purpose |
| --- | --- |
| Git | Clone the source and optionally fetch the pinned XED build |
| 64-bit Python 3.11 with pip and venv | Run the CLI and install the Python dependency |
| LLVM with clang, llvm-objcopy and llvm-objdump | Assemble x86-64 text and inspect raw code |
| iced-x86 1.21.0 | Select operand forms and preserve encoding choices |
| Intel XED with Python exports | Optional support for newer instructions and APX encodings |
| C compiler and linker | Optional native batch libraries and the C example |

The CLI uses Clang's integrated assembler with an x86-64 Linux ELF target even on Windows. It extracts the temporary object's code section. A system linker is only needed for a linked example. The documented Windows checks used Python 3.11.9, LLVM 23.1.4 and the pinned Python wheel. Linux commands assume an x86-64 Linux host with the development tools and a matching Python installation.

## Windows PowerShell

Install [Python](https://www.python.org/downloads/), [Git](https://git-scm.com/downloads) and [LLVM](https://github.com/llvm/llvm-project/releases). Choose a 64-bit LLVM distribution containing all three executables. If LLVM is installed at its default location, the CLI can find it there. For the shell examples, add that directory to the current session if necessary.

~~~powershell
$env:Path = "C:\Program Files\LLVM\bin;$env:Path"
python --version
clang --version
llvm-objcopy --version
llvm-objdump --version
git clone https://github.com/bhashitva/Hi-Assembly-x86-64.git
Set-Location Hi-Assembly-x86-64
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py -X utf8 hindi.py asm sum.hasm sum.bin
& $py -X utf8 hindi.py dis sum.bin decoded.hasm
& $py -X utf8 hindi.py asm decoded.hasm rebuilt.bin
& $py -c "from pathlib import Path; assert Path('sum.bin').read_bytes() == Path('rebuilt.bin').read_bytes()"
& $py -X utf8 -m unittest -v test_forms test_program
~~~

If a different Python version is first on PATH, use `py -3.11 -m venv .venv` for the environment creation step. The remaining commands use the environment's interpreter directly.

## Linux

Install Git, Python 3.11 with venv and pip, and a recent LLVM toolchain. On Debian or Ubuntu, the distribution packages for LLVM and Clang are available through the package manager. Check their versions and the available Python version before proceeding. If the distribution adds version suffixes to the tools, put the matching LLVM bin directory on PATH.

~~~sh
command -v clang llvm-objcopy llvm-objdump
python3.11 --version
git clone https://github.com/bhashitva/Hi-Assembly-x86-64.git
cd Hi-Assembly-x86-64
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -X utf8 hindi.py asm sum.hasm sum.bin
python -X utf8 hindi.py dis sum.bin decoded.hasm
python -X utf8 hindi.py asm decoded.hasm rebuilt.bin
cmp sum.bin rebuilt.bin
python -X utf8 -m unittest -v test_forms test_program
~~~

A successful byte comparison is silent. The basic installation skips XED-specific tests. The example program produces 23 instruction bytes.

## Offline installation

On a connected machine with the same Python version, architecture and operating system, download the pinned wheel. Transfer the wheel directory and repository to the target machine.

~~~sh
python -m pip download --only-binary=:all: -r requirements.txt -d wheelhouse
python -m pip install --no-index --find-links wheelhouse -r requirements.txt
~~~

The second command runs inside the target virtual environment. A local installation in the repository also works with `python -m pip install --target .deps -r requirements.txt`. The project checks that directory before importing iced-x86.

## Optional Intel XED support

Use the pinned [XED source](https://github.com/intelxed/xed/tree/65b44abb914477fa25fbe78f0dcc6abd4d6586f1) and [mbuild source](https://github.com/intelxed/mbuild/tree/1b437e409221a2b5703b4d8896baa20d43e4ba1a). The adapter expects XED v2026.11.29 and the exported Python entry points. Keep these two checkouts side by side under the ignored build directory. On Windows, use an x64 Visual Studio developer shell with the C++ build tools and Windows SDK installed.

Run these commands from the project root. Use the environment's Python executable, or substitute `& $py` in PowerShell.

~~~sh
git clone https://github.com/intelxed/mbuild.git build/mbuild
git -C build/mbuild checkout --detach 1b437e409221a2b5703b4d8896baa20d43e4ba1a
git clone https://github.com/intelxed/xed.git build/xed
git -C build/xed checkout --detach 65b44abb914477fa25fbe78f0dcc6abd4d6586f1
~~~

**Windows**

~~~powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
Push-Location build\xed
& $py mfile.py --shared --py-export
Pop-Location
New-Item -ItemType Directory -Force .deps
Copy-Item build\xed\obj\xed.dll .deps\xed.dll
& $py -c "import xed_codec as x; print(x.library().xed_get_version())"
~~~

**Linux**

~~~sh
cd build/xed
python mfile.py --shared --py-export
cd ../..
export HINDI_XED_LIBRARY="$PWD/build/xed/obj/libxed.so"
python -c "import xed_codec as x; print(x.library().xed_get_version())"
~~~

For a custom build directory, set `HINDI_XED_LIBRARY` to the absolute path of the shared library. The Windows default is `.deps/xed.dll`. The Linux setting lasts for the current shell. Use the base CLI without XED for the introductory examples.

### Optional native acceleration on Windows

These two DLLs speed up large listings with repeated register, address or immediate forms. Build them from the project root in an x64 Visual Studio developer shell with the headers and import library from the same XED build. Put both DLLs beside the XED library. The regular adapter handles individual instructions and mixed listings.

~~~powershell
cl /nologo /utf-8 /O2 /LD /DXED_DLL /I build\xed\include\public\xed /I build\xed\obj xed_batch.c build\xed\obj\xed.lib /link /OUT:.deps\xed_batch.dll
cl /nologo /utf-8 /O2 /LD /DXED_DLL /I build\xed\include\public\xed /I build\xed\obj xed_address.c build\xed\obj\xed.lib /link /OUT:.deps\xed_address.dll
& $py -X utf8 -m unittest -v test_forms test_program
~~~

The full Windows configuration runs 23 tests. The base installation runs 10 and skips 13. The native library loaders look for DLLs, so the Linux setup uses the scalar XED adapter.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Missing clang or LLVM tools | Verify all three commands in the same shell that launches Python. On Windows check the default LLVM bin directory. |
| Missing iced-x86 | Run the dependency installation with the same interpreter as the CLI. Check `python -m pip show iced-x86`. |
| Missing TSV file | Keep the four tables beside `hindi.py`. |
| XED tests skipped | Check the shared library path, version and Python exports. The batch tests also require the two optional DLLs. |
| Hindi characters display incorrectly | Save the source as UTF-8, use `python -X utf8` and choose a font with Devanagari support. |
| Output path error | Create the parent directory first. The CLI creates temporary files under the output directory. |

[LLVM objcopy](https://llvm.org/docs/CommandGuide/llvm-objcopy.html) · [LLVM objdump](https://llvm.org/docs/CommandGuide/llvm-objdump.html) · [Python virtual environments](https://docs.python.org/3.11/library/venv.html)
