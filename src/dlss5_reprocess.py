#!/usr/bin/env python3
"""
dlss5_reprocess.py - batch-reprocess recorded videos with DLSS 5 Neural Rendering.

It drives a local ComfyUI that has the ComfyUI-DLSS5-Enhancer node pack
(https://github.com/Blueforcer/ComfyUI-DLSS5-Enhancer) installed, so the real
NVIDIA DLSS 5 neural renderer (NGX feature 18) runs over each video file, with
motion vectors estimated from the footage by optical flow.

What this tool adds on top of the node pack:
  * drag-and-drop / command-line batch processing of files and folders
  * no ComfyUI UI needed - it can start ComfyUI headless and stop it again
  * look presets (natural, subtle, cinematic, max) plus every raw control
  * quick test-clip mode (first N frames) before committing to a long render
  * resume: files that already have an output are skipped
  * before/after comparison videos (split-screen wipe or side-by-side)
  * live frame progress / fps / ETA when ComfyUI reports it

Only the Python standard library is used, so it runs with ComfyUI's own
python_embeded interpreter. Windows + NVIDIA RTX 30/40/50 required by the
DLSS 5 runtime itself.
"""

from __future__ import annotations

import argparse
import base64
import glob
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

__version__ = "1.1.0"

# Project layout: <root>/src/*.py, user data (settings, logs) in <root>/data
SRC_DIR = Path(__file__).resolve().parent
ROOT_DIR = SRC_DIR.parent if SRC_DIR.name == "src" else SRC_DIR
DATA_DIR = ROOT_DIR / "data"

SETTINGS_CLASS = "DLSS5Settings"
VIDEO_CLASS = "DLSS5EnhanceVideoFile"
SETTINGS_TYPE = "DLSS5_SETTINGS"
VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".ts", ".m2ts",
              ".m4v", ".wmv", ".mpg", ".mpeg"}

# Presets only touch the DLSS5 Settings node. Anything set explicitly on the
# command line wins over the preset. "balanced" = the node pack's own defaults.
PRESETS: dict[str, dict[str, object]] = {
    "balanced": {},
    "natural": {"nr_style": "Natural", "nr_intensity": 0.85,
                "local_tone_strength": 1.0, "local_structure_strength": 1.2},
    "subtle": {"nr_style": "Natural", "nr_intensity": 0.5,
               "local_tone_strength": 0.8, "local_structure_strength": 1.0,
               "skin_structure_strength": 1.0},
    "cinematic": {"nr_style": "Cinematic", "nr_intensity": 1.0,
                  "local_tone_strength": 1.2, "local_structure_strength": 1.5},
    "max": {"nr_intensity": 1.0, "local_tone_strength": 1.5,
            "local_structure_strength": 2.0, "skin_structure_strength": 2.0,
            "automatic_mask": "on"},
}


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #

class ToolError(Exception):
    pass


def log(msg: str = "") -> None:
    print(msg, flush=True)


def warn(msg: str) -> None:
    print(f"  ! {msg}", flush=True)


def fmt_time(seconds: float) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def status_line(text: str) -> None:
    width = shutil.get_terminal_size((100, 20)).columns - 1
    sys.stdout.write("\r" + text[:width].ljust(width))
    sys.stdout.flush()


# --------------------------------------------------------------------------- #
# ComfyUI HTTP client
# --------------------------------------------------------------------------- #

class Comfy:
    def __init__(self, base_url: str):
        self.base = base_url.rstrip("/")
        parsed = urllib.parse.urlparse(self.base)
        self.scheme = parsed.scheme or "http"
        self.host = parsed.hostname or "127.0.0.1"
        self.port = parsed.port or (443 if self.scheme == "https" else 80)
        self.client_id = uuid.uuid4().hex

    def _req(self, method: str, path: str, data=None, timeout: float = 30):
        body = None
        headers = {}
        if data is not None:
            body = json.dumps(data).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=body,
                                     headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
        if not raw:
            return None
        try:
            return json.loads(raw)
        except ValueError:
            return raw.decode("utf-8", "replace")

    def get(self, path: str, timeout: float = 30):
        return self._req("GET", path, timeout=timeout)

    def post(self, path: str, data, timeout: float = 30):
        return self._req("POST", path, data, timeout=timeout)

    def is_up(self) -> bool:
        try:
            self.get("/system_stats", timeout=3)
            return True
        except Exception:
            return False

    def object_info(self, cls: str) -> dict | None:
        info = self.get("/object_info/" + urllib.parse.quote(cls))
        if isinstance(info, dict):
            return info.get(cls)
        return None

    def queue(self, workflow: dict) -> str:
        try:
            res = self.post("/prompt", {"prompt": workflow,
                                        "client_id": self.client_id})
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")
            raise ToolError("ComfyUI rejected the job:\n" +
                            describe_prompt_error(detail)) from None
        if not isinstance(res, dict) or "prompt_id" not in res:
            raise ToolError(f"Unexpected reply from ComfyUI: {res!r}")
        if res.get("node_errors"):
            raise ToolError("ComfyUI reported node errors:\n" +
                            json.dumps(res["node_errors"], indent=2))
        return res["prompt_id"]

    def history(self, prompt_id: str) -> dict | None:
        h = self.get("/history/" + prompt_id)
        if isinstance(h, dict) and prompt_id in h:
            return h[prompt_id]
        return None

    def cancel(self, prompt_id: str | None) -> None:
        for path, data in (("/interrupt", {}),
                           ("/queue", {"delete": [prompt_id]} if prompt_id else None)):
            if data is None:
                continue
            try:
                self.post(path, data, timeout=5)
            except Exception:
                pass


