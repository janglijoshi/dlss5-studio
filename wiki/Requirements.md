# Requirements

## GPU

DLSS 5 Neural Rendering needs an **NVIDIA GeForce RTX 30-series or newer** GPU.

| GPU family | DLSS 5 | Hardware video encoding (NVENC) | Notes |
|---|---|---|---|
| **RTX 50 series**<br>5050, 5060, 5060 Ti, 5070, 5070 Ti, 5080, 5090 | ✅ Official path | H.264, HEVC, AV1 | Best speed and quality |
| **RTX 40 series**<br>4060 – 4090 | ✅ Community runtime | H.264, HEVC, AV1 | |
| **RTX 30 series**<br>3050 – 3090 Ti | ⚠️ Community runtime, slower | H.264, HEVC | No AV1 hardware encoding; choose H.264 or HEVC, or use the CPU encoder for AV1 |
| RTX 20 series and GTX | ❌ Refused by the runtime | – | The studio opens; color grading only |
| AMD / Intel GPUs | ❌ | – | The studio opens; color grading only (CPU encoding) |

**Laptop GPUs** from the supported generations should behave like their desktop counterparts, but they are untested. Plug in the charger and use the "High performance" power mode.

### VRAM

More VRAM helps with 1440p/4K footage and with upscaling (1.5x–3x). There is no hard minimum documented upstream. Start with a short [test render](Output-and-Export#test-renders) and step up resolution or upscaling from there.

### Keep the GPU free while rendering

Close games, overlays (including the NVIDIA overlay recording, Discord and Steam overlays), and other GPU-heavy apps. A busy GPU can make the node pack's "feature 18" verification fail.

## System

| | |
|---|---|
| **OS** | Windows 10 or 11, 64-bit |
| **Driver** | A current GeForce Game Ready or Studio driver |
| **Disk** | About **8 GB** for the install: ComfyUI portable (about 6 GB) plus the DLSS 5 runtime (about 0.7 GB). Rendering also needs free space for outputs and, when grading, a temporary high-quality intermediate file roughly as large as the output or larger. |
| **CPU / RAM** | Any modern CPU. ffmpeg's color filters run on the CPU; encoding runs on the GPU (NVENC). |
| **Internet** | Only for the one-time install (about 2.5 GB of downloads) |

You don't need Python, Git, CUDA, ffmpeg or 7-Zip installed. The installer brings everything.

## Tested configuration

| | |
|---|---|
| GPU | GeForce RTX 5060 Ti 16 GB |
| Driver | 610.88 |
| ComfyUI | 0.46.0 portable (Python 3.13) |
| DLSS 5 runtime | DLSS 5 Visual Enhancer v3.0 (DLSSNR 310.8.0) |
| Setup check | `feature 18 : verified, native fallback=False` ✅ |

**Tested on other hardware?** [Open an issue](https://github.com/janglijoshi/dlss5-studio/issues) with your GPU, driver and the result of `DLSS5 Check Setup.bat`, so this table can grow.
