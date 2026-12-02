"""Fetch pinned public inputs. Large binaries stay in the ignored project cache."""
import argparse
import hashlib
import json
import shutil
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
GSM = "3101c7d5072418e28b9008a6636bde82a006892c"
QWEN = "9217f5db79a29953eb74d5343926648285ec7e67"
MODEL = "qwen2.5-0.5b-instruct-q4_k_m.gguf"
MODELSHA = "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
RUNTIME = "llama-b6421-bin-win-vulkan-x64.zip"
RUNTIMESHA = "87f7f01c40502cce591a878cd62477f89d22628900ef35d98836dcfd008d1903"

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def fetch(url, path, digest=None):
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists() and (not digest or sha(path) == digest):
        return
    tmp = path.with_suffix(path.suffix + ".tmp")
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "certified-vote-batching/1"})
            with urllib.request.urlopen(req, timeout=60) as src, tmp.open("wb") as dest:
                shutil.copyfileobj(src, dest, 1 << 20)
            if digest and sha(tmp) != digest:
                raise ValueError(f"SHA256 mismatch for {path.name} ({tmp.stat().st_size} bytes)")
            tmp.replace(path)
            return
        except (OSError, ValueError) as exc:
            if attempt == 2:
                raise
            print(f"retry {path.name}: {exc}", flush=True)
            time.sleep(attempt + 1)

def run(what):
    if what == "model":
        fetch(f"https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/{QWEN}/{MODEL}?download=true", CACHE / MODEL, MODELSHA)
    elif what == "runtime":
        dest = CACHE / RUNTIME
        fetch(f"https://github.com/ggml-org/llama.cpp/releases/download/b6421/{RUNTIME}?download=1", dest, RUNTIMESHA)
        with zipfile.ZipFile(dest) as archive:
            archive.extractall(CACHE / "llama")
    elif what == "gsm":
        base = f"https://raw.githubusercontent.com/openai/grade-school-math/{GSM}"
        lockfile = ROOT / "data" / "upstream.json"
        hashes = json.loads(lockfile.read_text()) if lockfile.exists() else {}
        for split in ("train", "test"):
            name = f"{split}.jsonl"
            fetch(f"{base}/grade_school_math/data/{name}", CACHE / "gsm" / name, hashes.get(name))
        fetch(f"{base}/LICENSE", ROOT / "licenses" / "GSM8K.txt")
    print(f"ready {what}", flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("assets", nargs="+", choices=["gsm", "model", "runtime"])
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(run, parser.parse_args().assets))
