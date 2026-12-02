"""Each local Vulkan worker has one context and one HTTP slot, on the same GPU."""
import json
import os
import socket
import subprocess
import time
import urllib.request
from pathlib import Path
from .dataset import prompt
from .io_utils import ROOT
from .votes import normalize

MODEL = "qwen2.5-0.5b-instruct-q4_k_m.gguf"

def post(port, payload):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/completion", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as response:
        return json.load(response)

class Service:
    def __init__(self, cfg, logdir):
        self.cfg, self.logdir = cfg, Path(logdir)
        self.workers, self.ports, self.logs = [], [], []

    def __enter__(self):
        try:
            self.start()
        except BaseException:
            self.close()
            raise
        return self

    def start(self):
        self.logdir.mkdir(exist_ok=True, parents=True)
        binary = next((ROOT / ".cache/llama").rglob("llama-server.exe"))
        for i in range(self.cfg["slots"]):
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            log = (self.logdir / f"worker-{i}.log").open("wb")
            self.logs.append(log)
            args = [str(binary), "-m", MODEL, "--host", "127.0.0.1",
                    "--port", str(port), "-np", "1", "-t", "1", "-tb", "1", "-c", "512",
                    "-b", "256", "-ub", "256", "-ngl", "99", "-dev", "Vulkan0", "-fa", "off",
                    "--no-context-shift", "--threads-http", "2"]
            env = dict(os.environ)
            profile = self.cfg.get("engine_profile", "vulkan")
            if profile == "vulkan-f32":
                env.update(GGML_VK_DISABLE_COOPMAT="1", GGML_VK_DISABLE_F16="1")
                args.extend(["-ctk", "f32", "-ctv", "f32"])
            elif profile == "cpu":
                args[args.index("-ngl") + 1] = "0"
                args[args.index("-dev") + 1] = "none"
                args.append("--no-op-offload")
            elif profile != "vulkan":
                raise ValueError(profile)
            proc = subprocess.Popen(args, stdout=log, stderr=log, cwd=ROOT / ".cache", env=env,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.workers.append(proc)
            self.ports.append(port)
            limit = time.monotonic() + 120
            while time.monotonic() < limit:
                if proc.poll() is not None:
                    raise RuntimeError(f"worker {i} exited with {proc.returncode}; see {log.name}")
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as resp:
                        if json.load(resp)["status"] == "ok": break
                except OSError:
                    time.sleep(0.15)
            else:
                raise TimeoutError(f"worker {i} failed to warm up")

    def generate(self, slot, q, i):
        cfg = self.cfg
        payload = {key: cfg[key] for key in ("temperature", "top_p", "top_k", "n_predict")}
        payload.update(prompt=prompt(q["question"]), seed=q["seeds"][i], cache_prompt=False,
                       samplers=["top_k", "top_p", "temperature"], return_tokens=True,
                       repeat_penalty=1.0, stream=False)
        start = time.perf_counter()
        reply = post(self.ports[slot], payload)
        elapsed = time.perf_counter() - start
        if reply.get("truncated") or not reply.get("stop", True):
            raise RuntimeError("input truncation or incomplete HTTP response")
        ids = reply.get("tokens", [])
        return dict(qid=q["qid"], index=i, seed=q["seeds"][i], raw=reply["content"], answer=normalize(reply["content"]),
                    token_ids=ids, tokens=reply["tokens_predicted"], latency_s=elapsed, slot=slot,
                    stop_type=reply.get("stop_type"), prompt_tokens=reply["tokens_evaluated"], engine_ms=reply["timings"])

    def close(self):
        for proc in self.workers:
            if proc.poll() is None:
                proc.terminate()
        for proc in self.workers:
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        for log in self.logs: log.close()

    def __exit__(self, *_):
        self.close()
