#!/usr/bin/env python3
"""
DLSS 5 Studio - a local UI for dlss5_reprocess.

Runs a small web server on 127.0.0.1 and opens it in your browser. From there:
  * queue videos, scrub through them and compare original vs result with a wipe
  * tune every DLSS 5 setting, preview DLSS 5 on a single frame
  * color-grade and finish the result (exposure, contrast, saturation, vibrance,
    temperature/tint, shadows/highlights, color wheels, LUTs, sharpen, denoise,
    vignette, grain) with a live preview
  * set in/out points, test-render a few seconds, render the whole queue

DLSS 5 runs through ComfyUI + ComfyUI-DLSS5-Enhancer (see README.md); the grade
and the final encode run through ffmpeg (the copy bundled with the node pack is
found automatically). Only the Python standard library is used.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import urllib.request
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dlss5_reprocess as core  # noqa: E402

__version__ = "1.1.0"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SETTINGS_FILE = core.DATA_DIR / "studio_settings.json"
PREVIEW_MAX_W = 1600

# --------------------------------------------------------------------------- #
# default settings (the UI sends the whole structure back on every change)
# --------------------------------------------------------------------------- #

DEFAULT_GRADE = {
    "enabled": True,
    "exposure": 0.0, "contrast": 0, "brightness": 0, "gamma": 0,
    "saturation": 0, "vibrance": 0, "temperature": 0, "tint": 0, "hue": 0,
    "shadows": 0, "highlights": 0, "blacks": 0, "whites": 0,
    "sh_r": 0, "sh_g": 0, "sh_b": 0, "mid_r": 0, "mid_g": 0, "mid_b": 0,
    "hi_r": 0, "hi_g": 0, "hi_b": 0,
    "lut_path": "", "lut_strength": 100,
    "sharpen": 0, "denoise": 0, "vignette": 0, "grain": 0,
}
DEFAULT_SETTINGS = {
    "dlss": {"enabled": True, "look": "natural", "values": dict(core.PRESETS["natural"])},
    "grade": dict(DEFAULT_GRADE),
    "output": {"codec": "HEVC", "container": "MP4", "quality": "Best", "encoder": "auto",
               "audio": True, "out_dir": "", "suffix": "_DLSS5", "compare": "none",
               "test_seconds": 5, "verify": True},
}


def merge(base: dict, over: dict) -> dict:
    out = json.loads(json.dumps(base))
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and k != "values":
            out[k] = merge(out[k], v)
        else:
            out[k] = v
    return out


def load_store() -> dict:
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    return {"current": merge(DEFAULT_SETTINGS, data.get("current", {})),
            "presets": data.get("presets", {})}


def save_store(store: dict) -> None:
    try:
        core.DATA_DIR.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(store, indent=1), encoding="utf-8")
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# ffmpeg helpers
# --------------------------------------------------------------------------- #

class FF:
    def __init__(self, ffmpeg: str | None, ffprobe: str | None):
        self.ffmpeg, self.ffprobe = ffmpeg, ffprobe
        self.filters: set[str] = set()
        self.encoders: set[str] = set()
        if ffmpeg:
            self.filters = self._names(["-filters"], r"^\s*[TSC.|]{2,3}\s+([\w-]+)\s")
            self.encoders = self._names(["-encoders"], r"^\s*V[\w.]{5}\s+([\w-]+)\s")

    def _names(self, args, pattern) -> set[str]:
        try:
            out = subprocess.run([self.ffmpeg, "-hide_banner"] + args, capture_output=True,
                                 text=True, creationflags=NO_WINDOW).stdout
        except Exception:
            return set()
        rx = re.compile(pattern)
        return {m.group(1) for line in out.splitlines() if (m := rx.match(line))}

    def probe(self, path: Path) -> dict:
        info = {"w": 0, "h": 0, "fps": 0.0, "duration": 0.0, "audio": False}
        if not self.ffprobe:
            return info
        try:
            out = subprocess.run(
                [self.ffprobe, "-v", "error", "-show_entries",
                 "stream=codec_type,width,height,avg_frame_rate,r_frame_rate:format=duration",
                 "-of", "json", str(path)],
                capture_output=True, text=True, creationflags=NO_WINDOW).stdout
            d = json.loads(out or "{}")
        except Exception:
            return info
        for s in d.get("streams", []):
            if s.get("codec_type") == "video" and not info["w"]:
                info["w"], info["h"] = s.get("width", 0), s.get("height", 0)
                for key in ("avg_frame_rate", "r_frame_rate"):
                    num, _, den = str(s.get(key, "0/1")).partition("/")
                    try:
                        fps = float(num) / float(den or 1)
                    except (ValueError, ZeroDivisionError):
                        fps = 0
                    if fps > 0:
                        info["fps"] = round(fps, 3)
                        break
            elif s.get("codec_type") == "audio":
                info["audio"] = True
        try:
            info["duration"] = float(d.get("format", {}).get("duration", 0))
        except (TypeError, ValueError):
            pass
        return info

    def run(self, args: list[str], duration: float = 0, on_progress=None,
            cancel: threading.Event | None = None) -> None:
        cmd = [self.ffmpeg, "-hide_banner", "-y", "-nostats", "-progress", "pipe:1"] + args
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        err: list[str] = []
        t = threading.Thread(target=lambda: err.extend(p.stderr), daemon=True)
        t.start()
        for line in p.stdout:
            if cancel is not None and cancel.is_set():
                p.kill()
                break
            key, _, val = line.strip().partition("=")
            if key in ("out_time_us", "out_time_ms") and on_progress and duration > 0:
                try:
                    on_progress(min(1.0, int(val) / 1e6 / duration))
                except ValueError:
                    pass
        p.wait()
        t.join(2)
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        if p.returncode != 0:
            tail = "".join(err[-12:]).strip()
            raise core.ToolError(tail or f"ffmpeg failed ({p.returncode})")

    def frame(self, src: Path, t: float, out: Path, vf: str | None = None) -> None:
        args = ["-loglevel", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(src),
                "-frames:v", "1"]
        if vf:
            args += ["-filter_complex", vf, "-map", "[v]"]
        args += [str(out)]
        r = subprocess.run([self.ffmpeg, "-hide_banner", "-y"] + args, capture_output=True,
                           text=True, creationflags=NO_WINDOW)
        if r.returncode != 0 or not out.exists():
            # seeking past the end gives nothing: retry slightly earlier
            if t > 0.5:
                return self.frame(src, t - 0.5, out, vf)
            raise core.ToolError(r.stderr.strip()[-600:] or "could not read a frame")


class Cancelled(Exception):
    pass


def lut_escape(path: str) -> str:
    p = path.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    return f"'{p}'"


def grade_graph(g: dict, avail: set[str], scale_w: int | None = None,
                final: bool = False) -> str:
    """Build an ffmpeg filter_complex for the grade. Input [0:v], output [v]."""
    f: list[str] = []
    ok = lambda name: not avail or name in avail  # noqa: E731

    if g.get("enabled", True):
        d = g["denoise"] / 100
        if d > 0 and ok("hqdn3d"):
            f.append(f"hqdn3d={4 * d:.2f}:{3 * d:.2f}:{6 * d:.2f}:{4.5 * d:.2f}")

        # tone curve: exposure, shadows, highlights, blacks (fade), whites
        ev, sh, hi = g["exposure"], g["shadows"] / 100, g["highlights"] / 100
        bl, wh = g["blacks"] / 100, g["whites"] / 100
        if (ev or sh or hi or bl or wh) and ok("curves"):
            pts, last = [], -1.0
            lo_out, hi_out = 0.25 * bl, 1.0 + 0.3 * min(0.0, wh)
            for i in range(17):
                x = i / 16
                y = min(1.0, x * (2 ** ev))
                y += 0.6 * sh * y * (1 - y) ** 2 + 0.6 * hi * y * y * (1 - y)
                if wh > 0:
                    y = min(1.0, y * (1 + 0.3 * wh))
                y = lo_out + max(0.0, min(1.0, y)) * (hi_out - lo_out)
                y = max(last + 1e-4, min(1.0, y)) if i else max(0.0, y)
                last = y
                pts.append(f"{x:.4f}/{min(1.0, y):.4f}")
            f.append("curves=master='" + " ".join(pts) + "'")

        con, bri, gam, sat = (g["contrast"] / 100, g["brightness"] / 100,
                              g["gamma"] / 100, g["saturation"] / 100)
        if (con or bri or gam or sat) and ok("eq"):
            f.append(f"eq=contrast={1 + 0.6 * con:.3f}:brightness={0.25 * bri:.3f}"
                     f":gamma={2 ** gam:.3f}:saturation={max(0.0, 1 + sat):.3f}")

        warm, tint = g["temperature"] / 100 * 0.18, g["tint"] / 100 * 0.12
        cb = {}
        for rng, pre in (("s", "sh"), ("m", "mid"), ("h", "hi")):
            cb[f"r{rng}"] = warm + g[f"{pre}_r"] / 100 * 0.5
            cb[f"g{rng}"] = -tint + g[f"{pre}_g"] / 100 * 0.5
            cb[f"b{rng}"] = -warm + g[f"{pre}_b"] / 100 * 0.5
        if any(abs(v) > 1e-4 for v in cb.values()) and ok("colorbalance"):
            f.append("colorbalance=" + ":".join(f"{k}={max(-1, min(1, v)):.3f}"
                                                for k, v in cb.items()))

        if g["vibrance"] and ok("vibrance"):
            f.append(f"vibrance=intensity={g['vibrance'] / 100:.3f}")
        if g["hue"] and ok("hue"):
            f.append(f"hue=h={g['hue']}")

        s = g["sharpen"] / 100
        if s > 0:
            if ok("cas"):
                f.append(f"cas=strength={s:.3f}")
            elif ok("unsharp"):
                f.append(f"unsharp=5:5:{1.5 * s:.2f}")
        v = g["vignette"] / 100
        if v > 0 and ok("vignette"):
            f.append(f"vignette=angle={0.15 + 0.6 * v:.3f}")
        gr = g["grain"]
        if gr > 0 and ok("noise"):
            f.append(f"noise=alls={max(1, round(gr * 0.25))}:allf=t")

    if scale_w:
        f.append(f"scale='min({scale_w},iw)':-2:flags=bicubic")
    if final:
        f.append("format=yuv420p")
    chain = ",".join(f) or "null"

    lut = (g.get("lut_path") or "").strip() if g.get("enabled", True) else ""
    if lut and Path(lut).is_file() and ok("lut3d"):
        strength = max(0, min(100, g.get("lut_strength", 100))) / 100
        # apply the LUT first, then the rest of the chain
        if strength >= 0.999:
            return f"[0:v]lut3d=file={lut_escape(lut)},{chain}[v]"
        return (f"[0:v]split[a][b];[b]lut3d=file={lut_escape(lut)}[l];"
                f"[a][l]blend=all_mode=normal:all_opacity={strength:.3f},{chain}[v]")
    return f"[0:v]{chain}[v]"


def grade_is_active(g: dict) -> bool:
    if not g.get("enabled", True):
        return False
    for k, v in DEFAULT_GRADE.items():
        if k in ("enabled", "lut_strength"):
            continue
        if g.get(k, v) != v:
            return True
    return False


QUALITY_Q = {"Good": 24, "Best": 19, "Max": 15, "Auto": 20}


def encoder_args(ff: FF, codec: str, container: str, quality: str, mode: str) -> list[list[str]]:
    """Candidate encoder argument lists, best first."""
    q = QUALITY_Q.get(quality, 19)
    hw = {"H.264": "h264_nvenc", "HEVC": "hevc_nvenc", "AV1": "av1_nvenc"}.get(codec)
    tag = ["-tag:v", "hvc1"] if codec == "HEVC" and container in ("MP4", "MOV") else []
    nv = [["-c:v", hw, "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", str(q),
           "-b:v", "0"] + tag] if hw and hw in ff.encoders else []
    cpu = []
    if codec == "H.264" and "libx264" in ff.encoders:
        cpu = [["-c:v", "libx264", "-preset", "veryfast", "-crf", str(q - 1)]]
    elif codec == "HEVC" and "libx265" in ff.encoders:
        cpu = [["-c:v", "libx265", "-preset", "veryfast", "-crf", str(q + 1)] + tag]
    elif codec == "AV1":
        if "libsvtav1" in ff.encoders:
            cpu = [["-c:v", "libsvtav1", "-preset", "8", "-crf", str(q + 10)]]
        elif "libaom-av1" in ff.encoders:
            cpu = [["-c:v", "libaom-av1", "-cpu-used", "6", "-crf", str(q + 10), "-b:v", "0"]]
    elif codec == "ProRes Proxy":
        return [["-c:v", "prores_ks", "-profile:v", "0"]]
    if mode == "nvenc":
        return nv or cpu
    if mode == "cpu":
        return cpu or nv
    return nv + cpu or [["-c:v", "libx264", "-preset", "veryfast", "-crf", str(q)]]


# --------------------------------------------------------------------------- #
# jobs
# --------------------------------------------------------------------------- #

class Job:
    def __init__(self, src: Path, info: dict):
        self.id = uuid.uuid4().hex[:10]
        self.src = src
        self.name = src.name
        self.info = info
        self.trim_in = 0.0
        self.trim_out = 0.0          # 0 = end of file
        self.test = False
        self.status = "ready"        # ready | queued | running | done | failed | cancelled
        self.stage = ""
        self.progress = 0.0
        self.detail = ""
        self.output: Path | None = None
        self.compare: Path | None = None
        self.error = ""
        self.settings: dict | None = None
        self.started = 0.0
        self.finished = 0.0

    def to_json(self) -> dict:
        return {"id": self.id, "name": self.name, "src": str(self.src), "info": self.info,
                "trim_in": self.trim_in, "trim_out": self.trim_out, "test": self.test,
                "status": self.status, "stage": self.stage, "progress": self.progress,
                "detail": self.detail, "error": self.error,
                "output": str(self.output) if self.output else "",
                "compare": str(self.compare) if self.compare else "",
                "elapsed": (self.finished or time.time()) - self.started if self.started else 0}


class Studio:
    def __init__(self, args):
        self.args = args
        self.lock = threading.RLock()
        self.jobs: list[Job] = []
        self.store = load_store()
        self.cache = Path(tempfile.mkdtemp(prefix="dlss5studio_"))
        self.dlss_frames: dict[str, Path] = {}

        self.py, self.main_py, self.comfy_root = core.resolve_comfy(args.comfy_dir or core.auto_comfy_dir())
        self.comfy = core.Comfy(args.server)
        self.proc = core.ComfyProcess()
        self.comfy_state = "starting"
        self.comfy_msg = ""
        self.gpu = ""
        self.schemas: dict = {}
        self.listener: core.ProgressListener | None = None

        ffmpeg, ffprobe = core.find_ffmpeg(args.ffmpeg, self.comfy_root)
        self.ff = FF(ffmpeg, ffprobe)

        self.run_event = threading.Event()
        self.cancel_event = threading.Event()
        self.current_pid: str | None = None
        self.comfy_busy = threading.Lock()
        threading.Thread(target=self._start_comfy, daemon=True).start()
        threading.Thread(target=self._worker, daemon=True).start()

    # ---- ComfyUI ---------------------------------------------------------- #

    def _start_comfy(self) -> None:
        try:
            if not self.comfy.is_up():
                if not self.main_py:
                    self.comfy_state = "offline"
                    self.comfy_msg = (f"ComfyUI is not running at {self.comfy.base} and no install was "
                                      "found. Run install.bat or set COMFY_DIR in config.txt.")
                    return
                self.comfy_state = "starting"
                self.proc.start(self.comfy, self.py, self.main_py, self.args.launch_timeout)
            s, v, p = core.check_environment(self.comfy, verbose=False)
            self.schemas = {"settings": s, "video": v, "preview": p,
                            "images": self._find_image_node(), "load": self.comfy.object_info("LoadImage"),
                            "preview_image": self.comfy.object_info("PreviewImage")}
            stats = self.comfy.get("/system_stats") or {}
            devs = stats.get("devices", []) if isinstance(stats, dict) else []
            if devs:
                name = str(devs[0].get("name", ""))
                self.gpu = re.sub(r"^cuda:\d+\s*|\s*:\s*\w+$", "", name).strip()
            self.listener = core.ProgressListener(self.comfy)
            self.listener.start()
            self.comfy_state = "ready"
            self.comfy_msg = ""
        except Exception as e:  # noqa: BLE001
            self.comfy_state = "error"
            self.comfy_msg = str(e)

    def _find_image_node(self) -> dict | None:
        try:
            allinfo = self.comfy.get("/object_info", timeout=60) or {}
        except Exception:
            return None
        for cls, schema in allinfo.items():
            if cls == core.VIDEO_CLASS or not isinstance(schema, dict):
                continue
            kinds = [core.parse_spec(s)[0] for s in core.all_inputs(schema).values()]
            if core.SETTINGS_TYPE in kinds and "IMAGE" in kinds and "IMAGE" in (schema.get("output") or []):
                schema = dict(schema)
                schema["_class"] = cls
                return schema
        return None

    def dlss_overrides(self, settings: dict) -> dict:
        vals = dict(settings["dlss"].get("values") or {})
        return {k: v for k, v in vals.items() if v not in (None, "") or k != "runtime_dir"}

    # ---- queue ------------------------------------------------------------ #

    def add_paths(self, paths: list[str]) -> list[str]:
        files = core.collect_inputs(paths, True, "_DLSS5")
        added = []
        with self.lock:
            have = {j.src for j in self.jobs if not j.test}
            for f in files:
                if f in have:
                    continue
                job = Job(f, self.ff.probe(f))
                self.jobs.append(job)
                added.append(job.id)
        return added

    def get(self, job_id: str) -> Job | None:
        with self.lock:
            return next((j for j in self.jobs if j.id == job_id), None)

    def render(self, ids: list[str] | None, settings: dict) -> int:
        n = 0
        with self.lock:
            for j in self.jobs:
                if (ids is None and j.status in ("ready", "failed", "cancelled")) or \
                        (ids is not None and j.id in ids and j.status != "running"):
                    j.settings = json.loads(json.dumps(settings))
                    j.status, j.stage, j.progress, j.error, j.detail = "queued", "waiting", 0, "", ""
                    n += 1
        if n:
            self.cancel_event.clear()
            self.run_event.set()
        return n

    def test_render(self, job_id: str, t: float, settings: dict) -> str:
        base = self.get(job_id)
        if not base:
            raise core.ToolError("unknown job")
        secs = max(1.0, float(settings["output"].get("test_seconds", 5)))
        test = Job(base.src, base.info)
        test.test = True
        dur = base.info.get("duration") or 0
        test.trim_in = max(0.0, min(t, dur - 0.5)) if dur else t
        test.trim_out = test.trim_in + secs
        test.name = f"{base.src.stem}  [test {secs:g}s @ {fmt_ts(test.trim_in)}]"
        with self.lock:
            self.jobs.insert(self.jobs.index(base) + 1, test)
        self.render([test.id], settings)
        return test.id

    def cancel(self) -> None:
        self.cancel_event.set()
        with self.lock:
            for j in self.jobs:
                if j.status == "queued":
                    j.status, j.stage = "cancelled", ""
        if self.current_pid:
            self.comfy.cancel(self.current_pid)

    def _worker(self) -> None:
        while True:
            self.run_event.wait()
            with self.lock:
                job = next((j for j in self.jobs if j.status == "queued"), None)
                if not job:
                    self.run_event.clear()
                    continue
                job.status, job.started, job.finished = "running", time.time(), 0
            try:
                self._process(job)
                job.status, job.stage, job.progress = "done", "done", 1.0
            except Cancelled:
                job.status, job.stage = "cancelled", ""
            except Exception as e:  # noqa: BLE001
                job.status, job.stage = "failed", ""
                job.error = str(e).strip() or e.__class__.__name__
                traceback.print_exc()
            finally:
                job.finished = time.time()
                self.current_pid = None

    def _process(self, job: Job) -> None:
        s = job.settings
        out = s["output"]
        dl, g = s["dlss"], s["grade"]
        if not self.ff.ffmpeg and (grade_is_active(g) or job.trim_in or job.trim_out
                                   or not dl.get("enabled")):
            raise core.ToolError("ffmpeg was not found; trimming, grading and "
                                 "grade-only renders need it.")
        out_dir = Path(out["out_dir"]).expanduser() if out.get("out_dir") else job.src.parent / "DLSS5"
        out_dir.mkdir(parents=True, exist_ok=True)
        tmp = out_dir / ".dlss5_tmp"
        tmp.mkdir(exist_ok=True)
        container = out.get("container", "MP4")
        codec = out.get("codec", "HEVC")
        if codec == "ProRes Proxy":
            container = "MOV"
        ext = "." + container.lower()
        tag = ""
        if job.test:
            tag = f"_test{int(job.trim_in)}s"
        elif job.trim_in or job.trim_out:
            tag = f"_{int(job.trim_in)}-{int(job.trim_out) if job.trim_out else 'end'}s"
        final = out_dir / f"{job.src.stem}{out.get('suffix', '_DLSS5')}{tag}{ext}"
        temps: list[Path] = []
        cancel = self.cancel_event

        def prog(stage):
            def cb(p):
                job.stage, job.progress = stage, p
            return cb

        try:
            src = job.src
            # 1. trim
            if job.trim_in > 0 or job.trim_out > 0:
                job.stage, job.progress = "cutting", 0
                cut = tmp / f"{job.id}_cut.mkv"
                temps.append(cut)
                dur = (job.trim_out or job.info.get("duration", 0)) - job.trim_in
                args = ["-ss", f"{job.trim_in:.3f}", "-i", str(src)]
                if job.trim_out:
                    args += ["-t", f"{dur:.3f}"]
                args += ["-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset",
                         "veryfast", "-crf", "10", "-pix_fmt", "yuv420p", "-c:a", "aac",
                         "-b:a", "320k", str(cut)]
                if "libx264" not in self.ff.encoders and "h264_nvenc" in self.ff.encoders:
                    i = args.index("libx264")
                    args[i:i + 5] = ["h264_nvenc", "-preset", "p5", "-cq", "12"]
                self.ff.run(args, dur, prog("cutting"), cancel)
                src = cut

            graded = grade_is_active(g)
            # 2. DLSS 5
            if dl.get("enabled", True):
                if self.comfy_state != "ready":
                    raise core.ToolError(f"ComfyUI is not ready ({self.comfy_state}). "
                                         + self.comfy_msg)
                direct = not graded
                v_over = {
                    "video_path": str(src),
                    "filename_prefix": f"dlss5job_{job.id}_{int(time.time())}",
                    "output_directory": str(out_dir if direct else tmp),
                    "codec": codec if direct else "HEVC",
                    "container": container if direct else "MKV",
                    "quality": out.get("quality", "Best") if direct else "Max",
                    "copy_audio": bool(out.get("audio", True)),
                    "verify_neural_rendering": bool(out.get("verify", True)),
                    "max_frames": 0,
                }
                produced = self._run_dlss(job, src, v_over)
                if direct:
                    if final.exists():
                        final.unlink()
                    os.replace(produced, final)
                else:
                    temps.append(produced)
                    src_for_grade = produced
            else:
                src_for_grade = src

            # 3. grade / encode
            if graded or not dl.get("enabled", True):
                if cancel.is_set():
                    raise Cancelled()
                job.stage, job.progress = "grading", 0
                info = self.ff.probe(src_for_grade)
                graph = grade_graph(g, self.ff.filters, final=codec != "ProRes Proxy")
                base = ["-i", str(src_for_grade), "-filter_complex", graph, "-map", "[v]"]
                if out.get("audio", True):
                    base += ["-map", "0:a:0?"]
                    base += ["-c:a", "copy"] if container == "MKV" else ["-c:a", "aac", "-b:a", "256k"]
                else:
                    base += ["-an"]
                if container in ("MP4", "MOV"):
                    base += ["-movflags", "+faststart"]
                last = None
                for enc in encoder_args(self.ff, codec, container, out.get("quality", "Best"),
                                        out.get("encoder", "auto")):
                    try:
                        self.ff.run(base + enc + [str(final)], info["duration"],
                                    prog("grading"), cancel)
                        last = None
                        break
                    except core.ToolError as e:
                        last = e
                if last:
                    raise last
            job.output = final

            # 4. comparison
            mode = out.get("compare", "none")
            if mode in ("split", "side") and self.ff.ffprobe:
                job.stage, job.progress = "comparison", 0
                cmp_path = final.with_name(final.stem + f"_compare_{mode}.mp4")
                core.make_compare(self.ff.ffmpeg, self.ff.ffprobe, src, final, cmp_path, mode)
                job.compare = cmp_path
        finally:
            for t in temps:
                try:
                    t.unlink()
                except OSError:
                    pass
            try:
                tmp.rmdir()
            except OSError:
                pass

    def _run_dlss(self, job: Job, src: Path, v_over: dict) -> Path:
        job.stage, job.progress = "DLSS 5", 0
        sc = self.schemas
        wf = core.build_workflow(sc["settings"], sc["video"], sc["preview"],
                                 self.dlss_overrides(job.settings), v_over)
        out_dir = Path(v_over["output_directory"])
        before = set(out_dir.iterdir())
        with self.comfy_busy:
            pid = self.comfy.queue(wf)
            self.current_pid = pid
            first = None
            while True:
                if self.cancel_event.is_set():
                    self.comfy.cancel(pid)
                    raise Cancelled()
                entry = self.comfy.history(pid)
                if entry is not None:
                    st = entry.get("status") or {}
                    if st.get("completed") or st.get("status_str") in ("success", "error"):
                        break
                p = self.listener.get(pid) if self.listener else None
                if p and p[1] > 0:
                    v, m, t = p
                    job.progress = v / m
                    if first is None or v < first[0]:
                        first = (v, t)
                    rate = (v - first[0]) / (t - first[1]) if t > first[1] else 0
                    eta = f" · ETA {fmt_ts((m - v) / rate)}" if rate > 0 else ""
                    job.detail = f"frame {v}/{m} · {rate:.1f} fps{eta}"
                else:
                    job.detail = "rendering…"
                time.sleep(0.8)
        job.detail = ""
        if (entry.get("status") or {}).get("status_str") == "error":
            raise core.ToolError(core.history_error(entry))
        prefix = v_over["filename_prefix"]
        for s in core.strings_in(entry.get("outputs", {})):
            c = Path(s)
            if c.suffix.lower() in core.VIDEO_EXTS and c.is_file() and prefix in c.name:
                return c
        new = [f for f in set(out_dir.iterdir()) - before
               if f.name.startswith(prefix) and f.suffix.lower() in core.VIDEO_EXTS]
        if not new:
            raise core.ToolError("DLSS 5 finished but its output file was not found.")
        return max(new, key=lambda f: f.stat().st_size)

    # ---- previews --------------------------------------------------------- #

    def _key(self, *parts) -> str:
        return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]

    def source_frame(self, job: Job, t: float) -> Path:
        out = self.cache / f"src_{self._key(str(job.src), round(t, 2))}.png"
        if not out.exists():
            self.ff.frame(job.src, t, out)
        return out

    def preview(self, job_id: str, t: float, settings: dict, use_output: bool) -> dict:
        job = self.get(job_id)
        if not job:
            raise core.ToolError("unknown job")
        if not self.ff.ffmpeg:
            raise core.ToolError("ffmpeg not found - previews need it")
        src_png = self.source_frame(job, t)
        orig = self.cache / f"o_{src_png.stem}.jpg"
        if not orig.exists():
            self.ff.frame(src_png, 0, orig, f"[0:v]scale='min({PREVIEW_MAX_W},iw)':-2[v]")
        kind = "graded"
        if use_output and job.output and job.output.exists():
            ot = t - job.trim_in
            res = self.cache / f"out_{self._key(str(job.output), job.finished, round(ot, 2))}.jpg"
            if not res.exists():
                self.ff.frame(job.output, max(0.0, ot), res,
                              f"[0:v]scale='min({PREVIEW_MAX_W},iw)':-2[v]")
            kind = "rendered"
        else:
            base = src_png
            dkey = self._dlss_key(job, t, settings)
            if settings["dlss"].get("enabled", True) and dkey in self.dlss_frames:
                base = self.dlss_frames[dkey]
                kind = "dlss+graded"
            ow = min(PREVIEW_MAX_W, job.info.get("w") or PREVIEW_MAX_W)
            res = self.cache / f"r_{self._key(str(base), settings['grade'])}.jpg"
            if not res.exists():
                self.ff.frame(base, 0, res, grade_graph(settings["grade"], self.ff.filters, ow))
            if kind == "graded" and not grade_is_active(settings["grade"]):
                kind = "original"
        return {"original": "/img/" + orig.name, "result": "/img/" + res.name, "kind": kind,
                "dlss_cached": self._dlss_key(job, t, settings) in self.dlss_frames}

    def _dlss_key(self, job: Job, t: float, settings: dict) -> str:
        return self._key(str(job.src), round(t, 2), settings["dlss"].get("values"))

    def dlss_preview(self, job_id: str, t: float, settings: dict) -> dict:
        job = self.get(job_id)
        if not job:
            raise core.ToolError("unknown job")
        if self.comfy_state != "ready":
            raise core.ToolError(f"ComfyUI is {self.comfy_state}. {self.comfy_msg}")
        img, load, prev = self.schemas.get("images"), self.schemas.get("load"), self.schemas.get("preview_image")
        if not (img and load and prev):
            raise core.ToolError("This ComfyUI has no DLSS5 image node / LoadImage / PreviewImage.")
        if not self.comfy_busy.acquire(timeout=0.5):
            raise core.ToolError("A render is running - frame previews are available when it finishes.")
        try:
            src_png = self.source_frame(job, t)
            name = self._upload(src_png)
            sc = self.schemas
            link_settings = core.find_link_input(img, core.SETTINGS_TYPE)
            link_image = core.find_link_input(img, "IMAGE")
            out_idx = (img.get("output") or ["IMAGE"]).index("IMAGE")
            load_in = next(iter((load.get("input", {}).get("required") or {"image": 0})))
            prev_in = next(iter((prev.get("input", {}).get("required") or {"images": 0})))
            img_inputs = core.build_inputs(img, {}, {link_settings: ["1", 0], link_image: ["4", 0]},
                                           "DLSS5 Enhance Images")
            wf = {
                "1": {"class_type": core.SETTINGS_CLASS,
                      "inputs": core.build_inputs(sc["settings"], self.dlss_overrides(settings), {},
                                                  "DLSS5 Settings")},
                "4": {"class_type": "LoadImage", "inputs": {load_in: name}},
                "5": {"class_type": img["_class"], "inputs": img_inputs},
                "6": {"class_type": "PreviewImage", "inputs": {prev_in: ["5", out_idx]}},
            }
            pid = self.comfy.queue(wf)
            t0 = time.time()
            while True:
                entry = self.comfy.history(pid)
                if entry is not None and ((entry.get("status") or {}).get("completed") or
                                          (entry.get("status") or {}).get("status_str") in ("success", "error")):
                    break
                if time.time() - t0 > 300:
                    self.comfy.cancel(pid)
                    raise core.ToolError("DLSS 5 frame preview timed out")
                time.sleep(0.4)
            if (entry.get("status") or {}).get("status_str") == "error":
                raise core.ToolError(core.history_error(entry))
            imgs = (entry.get("outputs", {}).get("6") or {}).get("images") or []
            if not imgs:
                raise core.ToolError("DLSS 5 returned no image")
            im = imgs[0]
            q = urllib.parse.urlencode({"filename": im["filename"], "subfolder": im.get("subfolder", ""),
                                        "type": im.get("type", "temp")})
            with urllib.request.urlopen(self.comfy.base + "/view?" + q, timeout=60) as r:
                data = r.read()
            out = self.cache / f"dlss_{self._dlss_key(job, t, settings)}.png"
            out.write_bytes(data)
            self.dlss_frames[self._dlss_key(job, t, settings)] = out
        finally:
            self.comfy_busy.release()
        return self.preview(job_id, t, settings, False)

    def _upload(self, path: Path) -> str:
        boundary = uuid.uuid4().hex
        name = f"dlss5studio_{path.stem}.png"
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
                "Content-Type: image/png\r\n\r\n").encode() + path.read_bytes() + (
            f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue"
            f"\r\n--{boundary}--\r\n").encode()
        req = urllib.request.Request(self.comfy.base + "/upload/image", data=body, method="POST",
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(r.read())
        return (res.get("subfolder", "") + "/" if res.get("subfolder") else "") + res["name"]

    def thumb(self, job_id: str) -> Path:
        job = self.get(job_id)
        if not job or not self.ff.ffmpeg:
            raise core.ToolError("no thumbnail")
        out = self.cache / f"t_{self._key(str(job.src), job.trim_in, job.test)}.jpg"
        if not out.exists():
            dur = job.info.get("duration") or 0
            t = job.trim_in if job.test else min(dur * 0.1, 10)
            self.ff.frame(job.src, t, out, "[0:v]scale=240:-2[v]")
        return out

    # ---- misc ------------------------------------------------------------- #

    def schema_for_ui(self) -> dict:
        s = self.schemas.get("settings")
        fields = []
        if s:
            for name, spec in core.all_inputs(s).items():
                kind, options, opts = core.parse_spec(spec)
                fields.append({"name": name, "kind": kind, "options": options,
                               "min": opts.get("min"), "max": opts.get("max"),
                               "step": opts.get("step"), "default": opts.get("default"),
                               "tooltip": opts.get("tooltip", "")})
        v = self.schemas.get("video")
        vopts = {}
        if v:
            for name, spec in core.all_inputs(v).items():
                kind, options, _ = core.parse_spec(spec)
                if options:
                    vopts[name] = options
        return {"fields": fields, "video_options": vopts, "presets": core.PRESETS,
                "image_preview": bool(self.schemas.get("images"))}

    def state(self) -> dict:
        with self.lock:
            jobs = [j.to_json() for j in self.jobs]
        return {"comfy": {"state": self.comfy_state, "msg": self.comfy_msg, "gpu": self.gpu,
                          "url": self.comfy.base},
                "ffmpeg": bool(self.ff.ffmpeg),
                "nvenc": sorted(e for e in self.ff.encoders if e.endswith("_nvenc")),
                "missing_filters": sorted({"curves", "eq", "colorbalance", "vibrance", "hue", "cas",
                                           "vignette", "noise", "hqdn3d", "lut3d"} - self.ff.filters)
                if self.ff.filters else [],
                "running": any(j["status"] == "running" for j in jobs),
                "jobs": jobs}

    def shutdown(self) -> None:
        self.cancel()
        self.proc.stop()
        shutil.rmtree(self.cache, ignore_errors=True)


def fmt_ts(sec: float) -> str:
    sec = max(0.0, float(sec))
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


# --------------------------------------------------------------------------- #
# Windows dialogs (python_embeded has no tkinter)
# --------------------------------------------------------------------------- #

def ps_dialog(kind: str) -> list[str]:
    if os.name != "nt":
        return []
    head = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;Add-Type -AssemblyName System.Windows.Forms;"
            "$o=New-Object System.Windows.Forms.Form -Property @{TopMost=$true};")
    if kind == "folder":
        body = ("$d=New-Object System.Windows.Forms.FolderBrowserDialog;$d.ShowNewFolderButton=$true;"
                "if($d.ShowDialog($o) -eq 'OK'){$d.SelectedPath}")
    else:
        if kind == "lut":
            flt, multi, title = "LUT files|*.cube;*.3dl|All files|*.*", "$false", "Choose a LUT"
        else:
            exts = ";".join(f"*{e}" for e in sorted(core.VIDEO_EXTS))
            flt, multi, title = f"Videos|{exts}|All files|*.*", "$true", "Add videos"
        body = (f"$d=New-Object System.Windows.Forms.OpenFileDialog;$d.Multiselect={multi};"
                f"$d.Title='{title}';$d.Filter='{flt}';"
                "if($d.ShowDialog($o) -eq 'OK'){$d.FileNames}")
    r = subprocess.run(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass",
                        "-Command", head + body], capture_output=True, creationflags=NO_WINDOW)
    out = r.stdout.decode("utf-8", "replace").lstrip("﻿")
    return [l.strip() for l in out.splitlines() if l.strip()]


LUT_EXTS = {".cube", ".3dl"}


def places() -> list[dict]:
    home = Path.home()
    out = []
    for label, p in (("Videos", home / "Videos"), ("Captures", home / "Videos" / "Captures"),
                     ("Desktop", home / "Desktop"), ("Downloads", home / "Downloads"),
                     ("Home", home)):
        if p.is_dir():
            out.append({"label": label, "path": str(p)})
    if os.name == "nt":
        import string
        for letter in string.ascii_uppercase:
            root = f"{letter}:\\"
            if os.path.exists(root):
                out.append({"label": f"Drive {letter}:", "path": root})
    else:
        out.append({"label": "/", "path": "/"})
    return out


def list_dir(path: str, kind: str) -> dict:
    """Folder listing for the in-page file browser."""
    path = (path or "").strip().strip('"')
    if not path:
        path = str(Path.home() / "Videos") if (Path.home() / "Videos").is_dir() else str(Path.home())
    p = Path(path).expanduser()
    if p.is_file():
        p = p.parent
    if not p.is_dir():
        raise core.ToolError(f"Folder not found: {path}")
    exts = core.VIDEO_EXTS if kind == "videos" else LUT_EXTS if kind == "lut" else set()
    dirs, files = [], []
    try:
        entries = list(os.scandir(p))
    except PermissionError:
        raise core.ToolError(f"No permission to open {p}") from None
    for e in entries:
        name = e.name
        if name.startswith((".", "$")) or name in ("System Volume Information",):
            continue
        try:
            if e.is_dir():
                dirs.append(name)
            elif exts and Path(name).suffix.lower() in exts:
                files.append({"name": name, "size": e.stat().st_size})
        except OSError:
            continue
    dirs.sort(key=str.lower)
    files.sort(key=lambda f: f["name"].lower())
    parent = str(p.parent) if p.parent != p else ""
    return {"path": str(p), "parent": parent, "sep": os.sep, "dirs": dirs, "files": files,
            "places": places()}


def reveal(path: Path, select: bool) -> None:
    if os.name == "nt":
        if select:
            subprocess.Popen(["explorer", f"/select,{path}"])
        else:
            os.startfile(str(path))  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", str(path.parent if select else path)])


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #

def make_handler(studio: Studio, port: int):
    html_path = HERE / "studio.html"
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _send(self, code: int, body: bytes, ctype: str, cache: bool = False):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=3600" if cache else "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj).encode(), "application/json")

        def _host_ok(self) -> bool:
            return self.headers.get("Host", "") in allowed_hosts

        def do_GET(self):
            if not self._host_ok():
                return self._send(403, b"forbidden", "text/plain")
            url = urllib.parse.urlparse(self.path)
            q = urllib.parse.parse_qs(url.query)
            try:
                if url.path == "/":
                    return self._send(200, html_path.read_bytes(), "text/html; charset=utf-8")
                if url.path == "/api/state":
                    return self._json(studio.state())
                if url.path == "/api/schema":
                    return self._json(studio.schema_for_ui())
                if url.path == "/api/settings":
                    return self._json(studio.store)
                if url.path.startswith("/img/"):
                    name = Path(url.path[5:]).name
                    p = studio.cache / name
                    if not p.is_file():
                        return self._send(404, b"", "text/plain")
                    ctype = "image/png" if p.suffix == ".png" else "image/jpeg"
                    return self._send(200, p.read_bytes(), ctype, cache=True)
                if url.path == "/api/thumb":
                    p = studio.thumb(q.get("id", [""])[0])
                    return self._send(200, p.read_bytes(), "image/jpeg", cache=True)
                return self._send(404, b"not found", "text/plain")
            except Exception as e:  # noqa: BLE001
                return self._json({"error": str(e)}, 500)

        def do_POST(self):
            if not self._host_ok() or self.headers.get("X-Studio") != "1":
                return self._send(403, b"forbidden", "text/plain")
            n = int(self.headers.get("Content-Length", 0) or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._json({"error": "bad json"}, 400)
            path = urllib.parse.urlparse(self.path).path
            try:
                return self._json(self._post(path, body) or {"ok": True})
            except core.ToolError as e:
                return self._json({"error": str(e)}, 400)
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                return self._json({"error": f"{e.__class__.__name__}: {e}"}, 500)

        def _post(self, path: str, b: dict):
            st = studio
            if path == "/api/ls":
                return list_dir(b.get("path", ""), b.get("kind", "videos"))
            if path == "/api/pick":
                return {"paths": ps_dialog(b.get("kind", "files"))}
            if path == "/api/add":
                ids = st.add_paths([p.strip().strip('"') for p in b.get("paths", []) if p.strip()])
                return {"added": ids}
            if path == "/api/remove":
                with st.lock:
                    st.jobs = [j for j in st.jobs if j.id != b.get("id") or j.status == "running"]
                return None
            if path == "/api/clear_done":
                with st.lock:
                    st.jobs = [j for j in st.jobs if j.status not in ("done",) and not
                               (j.test and j.status in ("failed", "cancelled"))]
                return None
            if path == "/api/trim":
                j = st.get(b.get("id"))
                if j and j.status != "running":
                    j.trim_in = max(0.0, float(b.get("in", 0)))
                    j.trim_out = max(0.0, float(b.get("out", 0)))
                    if j.trim_out and j.trim_out <= j.trim_in:
                        j.trim_out = 0.0
                    if j.status == "done":
                        j.status = "ready"
                return None
            if path == "/api/settings":
                st.store["current"] = merge(DEFAULT_SETTINGS, b.get("current", {}))
                if "presets" in b:
                    st.store["presets"] = b["presets"]
                save_store(st.store)
                return None
            if path == "/api/render":
                n = st.render(b.get("ids"), merge(DEFAULT_SETTINGS, b["settings"]))
                return {"queued": n}
            if path == "/api/test":
                return {"id": st.test_render(b["id"], float(b.get("t", 0)),
                                             merge(DEFAULT_SETTINGS, b["settings"]))}
            if path == "/api/cancel":
                st.cancel()
                return None
            if path == "/api/preview":
                return st.preview(b["id"], float(b.get("t", 0)),
                                  merge(DEFAULT_SETTINGS, b["settings"]), bool(b.get("use_output")))
            if path == "/api/preview_dlss":
                return st.dlss_preview(b["id"], float(b.get("t", 0)),
                                       merge(DEFAULT_SETTINGS, b["settings"]))
            if path == "/api/open":
                j = st.get(b.get("id"))
                target = {"output": j.output, "compare": j.compare, "source": j.src}.get(
                    b.get("what", "output")) if j else None
                if not target or not Path(target).exists():
                    raise core.ToolError("file not found")
                reveal(Path(target), bool(b.get("select")))
                return None
            if path == "/api/restart_comfy":
                if st.comfy_state in ("error", "offline"):
                    st.comfy_state = "starting"
                    threading.Thread(target=st._start_comfy, daemon=True).start()
                return None
            if path == "/api/quit":
                threading.Thread(target=lambda: (time.sleep(0.3), os._exit(0)), daemon=True).start()
                st.shutdown()
                return None
            raise core.ToolError("unknown endpoint")

    return H


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="DLSS 5 Studio - UI for reprocessing videos with DLSS 5")
    p.add_argument("--comfy-dir", help="ComfyUI portable folder (started automatically)")
    p.add_argument("--server", default="http://127.0.0.1:8188", help="ComfyUI URL")
    p.add_argument("--port", type=int, default=8765, help="port for the studio UI")
    p.add_argument("--ffmpeg", help="path to ffmpeg(.exe) or its folder")
    p.add_argument("--launch-timeout", type=float, default=300)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("files", nargs="*", help="videos to add at startup")
    a = p.parse_args(argv)
    if os.name == "nt":
        os.system("")

    print(f"DLSS 5 Studio {__version__}")
    studio = Studio(a)
    if a.files:
        studio.add_paths(a.files)
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(studio, a.port))
    except OSError:
        print(f"Port {a.port} is busy - is the studio already open? Try http://127.0.0.1:{a.port}")
        if not a.no_browser:
            webbrowser.open(f"http://127.0.0.1:{a.port}")
        return 1
    httpd.daemon_threads = True
    url = f"http://127.0.0.1:{a.port}"
    print(f"Studio running at {url}")
    print("Keep this window open while you work. Close it (or press Ctrl+C) to quit.")
    if not studio.ff.ffmpeg:
        print("  ! ffmpeg not found: previews and color grading are disabled (use --ffmpeg).")
    if not a.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        print("Shutting down ...")
        studio.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