def describe_prompt_error(detail: str) -> str:
    try:
        d = json.loads(detail)
    except ValueError:
        return detail
    lines = []
    err = d.get("error")
    if isinstance(err, dict):
        lines.append(f"  {err.get('message', '')} {err.get('details', '')}".rstrip())
    for node_id, ne in (d.get("node_errors") or {}).items():
        cls = ne.get("class_type", "?")
        for e in ne.get("errors", []):
            lines.append(f"  node {node_id} ({cls}): {e.get('message')} - {e.get('details')}")
    return "\n".join(lines) or detail


# --------------------------------------------------------------------------- #
# Minimal websocket reader for live progress (best effort, stdlib only)
# --------------------------------------------------------------------------- #

class ProgressListener(threading.Thread):
    """Listens on ComfyUI's /ws for progress messages. Silently gives up on
    any problem - completion is always detected through /history polling."""

    def __init__(self, comfy: Comfy):
        super().__init__(daemon=True)
        self.comfy = comfy
        self.stop_flag = threading.Event()
        self.lock = threading.Lock()
        self.progress: dict[str, tuple[int, int, float]] = {}  # pid -> (value, max, t)
        self.connected = False

    def get(self, prompt_id: str):
        with self.lock:
            return self.progress.get(prompt_id)

    def run(self) -> None:
        if self.comfy.scheme != "http":
            return
        try:
            self._loop()
        except Exception:
            pass
        finally:
            self.connected = False

    def _recv_exact(self, sock: socket.socket, buf: bytearray, n: int) -> bytes:
        while len(buf) < n:
            if self.stop_flag.is_set():
                raise EOFError
            try:
                chunk = sock.recv(65536)
            except socket.timeout:
                continue
            if not chunk:
                raise EOFError
            buf.extend(chunk)
        out = bytes(buf[:n])
        del buf[:n]
        return out

    def _loop(self) -> None:
        sock = socket.create_connection((self.comfy.host, self.comfy.port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET /ws?clientId={self.comfy.client_id} HTTP/1.1\r\n"
               f"Host: {self.comfy.host}:{self.comfy.port}\r\n"
               "Upgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        sock.sendall(req.encode())
        buf = bytearray()
        while b"\r\n\r\n" not in buf:
            chunk = sock.recv(4096)
            if not chunk:
                return
            buf.extend(chunk)
        head, _, rest = bytes(buf).partition(b"\r\n\r\n")
        if b" 101" not in head.split(b"\r\n", 1)[0]:
            return
        buf = bytearray(rest)
        sock.settimeout(1.0)
        self.connected = True
        message = bytearray()
        msg_opcode = None
        while not self.stop_flag.is_set():
            b1, b2 = self._recv_exact(sock, buf, 2)
            fin, opcode = b1 & 0x80, b1 & 0x0F
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._recv_exact(sock, buf, 2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._recv_exact(sock, buf, 8))[0]
            mask = self._recv_exact(sock, buf, 4) if b2 & 0x80 else None
            payload = self._recv_exact(sock, buf, length)
            if mask:
                payload = bytes(c ^ mask[i % 4] for i, c in enumerate(payload))
            if opcode == 0x8:          # close
                return
            if opcode == 0x9:          # ping -> pong (client frames must be masked)
                m = os.urandom(4)
                masked = bytes(c ^ m[i % 4] for i, c in enumerate(payload[:125]))
                sock.sendall(bytes([0x8A, 0x80 | len(masked)]) + m + masked)
                continue
            if opcode in (0x1, 0x2):
                msg_opcode, message = opcode, bytearray(payload)
            elif opcode == 0x0:
                message.extend(payload)
            else:
                continue
            if fin and msg_opcode == 0x1:
                self._on_message(bytes(message))
                message = bytearray()

    def _on_message(self, raw: bytes) -> None:
        try:
            msg = json.loads(raw)
        except ValueError:
            return
        data = msg.get("data") or {}
        pid = data.get("prompt_id")
        if msg.get("type") == "progress" and pid:
            try:
                v, m = int(data.get("value", 0)), int(data.get("max", 0))
            except (TypeError, ValueError):
                return
            with self.lock:
                self.progress[pid] = (v, m, time.time())


# --------------------------------------------------------------------------- #
# Node schema handling (read from /object_info so we adapt to the installed
# version of the node pack instead of hard-coding option strings)
# --------------------------------------------------------------------------- #

def parse_spec(spec) -> tuple[str, list | None, dict]:
    if not isinstance(spec, (list, tuple)) or not spec:
        return "UNKNOWN", None, {}
    t = spec[0]
    opts = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
    if isinstance(t, (list, tuple)):
        return "COMBO", list(t), opts
    if t == "COMBO":
        return "COMBO", list(opts.get("options", [])), opts
    return str(t), None, opts


def all_inputs(schema: dict) -> dict:
    inp = schema.get("input", {}) or {}
    merged = {}
    merged.update(inp.get("optional", {}) or {})
    merged.update(inp.get("required", {}) or {})
    return merged


def default_for(spec):
    kind, options, opts = parse_spec(spec)
    if "default" in opts:
        return opts["default"]
    if kind == "COMBO":
        return options[0] if options else ""
    return {"INT": 0, "FLOAT": 0.0, "BOOLEAN": False, "STRING": ""}.get(kind)


def match_option(value: str, options: list, name: str):
    v = str(value).strip().lower()
    labels = [(o, str(o).lower()) for o in options]
    for o, low in labels:
        if low == v:
            return o
    for test in (lambda low: low.startswith(v), lambda low: v in low):
        hits = [o for o, low in labels if test(low)]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            raise ToolError(f"'{value}' is ambiguous for {name}; choose one of: "
                            + ", ".join(map(str, hits)))
    raise ToolError(f"'{value}' is not a valid {name}; choose one of: "
                    + ", ".join(map(str, options)))


def coerce(name: str, value, spec):
    kind, options, opts = parse_spec(spec)
    if kind == "COMBO":
        return match_option(value, options, name)
    if kind == "BOOLEAN":
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ("1", "true", "on", "yes", "y")
    if kind in ("INT", "FLOAT"):
        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ToolError(f"{name} needs a number, got '{value}'") from None
        lo, hi = opts.get("min"), opts.get("max")
        if lo is not None and num < lo:
            warn(f"{name}={num} is below the minimum {lo}; using {lo}")
            num = lo
        if hi is not None and num > hi:
            warn(f"{name}={num} is above the maximum {hi}; using {hi}")
            num = hi
        return int(num) if kind == "INT" else float(num)
    return value if kind != "STRING" else str(value)


def build_inputs(schema: dict, overrides: dict, links: dict, node_label: str) -> dict:
    specs = all_inputs(schema)
    required = (schema.get("input", {}) or {}).get("required", {}) or {}
    inputs: dict = {}
    for name, spec in required.items():
        if name in links:
            continue
        d = default_for(spec)
        if d is not None:
            inputs[name] = d
    for name, val in overrides.items():
        if val is None:
            continue
        if name not in specs:
            warn(f"the installed {node_label} node has no input '{name}' - ignored")
            continue
        inputs[name] = coerce(name, val, specs[name])
    inputs.update(links)
    return inputs


def find_link_input(schema: dict, type_name: str) -> str | None:
    for name, spec in all_inputs(schema).items():
        if parse_spec(spec)[0] == type_name:
            return name
    return None


def parse_kv(items: list[str] | None) -> dict:
    out = {}
    for item in items or []:
        if "=" not in item:
            raise ToolError(f"--set/--video-set expects name=value, got '{item}'")
        k, v = item.split("=", 1)
        out[k.strip()] = v.strip()
    return out


# --------------------------------------------------------------------------- #
# Launching ComfyUI headless
# --------------------------------------------------------------------------- #

def read_config() -> dict:
    """<root>/config.txt: simple KEY=VALUE lines, '#' for comments."""
    cfg = {}
    try:
        for line in (ROOT_DIR / "config.txt").read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                cfg[k.strip().upper()] = v.strip().strip('"')
    except OSError:
        pass
    return cfg


def auto_comfy_dir() -> str | None:
    """Find ComfyUI the same way scripts/env.bat does:
    DLSS5_COMFY_DIR env var -> config.txt COMFY_DIR -> <root>/ComfyUI_windows_portable
    -> C:/ComfyUI_windows_portable."""
    candidates = [os.environ.get("DLSS5_COMFY_DIR"), read_config().get("COMFY_DIR"),
                  str(ROOT_DIR / "ComfyUI_windows_portable"), r"C:\ComfyUI_windows_portable"]
    for c in candidates:
        if c and ((Path(c) / "ComfyUI" / "main.py").exists() or (Path(c) / "main.py").exists()):
            return c
    return None


def resolve_comfy(comfy_dir: str | None):
    """Return (python_exe, main_py, comfy_root) for a ComfyUI install."""
    if not comfy_dir:
        return None, None, None
    d = Path(comfy_dir).expanduser().resolve()
    exe = "python.exe" if os.name == "nt" else "python"
    if (d / "ComfyUI" / "main.py").exists():          # portable root
        root = d / "ComfyUI"
    elif (d / "main.py").exists():                     # the ComfyUI folder itself
        root = d
    else:
        raise ToolError(f"No ComfyUI found in {d} (looked for main.py and ComfyUI\\main.py)")
    candidates = [root.parent / "python_embeded" / exe,
                  root / "venv" / "Scripts" / exe, root / ".venv" / "Scripts" / exe,
                  root / "venv" / "bin" / "python", root / ".venv" / "bin" / "python"]
    py = next((c for c in candidates if c.exists()), Path(sys.executable))
    return py, root / "main.py", root


class ComfyProcess:
    def __init__(self):
        self.proc: subprocess.Popen | None = None
        self.log_path: Path | None = None

    def start(self, comfy: Comfy, py: Path, main_py: Path, timeout: float) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.log_path = DATA_DIR / "comfyui.log"
        cmd = [str(py)]
        if "python_embeded" in str(py):
            cmd.append("-s")
        cmd += [str(main_py), "--listen", comfy.host, "--port", str(comfy.port),
                "--disable-auto-launch"]
        log(f"Starting ComfyUI in the background (log: data\\{self.log_path.name}) ...")
        logf = open(self.log_path, "w", encoding="utf-8", errors="replace")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = subprocess.Popen(cmd, cwd=str(main_py.parent), stdout=logf,
                                     stderr=subprocess.STDOUT, creationflags=flags)
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.proc.poll() is not None:
                raise ToolError("ComfyUI exited during startup. Last log lines:\n"
                                + self.tail())
            if comfy.is_up():
                log(f"ComfyUI is up ({fmt_time(time.time() - t0)}).")
                return
            time.sleep(1.5)
        raise ToolError(f"ComfyUI did not come up within {int(timeout)} s. Log tail:\n"
                        + self.tail())

    def tail(self, n: int = 25) -> str:
        try:
            lines = self.log_path.read_text(encoding="utf-8", errors="replace").splitlines()
            return "\n".join("    " + l for l in lines[-n:])
        except Exception:
            return "    (no log)"

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            log("Stopping ComfyUI ...")
            self.proc.terminate()
            try:
                self.proc.wait(15)
            except subprocess.TimeoutExpired:
                self.proc.kill()


# --------------------------------------------------------------------------- #
# ffmpeg (comparison videos)
# --------------------------------------------------------------------------- #

def find_ffmpeg(explicit: str | None, comfy_root: Path | None) -> tuple[str | None, str | None]:
    exe = ".exe" if os.name == "nt" else ""
    ffmpeg = None
    if explicit:
        p = Path(explicit)
        ffmpeg = str(p / f"ffmpeg{exe}") if p.is_dir() else str(p)
    if not ffmpeg:
        ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg and comfy_root:
        search_dirs = [Path(p) for p in glob.glob(str(comfy_root / "custom_nodes" / "*DLSS5*"))]
        for pack in list(search_dirs):
            cfg = pack / "config.json"
            if cfg.exists():
                try:
                    for v in json.loads(cfg.read_text(encoding="utf-8")).values():
                        if isinstance(v, str) and Path(v).is_dir():
                            search_dirs.append(Path(v))
                except Exception:
                    pass
        for d in search_dirs:
            hits = glob.glob(str(d / "**" / f"ffmpeg{exe}"), recursive=True)
            if hits:
                ffmpeg = hits[0]
                break
    if not ffmpeg or not Path(ffmpeg).exists() and not shutil.which(ffmpeg):
        return None, None
    probe = Path(ffmpeg).with_name(f"ffprobe{exe}")
    ffprobe = str(probe) if probe.exists() else shutil.which("ffprobe")
    return ffmpeg, ffprobe


def probe_size(ffprobe: str, path: Path) -> tuple[int, int]:
    out = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0",
                          "-show_entries", "stream=width,height", "-of", "csv=p=0",
                          str(path)], capture_output=True, text=True, check=True).stdout
    w, h = out.strip().splitlines()[0].split(",")[:2]
    return int(w), int(h)


