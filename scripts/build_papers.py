"""Compile the two IEEEtran conference editions using Tectonic's XeTeX and BibTeX."""
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"

def main():
    compiler = shutil.which("tectonic") or os.environ.get("CODEX_TECTONIC_PATH")
    if not compiler:
        raise SystemExit("Install Tectonic or use XeLaTeX + BibTeX as described in paper/BUILD.md.")
    dest = ROOT / ".cache" / "ieee-build"
    dest.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, SOURCE_DATE_EPOCH=str(int(datetime(2026,12,3,tzinfo=timezone.utc).timestamp())))
    for lang in ("en","zh"):
        log = dest / (lang + "-build.txt")
        with log.open("wb") as f:
            proc = subprocess.run([compiler,"--keep-logs","--keep-intermediates","--outdir",str(dest),lang+".tex"],
                                  cwd=PAPER, env=env, stdout=f, stderr=subprocess.STDOUT)
        if proc.returncode:
            print(log.read_text(encoding="utf8",errors="replace")[-2400:])
            raise SystemExit(proc.returncode)
        text = (dest / (lang+".log")).read_text(encoding="utf8",errors="replace")
        if "There were undefined references" in text or "There were undefined citations" in text or "Missing character:" in text:
            raise RuntimeError(f"unresolved references or missing glyph in {lang}.log")
        shutil.copyfile(dest/(lang+".pdf"),PAPER/(lang+".pdf"))
        print(f"Built paper/{lang}.pdf",flush=True)

if __name__=="__main__":
    main()
