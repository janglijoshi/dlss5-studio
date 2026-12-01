"""
Mock ComfyUI for developing without an RTX GPU.

Emulates the parts of the ComfyUI API the tools use (object_info, prompt, history,
websocket progress, image upload/view) and "renders" with an ffmpeg colour filter
instead of DLSS 5. Needs ffmpeg on PATH.

    python tests/mock_comfy.py            # listens on 127.0.0.1:8188
    python src/dlss5_studio.py            # then open the studio as usual
"""
import base64, hashlib, json, subprocess, sys, tempfile, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FLOAT = lambda d, lo, hi: ["FLOAT", {"default": d, "min": lo, "max": hi}]
OBJ = {
    "DLSS5Settings": {"input": {"required": {
        "upscaling_mode": ["COMBO", {"options": ["1x (DLAA / native)", "1.5x (Quality)", "1.724x (Balanced)", "2x (Performance)", "3x (Ultra Performance)"], "default": "1x (DLAA / native)"}],
        "nr_preset": [["Default", "Preset #1", "Preset #2", "Preset #3"], {"default": "Default"}],
        "nr_style": ["COMBO", {"options": ["Default", "Natural", "Cinematic"]}],
        "nr_intensity": FLOAT(1.0, 0, 2), "local_tone_strength": FLOAT(1.0, 0, 2),
        "local_structure_strength": FLOAT(1.5, 0, 2), "skin_structure_strength": FLOAT(2.0, -1, 2),
        "automatic_mask": ["BOOLEAN", {"default": True}],
        "dlss_model_preset": [["Default", "J", "K", "L", "M"], {"default": "M"}],
        "motion": [["auto", "optical_flow", "none"], {"default": "auto"}],
        "scene_change_threshold": FLOAT(0.24, 0.01, 1), "warmup_frames": ["INT", {"default": 0, "min": 0, "max": 16}],
        "runtime_dir": ["STRING", {"default": ""}]}},
        "output": ["DLSS5_SETTINGS"], "output_node": False},
    "DLSS5EnhanceVideoFile": {"input": {"required": {
        "settings": ["DLSS5_SETTINGS", {}], "video_path": ["STRING", {"default": ""}],
        "codec": [["H.264", "HEVC", "AV1", "ProRes Proxy"], {"default": "HEVC"}],
        "container": [["MP4", "MKV", "MOV"], {"default": "MKV"}],
        "quality": [["Auto", "Good", "Best", "Max"], {"default": "Auto"}],
        "filename_prefix": ["STRING", {"default": "DLSS5"}], "output_directory": ["STRING", {"default": ""}],
        "max_frames": ["INT", {"default": 0, "min": 0, "max": 1000000}],
        "copy_audio": ["BOOLEAN", {"default": True}], "verify_neural_rendering": ["BOOLEAN", {"default": True}]}},
        "output": ["STRING", "INT"], "output_node": False},
    "DLSS5EnhanceImages": {"input": {"required": {"images": ["IMAGE", {}], "settings": ["DLSS5_SETTINGS", {}],
        "verify_neural_rendering": ["BOOLEAN", {"default": True}]}}, "output": ["IMAGE", "INT"], "output_node": False},
    "LoadImage": {"input": {"required": {"image": [["example.png"], {"image_upload": True}]}}, "output": ["IMAGE", "MASK"], "output_node": False},
    "PreviewImage": {"input": {"required": {"images": ["IMAGE", {}]}}, "output": [], "output_node": True},
    "PreviewAny": {"input": {"required": {"source": ["*", {}]}}, "output": [], "output_node": True},
}
HIST, WS, LOCK = {}, {}, threading.Lock()
LAST_PROMPT = {}


def ws_send(client_id, obj):
    s = WS.get(client_id)
    if not s:
        return
    data = json.dumps(obj).encode()
    n = len(data)
    hdr = bytes([0x81]) + (bytes([n]) if n < 126 else bytes([126]) + n.to_bytes(2, "big"))
    try:
        s.sendall(hdr + data)
    except OSError:
        WS.pop(client_id, None)


INPUT = Path(tempfile.gettempdir()) / "mock_comfy_input"; INPUT.mkdir(exist_ok=True)
TEMP = Path(tempfile.gettempdir()) / "mock_comfy_temp"; TEMP.mkdir(exist_ok=True)


