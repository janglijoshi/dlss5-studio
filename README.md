# DLSS 5 Studio

![Windows 10/11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white)
![NVIDIA RTX 30/40/50](https://img.shields.io/badge/NVIDIA-RTX%2030%20%7C%2040%20%7C%2050-76B900?logo=nvidia&logoColor=white)
![Python stdlib only](https://img.shields.io/badge/Python-stdlib%20only-3776AB?logo=python&logoColor=white)
![License MIT](https://img.shields.io/badge/license-MIT-green)

**Reprocess your recorded gameplay videos with NVIDIA DLSS 5 Neural Rendering, then color-grade and export them, all from one window.**

![DLSS 5 Studio](docs/studio.png)
<sub>The studio UI. The screenshot uses a test pattern and a simulated renderer.</sub>

📖 **[Read the full documentation in the Wiki](https://github.com/janglijoshi/dlss5-studio/wiki)**: installation, every setting, troubleshooting and FAQ.

> **Unofficial community project.** Not affiliated with or endorsed by NVIDIA. This repository contains **no NVIDIA files**: the installer downloads the DLSS 5 runtime from its upstream project, under that project's terms.

---

## Features

- **Before/after viewer.** Drag a wipe handle or view side by side, scrub to any moment, and see a live preview while you tune.
- **Real DLSS 5 on a single frame.** Check the look in seconds before rendering anything.
- **Every DLSS 5 control.** Looks (Natural, Subtle, Cinematic, Max), upscaling 1x–3x, style, intensity, local tone, local structure, skin detail, motion vectors, scene-cut sensitivity and more.
- **Color grading.**
  - One-click looks: Vivid, Warm, Cool, Teal & orange, Punchy, HDR-ish, Film fade, Bleach and Mono.
  - Exposure, contrast, brightness, gamma, highlights, shadows, whites, blacks/fade, temperature, tint, saturation, vibrance and hue.
  - Color balance for shadows, midtones and highlights.
  - Your own `.cube` LUTs, with a strength control.
- **Detail.** Sharpen, denoise, vignette and film grain.
- **Render queue.** Batch many videos with progress, fps and ETA. Set in/out points, make quick test renders, and generate before/after comparison videos.
- **Export.** H.264, HEVC, AV1 or ProRes, using NVENC GPU encoding where available.
- **Presets.** Save and reuse your whole look.
- **Portable.** One installer sets everything up inside the project folder. Move or copy the folder anywhere.
- **Command-line and drag-and-drop tools** for batch jobs without the UI.

## Requirements

### GPU

DLSS 5 Neural Rendering runs only on NVIDIA RTX GPUs from the 30 series onward.

| GPU family | DLSS 5 | Notes |
|---|---|---|
| **GeForce RTX 50 series** (5050, 5060, 5060 Ti, 5070, 5070 Ti, 5080, 5090) | ✅ Supported (official path) | Best results and speed. Has AV1 NVENC. |
| **GeForce RTX 40 series** (4060 to 4090) | ✅ Works through the community runtime | Has AV1 NVENC. |
| **GeForce RTX 30 series** (3050 to 3090 Ti) | ⚠️ Works through the community runtime, slower | No AV1 hardware encoding; choose H.264 or HEVC, or use the CPU encoder for AV1. |
| RTX 20 series, GTX, AMD, Intel | ❌ DLSS 5 refused | The studio still opens. Turn DLSS 5 off to use color grading only. |

Laptop GPUs from the same generations should behave like their desktop counterparts, but they are untested.

- **VRAM:** more VRAM helps with 1440p/4K footage and with upscaling. Start with a short test render to see what your card handles.
- **Exclusive GPU use:** close games, overlays and other GPU-heavy apps while rendering. A busy GPU can make DLSS 5 fail its "feature 18" verification.

### System

| | |
|---|---|
| OS | Windows 10 or 11, 64-bit |
| Driver | A current GeForce Game Ready or Studio driver |
| Disk | About 8 GB for the install (ComfyUI portable, about 6 GB, plus the DLSS 5 runtime, about 0.7 GB). Rendering also needs free space for a temporary high-quality intermediate when you color-grade, plus your outputs. |
| CPU / RAM | Any modern CPU. Color filters run in ffmpeg on the CPU; encoding uses NVENC on the GPU. |
| Internet | Only for the one-time install (about 2.5 GB of downloads) |

Nothing else is needed. Python, ffmpeg and 7-Zip all come with the install; you don't need Git, Python or CUDA installed separately.

### Tested configuration

| | |
|---|---|
| GPU | GeForce RTX 5060 Ti 16 GB |
| Driver | 610.88 |
| ComfyUI | 0.46.0 portable (Python 3.13) |
| DLSS 5 runtime | DLSS 5 Visual Enhancer v3.0 (DLSSNR 310.8.0) |
| Result | `feature 18 : verified, native fallback=False` |

If you run it on other hardware, please open an issue with your GPU, driver and whether the setup check passed, so this table can grow.

## Quick start

Step-by-step guide: **[Wiki → Installation](https://github.com/janglijoshi/dlss5-studio/wiki/Installation)** and **[Quick Start](https://github.com/janglijoshi/dlss5-studio/wiki/Quick-Start)**.

1. **Download this project.** Either [download the ZIP](https://github.com/janglijoshi/dlss5-studio/archive/refs/heads/main.zip) and extract it, or clone it:
   ```
   git clone https://github.com/janglijoshi/dlss5-studio.git C:\DLSS5-Studio
   ```
   Use a short path such as `C:\DLSS5-Studio`.
   Avoid folders synced by OneDrive (Desktop or Documents with backup on), because the install is several GB.
2. **Double-click `install.bat`.** It downloads and sets up ComfyUI portable, the DLSS5 node pack, its Python packages and the DLSS 5 runtime. The runtime step shows a licence notice; read it and type `y`. This takes 10–30 minutes, depending on your connection.
3. **Double-click `DLSS5 Check Setup.bat`.** It should end with `feature 18 : verified, native fallback=False`.
4. **Double-click `DLSS5 Studio.bat`.** The studio opens in your browser. Keep the black console window open while you work.

**Already have ComfyUI portable?** Run `install.bat -ComfyDir "D:\path\to\ComfyUI_windows_portable"`. It installs the node pack and runtime into your existing ComfyUI instead of downloading a new one.

**Antivirus:** The runtime contains a worker executable named `nvngx.dll`, which Windows Security sometimes blocks. If the check fails because of it, add an exclusion for `ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-DLSS5-Enhancer\runtime`.

## Using the studio

| Area | What it does |
|---|---|
| **Queue** (left) | Add videos or whole folders with the built-in file browser, or paste a path. Each video shows progress, fps and ETA. Finished videos get **Open**, **Folder** and **Compare** buttons. |
| **Viewer** (center) | Drag the wipe handle, or switch between Side by side, Original and Result. Scrub the timeline.<br>• **Preview DLSS 5 on this frame**: runs the real renderer on the current frame.<br>• **Test render N s from here**: renders a short clip with your settings.<br>• **Set in / Set out**: render only part of a video. |
| **DLSS 5** tab | Look presets and all neural rendering settings. Hover a label for help. |
| **Color** tab | Looks, light, tone, color, color balance and LUT. |
| **Detail** tab | Sharpen, denoise, vignette and grain. |
| **Output** tab | Codec, container, quality, encoder (NVENC or CPU), audio, output folder, name suffix, comparison video and test length. |

**Shortcuts:**
- **←/→** seek 1 s; hold **Shift** for 10 s.
- **I/O** set the in/out points.
- **C** cycles the compare view.
- Double-click a slider's label to reset it. A green dot means the value has been changed.

Results go to a `DLSS5` folder next to each source video, unless you choose an output folder.

### Pipeline

```
source ─► (cut in/out) ─► DLSS 5 (ComfyUI + DLSS5 node pack) ─► color grade + encode (ffmpeg/NVENC) ─► output
                                                                                    └─► optional before/after video
```

If no grade is set, the DLSS 5 file is written directly. With DLSS 5 switched off, the studio only color-grades, which is fast.

## Command-line and drag-and-drop tools

| File | Use |
|---|---|
| `DLSS5 Test Clip.bat` | Double-click and choose a video, or drag one onto it. Renders the first 240 frames plus a split comparison. |
| `DLSS5 Reprocess.bat` | Same, but renders whole videos or folders. Edit `PRESET`, `UPSCALE`, `COMPARE` and `EXTRA` at the top of the file. |
| `src\dlss5_reprocess.py` | The full CLI. Run it with ComfyUI's Python, for example:<br>`ComfyUI_windows_portable\python_embeded\python.exe src\dlss5_reprocess.py "D:\Videos" -r --preset cinematic --upscale 2x --compare side`.<br>Use `-h` to see every option. |

## Where things are found

The launchers look for ComfyUI in this order:
1. the `DLSS5_COMFY_DIR` environment variable
2. `COMFY_DIR=` in `config.txt` (see `config.example.txt`)
3. `ComfyUI_windows_portable` inside this folder
4. `C:\ComfyUI_windows_portable`

Your settings and presets are stored in `data\`, along with the ComfyUI log. Neither `data\` nor `config.txt` is tracked by git.

## What to expect

- **Recorded video is not the same as DLSS 5 in a game.** In a game, DLSS 5 gets exact motion vectors and depth from the engine. Here, motion is estimated from the footage with optical flow, so fast motion, HUD elements and scene cuts can shimmer or smear a little.
- **Record at a high bitrate.** DLSS 5 treats compression blocks as detail.
- **HDR recordings are processed as 8-bit SDR.**
- **It is slow on long or 4K files.** Use test renders to dial in the look first.
- **Faces can change noticeably.** If they do, use the Subtle look, lower Skin detail, or reduce Intensity.

## Troubleshooting

| Problem | Fix |
|---|---|
| `ComfyUI was not found` | Run `install.bat`, or set `COMFY_DIR` in `config.txt`. |
| Red banner: "The studio isn't running" | The console window was closed, or `studio.html` was opened directly. Start `DLSS5 Studio.bat`. |
| Top bar says "ComfyUI error / offline" | Hover it to see the reason, and see `data\comfyui.log`. Click **Retry** after fixing it. |
| `Feature 18 execution could not be proven` | DLSS 5 didn't really run. Update the GPU driver, close games and overlays, and run the setup check. |
| `native DLSS worker ... could not be started` | Antivirus is blocking `nvngx.dll`. See the antivirus note above. |
| Runtime download returns 404 | Upstream renamed its release. Update `$RuntimeUrl` in `scripts\install.ps1`. The node pack expects **v3.0**. |
| Port 8765 is busy | Run `DLSS5 Studio.bat --port 8770`. |
| Anything else | [Open an issue](https://github.com/janglijoshi/dlss5-studio/issues). Include your GPU, driver, the console output and `data\comfyui.log`. |

## Development

You can work on the UI and pipeline without an RTX GPU by using the mock ComfyUI server. It needs Python 3.10+ and ffmpeg on `PATH`:

```bash
python tests/mock_comfy.py                         # fake ComfyUI on 127.0.0.1:8188
python src/dlss5_studio.py                         # studio at http://127.0.0.1:8765
python src/dlss5_reprocess.py some.mp4 --test 30   # CLI against the mock
```

The mock "renders" with an ffmpeg color filter and emits the same progress, history and image endpoints as ComfyUI. The code uses only the Python standard library. The tools read the installed node pack's input schema at runtime, so they adapt to new node pack versions.

```
src/dlss5_reprocess.py   ComfyUI client, workflow builder, CLI
src/dlss5_studio.py      local web server, job queue, ffmpeg grading, previews
src/studio.html          the UI (single file, no build step)
scripts/install.ps1      installer
scripts/env.bat          finds ComfyUI for the launchers
tests/mock_comfy.py      mock ComfyUI for development
```

## Credits

- [ComfyUI](https://github.com/Comfy-Org/ComfyUI)
- [ComfyUI-DLSS5-Enhancer](https://github.com/Blueforcer/ComfyUI-DLSS5-Enhancer): the DLSS 5 nodes this project drives
- [DLSS 5 Visual Enhancer](https://github.com/Merserk/dlss5-visual-enhancer): the runtime (worker, ReShade carrier, RenoDX add-on and NVIDIA DLSS libraries)
- NVIDIA DLSS, ReShade, RenoDX, FFmpeg and 7-Zip, each under its own licence

## License

MIT for the code in this repository; see [LICENSE](LICENSE). The components downloaded by `install.bat` are not covered by it and keep their own licences.
