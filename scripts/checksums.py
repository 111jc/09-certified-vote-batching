"""Create a release manifest from staged paths, or verify it without Git."""
import argparse
import hashlib
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"SHA256SUMS"

def digest_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def write_manifest():
    output=subprocess.check_output(["git","ls-files","-z","--cached"],cwd=ROOT)
    names=sorted(p.decode("utf8") for p in output.split(b"\0") if p and p!=b"SHA256SUMS")
    if not names:raise ValueError("stage release files before building the manifest")
    MANIFEST.write_text("".join(f"{digest_file(ROOT/n)}  {n}\n" for n in names),encoding="utf8",newline="\n")
    return len(names)

def verify_manifest():
    seen=set()
    for line in MANIFEST.read_text(encoding="utf8").splitlines():
        expected,name=line.split("  ",1)
        path=(ROOT/name).resolve()
        if name in seen or not path.is_relative_to(ROOT) or not path.is_file():
            raise ValueError(f"invalid manifest path: {name}")
        if digest_file(path)!=expected:
            raise ValueError(f"SHA256 mismatch: {name}")
        seen.add(name)
    if not seen:raise ValueError("empty manifest")
    return len(seen)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--write",action="store_true")
    print("files:",write_manifest() if parser.parse_args().write else verify_manifest())
