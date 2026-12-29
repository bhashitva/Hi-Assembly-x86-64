"""Compile factorial, rebuild its executable from HASM and recover the native function."""
import argparse
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def verify(executable):
    result = subprocess.run([executable], check=True, stdout=subprocess.PIPE, encoding="utf-8")
    answer = result.stdout.rstrip("\r\n")
    if answer != "१२०":
        raise SystemExit(f"{executable.name} expected १२०, got {answer!r}")
    print(f"{executable.name}  5! = {answer}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bhash-jar", default=os.environ.get("BHASH_JAR"),
                        help="path to bhash-compiler-0.36.0.jar or a compatible newer compiler")
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "factorial-demo")
    args = parser.parse_args()
    if not args.bhash_jar:
        parser.error("Pass --bhash-jar or set BHASH_JAR")
    folder = args.output.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    source = ROOT / "examples" / "factorial.bhash"
    before = folder / "factorial.hasm"
    suffix = ".exe" if sys.platform == "win32" else ""
    exe = folder / ("factorial" + suffix)
    rebuilt = folder / ("factorial-rebuilt" + suffix)
    after = folder / "factorial.recovered.hasm"
    raw = folder / "factorial.bin"
    compiler = Path(args.bhash_jar).resolve()

    def cli(*command):
        subprocess.run([sys.executable, "-X", "utf8", ROOT / "hindi.py", *command], check=True)

    print("1. Bhash source -> Hindi assembly -> executable", flush=True)
    subprocess.run(["java", "-jar", compiler, "compile", source, "--target", "native",
                    "--source-root", ROOT, "--debug", "--emit-hasm", "-o", exe], check=True)
    if not before.is_file():
        raise SystemExit("The compiler did not write factorial.hasm")
    with before.open(encoding="utf-8-sig") as listing:
        if not listing.readline().startswith("; हिंदी-असेंबली "):
            raise SystemExit("Use Bhash 0.36.0 or newer for Devanagari --emit-hasm output. "
                             "See docs/PROGRAMS.md for download instructions.")
    print("2. Verify the compiler's executable", flush=True)
    verify(exe)
    print("3. Assemble factorial.hasm and link the Bhash runtime", flush=True)
    cli("build", before, rebuilt, "--bhash-jar", compiler)
    verify(rebuilt)
    print("4. Recover Hindi assembly for bfn0 from the compiler's executable", flush=True)
    cli("dis", exe, after, "--function", "bfn0")
    cli("asm", after, raw)
    print(f"5. Reassembled the function in {raw.stat().st_size} bytes", flush=True)
    print("Multiplication before and after linking", flush=True)
    for path in (before, after):
        for line in path.read_text(encoding="utf-8").splitlines():
            if "सच्चिह्न-गुणा " in line:
                print(f"{path.name}  {line}")


if __name__ == "__main__":
    main()