def render(pid, prompt, client_id):
    if "5" in prompt:  # image preview workflow
        src = INPUT / prompt["4"]["inputs"]["image"]
        out = TEMP / f"prev_{pid[:8]}.png"
        time.sleep(1.0)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-vf", "eq=saturation=1.6:contrast=1.15,unsharp", str(out)], check=True)
        HIST[pid] = {"outputs": {"6": {"images": [{"filename": out.name, "subfolder": "", "type": "temp"}]}}, "status": {"status_str": "success", "completed": True, "messages": []}}
        return
    v = prompt["2"]["inputs"]
    src, out_dir = v["video_path"], Path(v["output_directory"])
    ext = v["container"].lower()
    out = out_dir / f"{v['filename_prefix']}_00001.{ext}"
    if "bad" in Path(src).name:
        time.sleep(0.5)
        HIST[pid] = {"outputs": {}, "status": {"status_str": "error", "completed": False, "messages": [
            ["execution_start", {}], ["execution_error", {"node_type": "DLSS5EnhanceVideoFile",
             "exception_message": "Feature 18 execution could not be proven in ReShade.log", "traceback": ["File x", "RuntimeError: no proof"]}]]}}
        return
    total = v["max_frames"] or 60
    for i in range(0, total + 1, max(1, total // 6)):
        ws_send(client_id, {"type": "progress", "data": {"value": i, "max": total, "prompt_id": pid, "node": "2"}})
        time.sleep(0.4)
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-vf", "eq=saturation=1.6:contrast=1.15"]
    if v["max_frames"]:
        cmd += ["-frames:v", str(v["max_frames"])]
    cmd += ["-c:v", "libx264", "-preset", "veryfast"] + (["-c:a", "copy"] if v["copy_audio"] else ["-an"]) + [str(out)]
    subprocess.run(cmd, check=True)
    HIST[pid] = {"outputs": {"3": {"text": [str(out)]}}, "status": {"status_str": "success", "completed": True, "messages": []}}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        p = self.path
        if p.startswith("/ws"):
            cid = p.split("clientId=")[-1]
            key = self.headers["Sec-WebSocket-Key"]
            acc = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
            self.wfile.write(f"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {acc}\r\n\r\n".encode())
            self.wfile.flush()
            WS[cid] = self.connection
            ws_send(cid, {"type": "status", "data": {"sid": cid}})
            while cid in WS:
                time.sleep(0.5)
            return
        if p == "/system_stats":
            return self._json({"system": {"comfyui_version": "mock", "python_version": "3.12.10 (main)"},
                               "devices": [{"name": "cuda:0 NVIDIA GeForce RTX (mock) : cudaMallocAsync", "type": "cuda", "vram_total": 16 * 2**30}]})
        if p == "/object_info":
            return self._json(OBJ)
        if p.startswith("/view?"):
            import urllib.parse as up
            q = up.parse_qs(p.split("?", 1)[1])
            data = (TEMP / q["filename"][0]).read_bytes()
            self.send_response(200); self.send_header("Content-Type", "image/png"); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data); return
        if p.startswith("/object_info/"):
            cls = p.split("/")[-1]
            return self._json({cls: OBJ[cls]} if cls in OBJ else {})
        if p.startswith("/history/"):
            pid = p.split("/")[-1]
            return self._json({pid: HIST[pid]} if pid in HIST else {})
        self._json({}, 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        if self.path == "/upload/image":
            import re as _re
            m = _re.search(rb'filename="([^"]+)"\r\nContent-Type: [^\r]+\r\n\r\n', raw)
            start = m.end(); bnd = raw[2:raw.index(b"\r\n")]
            end = raw.index(b"\r\n--" + bnd, start)
            name = m.group(1).decode(); (INPUT / name).write_bytes(raw[start:end])
            return self._json({"name": name, "subfolder": "", "type": "input"})
        body = json.loads(raw or b"{}")
        if self.path == "/prompt":
            prompt = body["prompt"]
            LAST_PROMPT.clear(); LAST_PROMPT.update(prompt)
            errs = {}
            for nid, node in prompt.items():
                if node["class_type"] == "LoadImage":
                    continue
                spec = OBJ[node["class_type"]]["input"]["required"]
                for name, s in spec.items():
                    val = node["inputs"].get(name)
                    if val is None:
                        errs.setdefault(nid, {"class_type": node["class_type"], "errors": []})["errors"].append({"message": "Required input is missing", "details": name})
                    else:
                        opts = s[0] if isinstance(s[0], list) else (s[1].get("options") if s[0] == "COMBO" else None)
                        if opts and val not in opts:
                            errs.setdefault(nid, {"class_type": node["class_type"], "errors": []})["errors"].append({"message": "Value not in list", "details": f"{name}: '{val}'"})
            if not any(OBJ[n["class_type"]]["output_node"] for n in prompt.values()):
                return self._json({"error": {"message": "Prompt has no outputs", "details": ""}, "node_errors": {}}, 400)
            if errs:
                return self._json({"error": {"message": "Prompt outputs failed validation", "details": ""}, "node_errors": errs}, 400)
            pid = str(uuid.uuid4())
            threading.Thread(target=render, args=(pid, prompt, body.get("client_id")), daemon=True).start()
            return self._json({"prompt_id": pid, "number": 1, "node_errors": {}})
        return self._json({})


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8188
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