def make_compare(ffmpeg: str, ffprobe: str, original: Path, enhanced: Path,
                 out: Path, mode: str) -> None:
    w, h = probe_size(ffprobe, enhanced)
    cap = 1920 if mode == "side" else 3840          # keep the result playable
    if w > cap:
        h, w = round(h * cap / w), cap
    w -= w % 2
    h -= h % 2
    sc = f"scale={w}:{h}:flags=lanczos,setsar=1"
    if mode == "side":
        graph = (f"[1:v]{sc}[o];[0:v]{sc}[e];"
                 f"[o][e]hstack=inputs=2:shortest=1,format=yuv420p[v]")
    else:  # split wipe: left half original, right half DLSS 5
        half = (w // 2) - (w // 2) % 2
        graph = (f"[1:v]{sc},crop={half}:{h}:0:0[l];"
                 f"[0:v]{sc},crop={w - half}:{h}:{half}:0[r];"
                 f"[l][r]hstack=inputs=2:shortest=1,"
                 f"drawbox=x={half - 1}:y=0:w=2:h={h}:color=white@0.85:t=fill,"
                 f"format=yuv420p[v]")
    base = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(enhanced), "-i", str(original), "-filter_complex", graph,
            "-map", "[v]", "-map", "1:a:0?"]
    tail = ["-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)]
    encoders = [["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"],
                ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "19"]]
    err = ""
    for enc in encoders:
        r = subprocess.run(base + enc + tail, capture_output=True, text=True)
        if r.returncode == 0:
            return
        err = r.stderr.strip()
    raise ToolError("ffmpeg could not build the comparison video:\n" + err[-1500:])


