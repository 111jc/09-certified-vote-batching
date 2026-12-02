"""Build the pinned Lake project and record fresh axiom output."""
import argparse
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", type=Path, default=ROOT / "logs" / "lean-build.txt")
    args = parser.parse_args()
    lake = shutil.which("lake")
    if not lake:
        alt = Path(os.environ.get("LOCALAPPDATA", ".")) / "codex-math-tools/lean-4.19.0-windows/bin/lake.exe"
        if not alt.is_file(): raise SystemExit("Install the pinned toolchain using elan and place lake on PATH.")
        lake = str(alt)
    env = dict(os.environ)
    env["PATH"] = str(Path(lake).parent) + os.pathsep + env["PATH"]
    source = (ROOT / "VoteBatch.lean").read_text(encoding="utf8")
    if re.search(r"\b(sorry|admit|axiom|unsafe|native_decide|implemented_by)\b", source):
        raise SystemExit("unexpected proof escape or declaration in VoteBatch.lean")
    logs = []
    for cmd in ([lake, "--version"], [lake, "build"], [lake, "env", "lean", "VoteBatch.lean"]):
        result = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True)
        message = (result.stdout + result.stderr).decode("utf8", errors="replace").replace("\r\n","\n")
        logs.append("$ lake " + " ".join(cmd[1:]) + "\n" + message)
        args.log.parent.mkdir(exist_ok=True, parents=True)
        args.log.write_text("\n".join(logs), encoding="utf8", newline="\n")
        if result.returncode:
            sys.stdout.buffer.write(message.encode("utf8"))
            raise SystemExit(result.returncode)
        if cmd[-1]=="--version" and "Lean version 4.19.0" not in message:
            raise SystemExit("wrong Lean toolchain")
    for name in re.findall(r"^#print axioms (\w+)$", source, re.M):
        match = re.search(r"'VoteBatch\." + name + r"' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])", message)
        if not match or (match[1] and set(match[1].split(", ")) - {"propext","Classical.choice","Quot.sound"}):
            raise SystemExit(f"unexpected axiom report for {name}")
    print(f"Kernel build and axiom report saved to {args.log.name}")

if __name__ == "__main__": main()
