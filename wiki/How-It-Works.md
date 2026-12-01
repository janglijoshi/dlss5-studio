# How It Works

## Components

```
┌──────────────────────── your PC ─────────────────────────────────────────────────────┐
│                                                                                       │
│  Browser ──HTTP──► dlss5_studio.py (127.0.0.1:8765)                                   │
│  studio.html        • job queue, previews, file browser                               │
│                     • runs ffmpeg for cutting, grading, encoding, comparisons         │
│                     │                                                                 │
│                     └──HTTP + WebSocket──► ComfyUI (127.0.0.1:8188, started headless) │
│                                             └─ ComfyUI-DLSS5-Enhancer nodes           │
│                                                 └─ native worker (nvngx.dll)          │
│                                                     └─ D3D12 + NVIDIA DLSS runtime    │
│                                                        (DLSS SR + Neural Rendering)   │
└───────────────────────────────────────────────────────────────────────────────────────┘
```

| Part | Role |
|---|---|
| **studio.html** | The UI: one HTML file, no frameworks |
| **dlss5_studio.py** | Local web server and job runner (Python standard library only) |
| **dlss5_reprocess.py** | ComfyUI client and workflow builder, also usable as a CLI |
| **ComfyUI** | Node-graph engine that hosts the DLSS5 nodes. Started in the background, never shown. |
| **ComfyUI-DLSS5-Enhancer** | Nodes that feed frames and estimated motion vectors into DLSS 5 |
| **DLSS 5 Visual Enhancer runtime** | Native D3D12 worker plus ReShade/RenoDX carrier and NVIDIA's DLSS libraries, where neural rendering actually runs (NGX feature 18) |
| **ffmpeg** | Decoding, cutting, color grading, NVENC encoding and comparison videos |

## Why recorded video works at all

In a game, DLSS gets a rendered frame plus **engine motion vectors** (and more) every frame. A video file has only pixels. The node pack fills the gap:

1. Decode each frame.
2. Estimate **motion vectors** between frames with dense optical flow (`motion = auto / optical_flow`).
3. Detect **scene cuts** and reset temporal history there (`scene_change_threshold`).
4. Feed the frame and motion into DLSS (DLAA or super resolution), then **neural rendering** (feature 18).
5. Prove that feature 18 really executed (`verify_neural_rendering`), then encode.

Estimated motion is good, but not as exact as engine data. That's why fast motion, HUDs and cuts can show artefacts that in-game DLSS 5 wouldn't.

## The render pipeline (one job)

```
source.mp4
  │ 1. cut        (only with in/out or test renders)  ffmpeg → .dlss5_tmp\<id>_cut.mkv
  ▼
  │ 2. DLSS 5     ComfyUI workflow:
  │                 [DLSS5 Settings] ──settings──► [DLSS5 Enhance Video File] ──► [Preview Any]
  │               no grade → writes the final file directly
  │               grade    → writes a near-lossless HEVC/MKV intermediate
  ▼
  │ 3. grade      ffmpeg filter graph (LUT → … → grain) + NVENC/CPU encoder
  ▼
  │ 4. compare    ffmpeg split-wipe or side-by-side video (optional)
  ▼
DLSS5\source_DLSS5.mp4
```

- **Progress** comes over ComfyUI's WebSocket (frame x/y). Completion is detected by polling `/history`.
- **Cancelling** sends ComfyUI an interrupt and kills any running ffmpeg.
- **Caching is avoided:** each job uses a unique file prefix, so ComfyUI never answers from its cache with an old result.

## The workflow is built from the installed node pack

At startup, the tools read `/object_info` from ComfyUI: every input of the DLSS5 nodes, with its type, range, options and default. Workflows are built from that schema:
- **Unknown inputs** in newer node pack versions get their defaults automatically.
- **Your values** are matched against the real option lists, so `2x` becomes `2x (Performance)`.
- **The DLSS 5 tab** in the studio is generated from the same schema.

## Previews

| Preview | How |
|---|---|
| Original | ffmpeg extracts the frame at the timeline position, cached as PNG |
| Grade | ffmpeg applies the same filter graph used for the final encode to that frame, scaled to at most 1600 px |
| DLSS 5 frame | The frame is uploaded to ComfyUI and run through `LoadImage → DLSS5 Enhance Images → PreviewImage`. The result is cached per (frame, DLSS settings). |
| Rendered file | A frame from the finished output at the matching time |

A single frame has no temporal history, so the DLSS frame preview is close to, but not identical to, the video result.

## Security

- The studio listens on **127.0.0.1 only**, so it is not reachable from your network.
- **Requests from other sites are rejected.** Requests must carry the right `Host` header, and every action needs a custom header that browsers won't send cross-site. A web page you visit can't drive the studio.
- **"Open" is limited.** It can only open files belonging to a job in the queue.
- **Nothing is uploaded anywhere.** Rendering is 100 % local.