# --------------------------------------------------------------------------- #
# Job handling
# --------------------------------------------------------------------------- #

def collect_inputs(paths: list[str], recursive: bool, suffix: str) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        hits = glob.glob(p) if any(c in p for c in "*?[") else [p]
        for h in hits:
            path = Path(h).expanduser()
            if path.is_dir():
                it = path.rglob("*") if recursive else path.iterdir()
                files += sorted(f for f in it if f.is_file() and f.suffix.lower() in VIDEO_EXTS)
            elif path.is_file():
                files.append(path)
            else:
                warn(f"not found: {h}")
    seen, result = set(), []
    for f in files:
        r = f.resolve()
        if r in seen:
            continue
        seen.add(r)
        if suffix and suffix.lower() in r.stem.lower():  # our own earlier outputs
            continue
        if r.suffix.lower() not in VIDEO_EXTS:
            warn(f"skipping (not a video extension): {r.name}")
            continue
        result.append(r)
    return result


def pick_files() -> list[str]:
    """Windows file-open dialog via PowerShell (python_embeded has no tkinter)."""
    exts = ";".join(f"*{e}" for e in sorted(VIDEO_EXTS))
    ps = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
        "Add-Type -AssemblyName System.Windows.Forms;"
        "$owner=New-Object System.Windows.Forms.Form -Property @{TopMost=$true};"
        "$d=New-Object System.Windows.Forms.OpenFileDialog;"
        "$d.Multiselect=$true;$d.Title='Choose video(s) for DLSS 5';"
        f"$d.Filter='Videos|{exts}|All files|*.*';"
        "if($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK){$d.FileNames}"
    )
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass",
                            "-Command", ps], capture_output=True)
    except FileNotFoundError:
        warn("PowerShell not found - pass the video paths instead.")
        return []
    out = r.stdout.decode("utf-8", "replace").lstrip("﻿")
    return [line.strip() for line in out.splitlines() if line.strip()]


def existing_output(out_dir: Path, stem: str, suffix: str) -> Path | None:
    for f in out_dir.glob(glob.escape(stem + suffix) + ".*"):
        if f.suffix.lower() in VIDEO_EXTS:
            return f
    return None


def strings_in(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings_in(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from strings_in(v)


def history_error(entry: dict) -> str:
    lines = []
    for item in (entry.get("status") or {}).get("messages", []) or []:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            continue
        kind, data = item[0], item[1] or {}
        if kind == "execution_error":
            lines.append(f"{data.get('node_type', '?')}: {data.get('exception_message', '').strip()}")
            tb = data.get("traceback") or []
            if tb:
                lines.append("  " + "  ".join(tb[-3:]).strip())
        elif kind == "execution_interrupted":
            lines.append("interrupted")
    return "\n".join(lines) or "unknown error (see the ComfyUI console/log)"


def run_job(comfy: Comfy, listener: ProgressListener, workflow: dict,
            label: str) -> dict:
    pid = comfy.queue(workflow)
    t0 = time.time()
    first = None  # (value, time) of first progress sample, for fps
    try:
        while True:
            entry = comfy.history(pid)
            if entry is not None:
                st = entry.get("status") or {}
                if st.get("completed") or st.get("status_str") in ("success", "error"):
                    status_line("")
                    sys.stdout.write("\r")
                    return entry
            p = listener.get(pid)
            elapsed = time.time() - t0
            if p and p[1] > 0:
                v, m, t = p
                if first is None or v < first[0]:
                    first = (v, t)
                rate = (v - first[0]) / (t - first[1]) if t > first[1] else 0.0
                eta = f"  ETA {fmt_time((m - v) / rate)}" if rate > 0 else ""
                status_line(f"  {label}  {v}/{m} ({100 * v / m:5.1f}%)  "
                            f"{rate:5.1f} fps{eta}  elapsed {fmt_time(elapsed)}")
            else:
                status_line(f"  {label}  rendering ... elapsed {fmt_time(elapsed)}")
            time.sleep(1.0)
    except KeyboardInterrupt:
        status_line("")
        sys.stdout.write("\r")
        log("  Cancelling the current render ...")
        comfy.cancel(pid)
        raise


def check_environment(comfy: Comfy, verbose: bool) -> tuple[dict, dict, dict | None]:
    stats = comfy.get("/system_stats") or {}
    system = stats.get("system", {}) if isinstance(stats, dict) else {}
    devices = stats.get("devices", []) if isinstance(stats, dict) else []
    settings = comfy.object_info(SETTINGS_CLASS)
    video = comfy.object_info(VIDEO_CLASS)
    preview = comfy.object_info("PreviewAny")
    if verbose:
        log(f"ComfyUI     : {system.get('comfyui_version', '?')}  (python {system.get('python_version', '?').split(' ')[0]})")
        for d in devices:
            vram = d.get("vram_total", 0) / 2**30
            log(f"GPU         : {d.get('name', '?')}  {vram:.1f} GB")
        log(f"DLSS5 nodes : {'found' if settings and video else 'MISSING'}")
    if not settings or not video:
        raise ToolError(
            "The DLSS5 nodes are not loaded in this ComfyUI.\n"
            "  Install ComfyUI-DLSS5-Enhancer into ComfyUI\\custom_nodes, run its\n"
            "  install_runtime.py, then restart ComfyUI. See README.md.")
    if verbose and devices and not any("nvidia" in str(d.get("name", "")).lower() for d in devices):
        warn("No NVIDIA GPU reported by ComfyUI - DLSS 5 needs an RTX 30/40/50 card.")
    if verbose:
        for label, schema in (("DLSS5 Settings", settings), ("DLSS5 Enhance Video File", video)):
            log(f"\n{label} inputs:")
            for name, spec in all_inputs(schema).items():
                kind, options, opts = parse_spec(spec)
                if kind == "COMBO":
                    desc = " | ".join(map(str, options))
                elif kind in ("INT", "FLOAT"):
                    desc = f"{kind} {opts.get('min', '')}..{opts.get('max', '')}"
                else:
                    desc = kind
                log(f"  {name:28s} {desc}   (default: {opts.get('default', '-')})")
    return settings, video, preview


def build_workflow(settings_schema, video_schema, preview_schema,
                   settings_over: dict, video_over: dict) -> dict:
    link_name = find_link_input(video_schema, SETTINGS_TYPE) or "settings"
    wf = {
        "1": {"class_type": SETTINGS_CLASS,
              "inputs": build_inputs(settings_schema, settings_over, {}, "DLSS5 Settings")},
        "2": {"class_type": VIDEO_CLASS,
              "inputs": build_inputs(video_schema, video_over, {link_name: ["1", 0]},
                                     "DLSS5 Enhance Video File")},
    }
    if not video_schema.get("output_node"):
        # ComfyUI only executes graphs that end in an output node.
        if not preview_schema:
            raise ToolError("This ComfyUI has no 'PreviewAny' node to terminate the graph; "
                            "update ComfyUI.")
        src = next(iter((preview_schema.get("input", {}).get("required") or {"source": 0})))
        wf["3"] = {"class_type": "PreviewAny", "inputs": {src: ["2", 0]}}
    return wf


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dlss5_reprocess",
        description="Reprocess recorded videos with DLSS 5 Neural Rendering "
                    "(via ComfyUI + ComfyUI-DLSS5-Enhancer).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="examples:\n"
               "  dlss5_reprocess.py clip.mp4 --comfy-dir C:\\ComfyUI_windows_portable\n"
               "  dlss5_reprocess.py D:\\Recordings -r --preset cinematic --compare split\n"
               "  dlss5_reprocess.py clip.mp4 --test 240 --upscale 2x\n"
               "  dlss5_reprocess.py --check --comfy-dir C:\\ComfyUI_windows_portable")
    p.add_argument("inputs", nargs="*", help="video files, folders or wildcards")
    p.add_argument("-r", "--recursive", action="store_true", help="search folders recursively")
    p.add_argument("-o", "--out", help="output folder (default: a 'DLSS5' folder next to each input)")
    p.add_argument("--suffix", default="_DLSS5", help="added to output names (default: _DLSS5)")
    p.add_argument("--overwrite", action="store_true", help="re-render even if an output exists")
    p.add_argument("--pick", action="store_true",
                   help="choose files in a window (default on Windows when no files are given)")

    g = p.add_argument_group("ComfyUI")
    g.add_argument("--server", default="http://127.0.0.1:8188", help="ComfyUI URL (default: %(default)s)")
    g.add_argument("--comfy-dir", help="ComfyUI portable folder; started automatically if not running")
    g.add_argument("--keep-comfy", action="store_true", help="leave a ComfyUI we started running")
    g.add_argument("--launch-timeout", type=float, default=300, help="seconds to wait for ComfyUI startup")

    g = p.add_argument_group("look (DLSS5 Settings node)")
    g.add_argument("--preset", default="natural", choices=sorted(PRESETS),
                   help="starting point for the look (default: natural)")
    g.add_argument("--upscale", help="1x | 1.5x | 1.724x | 2x | 3x  (1x = native/DLAA)")
    g.add_argument("--style", help="Default | Natural | Cinematic")
    g.add_argument("--intensity", type=float, help="nr_intensity 0-1 (below 1 blends toward the source)")
    g.add_argument("--tone", type=float, help="local_tone_strength 0-2")
    g.add_argument("--structure", type=float, help="local_structure_strength 0-2")
    g.add_argument("--skin", type=float, help="skin_structure_strength -1..2 (needs --mask on)")
    g.add_argument("--mask", choices=["on", "off"], help="automatic skin mask")
    g.add_argument("--model", help="dlss_model_preset: Default | J | K | L | M")
    g.add_argument("--nr-preset", help="nr_preset (Default, Preset #1..#3)")
    g.add_argument("--motion", help="auto | optical_flow | none")
    g.add_argument("--scene-threshold", type=float, help="scene-cut sensitivity 0.01-1")
    g.add_argument("--warmup", type=int, help="warmup frames 0-16")
    g.add_argument("--runtime-dir", help="DLSS 5 runtime folder, if not auto-detected")
    g.add_argument("--set", action="append", metavar="NAME=VALUE",
                   help="set any DLSS5 Settings input by its exact name (repeatable)")

    g = p.add_argument_group("output video")
    g.add_argument("--codec", help="H.264 | HEVC | AV1 | ProRes Proxy")
    g.add_argument("--container", help="MP4 | MKV | MOV")
    g.add_argument("--quality", help="Auto | Good | Best | Max")
    g.add_argument("--test", type=int, metavar="N", help="render only the first N frames (quick preview)")
    g.add_argument("--no-audio", action="store_true", help="do not copy audio")
    g.add_argument("--no-verify", action="store_true",
                   help="skip the node's proof that DLSS 5 really ran (not recommended)")
    g.add_argument("--video-set", action="append", metavar="NAME=VALUE",
                   help="set any DLSS5 Enhance Video File input by name (repeatable)")

    g = p.add_argument_group("comparison")
    g.add_argument("--compare", choices=["none", "split", "side"], default="none",
                   help="also write a before/after video: split = wipe, side = side-by-side")
    g.add_argument("--ffmpeg", help="path to ffmpeg(.exe) or its folder")

    g = p.add_argument_group("diagnostics")
    g.add_argument("--check", action="store_true", help="check the setup and list every option, then exit")
    g.add_argument("--selftest", action="store_true", help="run the node pack's DLSS 5 selftest, then exit")
    g.add_argument("--dry-run", action="store_true", help="print the ComfyUI job(s) without rendering")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def settings_overrides(a) -> dict:
    over = dict(PRESETS[a.preset])
    if a.upscale and a.upscale.replace(".", "", 1).isdigit():
        a.upscale += "x"                       # "--upscale 2" -> "2x"
    explicit = {
        "upscaling_mode": a.upscale, "nr_style": a.style, "nr_intensity": a.intensity,
        "local_tone_strength": a.tone, "local_structure_strength": a.structure,
        "skin_structure_strength": a.skin, "automatic_mask": a.mask,
        "dlss_model_preset": a.model, "nr_preset": a.nr_preset, "motion": a.motion,
        "scene_change_threshold": a.scene_threshold, "warmup_frames": a.warmup,
        "runtime_dir": a.runtime_dir,
    }
    over.update({k: v for k, v in explicit.items() if v is not None})
    if a.skin is not None and a.mask is None:
        over["automatic_mask"] = "on"
    over.update(parse_kv(a.set))
    return over


def run_selftest(comfy_root: Path | None, py: Path | None) -> int:
    if not comfy_root:
        raise ToolError("--selftest needs --comfy-dir")
    hits = glob.glob(str(comfy_root / "custom_nodes" / "*DLSS5*" / "selftest.py"))
    if not hits:
        raise ToolError("selftest.py not found - is ComfyUI-DLSS5-Enhancer installed?")
    cmd = [str(py), hits[0], "--frames", "5"]
    log("Running: " + " ".join(cmd))
    return subprocess.call(cmd)


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    if os.name == "nt":
        os.system("")  # enable ANSI/\r handling in old consoles

    log(f"DLSS 5 Reprocess {__version__}")
    py, main_py, comfy_root = resolve_comfy(a.comfy_dir or auto_comfy_dir())

    if a.selftest:
        return run_selftest(comfy_root, py)

    if not a.inputs and not a.check and (a.pick or os.name == "nt"):
        log("Choose the video(s) in the file window ...")
        a.inputs = pick_files()
        for f in a.inputs:
            log(f"  {f}")
    files = collect_inputs(a.inputs, a.recursive, a.suffix) if a.inputs else []
    if not files and not a.check:
        log("No input videos. Drag video files onto the .bat, or pass paths. Use -h for help.")
        return 2

    comfy = Comfy(a.server)
    proc = ComfyProcess()
    listener = None
    results: list[tuple[str, str, str]] = []
    try:
        if not comfy.is_up():
            if not main_py:
                raise ToolError(f"ComfyUI is not running at {comfy.base} and no ComfyUI install was found.\n"
                                "  Run install.bat, set COMFY_DIR in config.txt, or pass --comfy-dir.")
            proc.start(comfy, py, main_py, a.launch_timeout)

        settings_schema, video_schema, preview_schema = check_environment(comfy, verbose=a.check)
        if a.check:
            return 0

        s_over = settings_overrides(a)
        v_base = {"codec": a.codec, "container": a.container, "quality": a.quality,
                  "max_frames": a.test if a.test else None,
                  "copy_audio": False if a.no_audio else None,
                  "verify_neural_rendering": False if a.no_verify else None}
        v_base.update(parse_kv(a.video_set))
        if a.test and "max_frames" not in all_inputs(video_schema):
            warn("this node pack version has no max_frames input; --test will render the whole file")
        has_outdir = "output_directory" in all_inputs(video_schema)
        # validate every option once, before anything is skipped or rendered
        build_workflow(settings_schema, video_schema, preview_schema, s_over,
                       dict(v_base, video_path="check", filename_prefix="check"))

        ffmpeg = ffprobe = None
        if a.compare != "none":
            ffmpeg, ffprobe = find_ffmpeg(a.ffmpeg, comfy_root)
            if not ffmpeg or not ffprobe:
                warn("ffmpeg/ffprobe not found - comparison videos will be skipped "
                     "(use --ffmpeg to point at them).")

        listener = ProgressListener(comfy)
        listener.start()

        suffix = a.suffix + (f"_test{a.test}f" if a.test else "")
        log(f"\n{len(files)} video(s) | preset: {a.preset}"
            + (f" | test: first {a.test} frames" if a.test else "") + "\n")

        for i, src in enumerate(files, 1):
            label = f"[{i}/{len(files)}] {src.name}"
            out_dir = Path(a.out).expanduser().resolve() if a.out else src.parent / "DLSS5"
            out_dir.mkdir(parents=True, exist_ok=True)
            done = existing_output(out_dir, src.stem, suffix)
            if done and not a.overwrite:
                log(f"{label}: already done -> {done.name} (use --overwrite to redo)")
                results.append((src.name, "skipped", str(done)))
                continue

            # a unique prefix makes ComfyUI re-run instead of serving a cached result,
            # and lets us find the file; it is renamed to <name><suffix>.<ext> afterwards
            prefix = f"dlss5job_{int(time.time())}_{i}"
            v_over = dict(v_base, video_path=str(src), filename_prefix=prefix)
            if has_outdir:
                v_over["output_directory"] = str(out_dir)
            wf = build_workflow(settings_schema, video_schema, preview_schema, s_over, v_over)

            if a.dry_run:
                log(f"{label}: workflow\n" + json.dumps(wf, indent=2))
                results.append((src.name, "dry-run", ""))
                continue

            log(f"{label}")
            before = set(out_dir.iterdir())
            t0 = time.time()
            entry = run_job(comfy, listener, wf, label)
            took = fmt_time(time.time() - t0)
            st = entry.get("status") or {}
            if st.get("status_str") == "error":
                err = history_error(entry)
                log(f"  FAILED after {took}:\n    " + err.replace("\n", "\n    "))
                results.append((src.name, "failed", err.splitlines()[0]))
                continue

            produced = None
            for s in strings_in(entry.get("outputs", {})):
                cand = Path(s)
                if cand.suffix.lower() in VIDEO_EXTS and cand.is_file() and prefix in cand.name:
                    produced = cand
                    break
            if not produced:
                new = [f for f in set(out_dir.iterdir()) - before
                       if f.name.startswith(prefix) and f.suffix.lower() in VIDEO_EXTS]
                produced = max(new, key=lambda f: f.stat().st_size) if new else None
            if not produced:
                hint = "" if has_outdir else " Check the ComfyUI output folder."
                log(f"  Finished in {took}, but the output file could not be located.{hint}")
                results.append((src.name, "unknown", ""))
                continue

            final = out_dir / f"{src.stem}{suffix}{produced.suffix}"
            if final.exists():
                final.unlink()
            if produced.parent != out_dir:
                shutil.move(str(produced), str(final))
            else:
                os.replace(produced, final)
            log(f"  done in {took} -> {final}")
            results.append((src.name, "ok", str(final)))

            if a.compare != "none" and ffmpeg and ffprobe:
                cmp_path = out_dir / f"{src.stem}{suffix}_compare_{a.compare}.mp4"
                try:
                    make_compare(ffmpeg, ffprobe, src, final, cmp_path, a.compare)
                    log(f"  comparison -> {cmp_path.name}")
                except (ToolError, subprocess.CalledProcessError, ValueError, IndexError) as e:
                    warn(f"comparison failed: {e}")

    except KeyboardInterrupt:
        log("\nStopped by user.")
        return 130
    except ToolError as e:
        log(f"\nERROR: {e}")
        return 1
    except urllib.error.URLError as e:
        log(f"\nERROR: lost connection to ComfyUI ({e.reason}).")
        if proc.proc:
            log(proc.tail())
        return 1
    finally:
        if listener:
            listener.stop_flag.set()
        if not a.keep_comfy:
            proc.stop()

    if results:
        log("\nSummary")
        for name, state, info in results:
            log(f"  {state:8s} {name}" + (f"  ->  {info}" if info else ""))
    return 0 if all(r[1] in ("ok", "skipped", "dry-run") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
