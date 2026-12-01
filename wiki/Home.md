# DLSS 5 Studio Wiki

![DLSS 5 Studio](https://raw.githubusercontent.com/janglijoshi/dlss5-studio/main/docs/studio.png)

**DLSS 5 Studio** reprocesses recorded gameplay videos with NVIDIA DLSS 5 Neural Rendering, then lets you color-grade, finish and export them. Everything runs locally on your PC.

> Unofficial community project, not affiliated with NVIDIA. The repository contains no NVIDIA files; `install.bat` downloads the runtime from its upstream project.

## Start here

| | |
|---|---|
| 🖥️ [Requirements](Requirements) | Supported GPUs, drivers, disk space, tested hardware |
| 📦 [Installation](Installation) | One-click install, using an existing ComfyUI, updating, uninstalling |
| 🚀 [Quick Start](Quick-Start) | Your first render in about 5 minutes |
| 🎛️ [Studio Guide](Studio-Guide) | Every part of the interface, plus keyboard shortcuts |

## Reference

| | |
|---|---|
| 🧠 [DLSS 5 Settings](DLSS-5-Settings) | Every neural-rendering control, its range, default and effect |
| 🎨 [Color Grading](Color-Grading) | Looks, light, tone, color balance, LUTs, detail effects |
| 📤 [Output and Export](Output-and-Export) | Codecs, quality, NVENC, file names, trims, test renders, comparisons |
| ⌨️ [Command Line](Command-Line) | `dlss5_reprocess.py`, the studio's options and the `.bat` launchers |
| ⚙️ [Configuration](Configuration) | `config.txt`, environment variables, presets, the `data` folder, ports |
| 🔬 [How It Works](How-It-Works) | Architecture, pipeline, ComfyUI workflow, previews, security |

## Help

| | |
|---|---|
| 💡 [Tips for Best Results](Tips-for-Best-Results) | Recording settings and choosing a look |
| 🩺 [Troubleshooting](Troubleshooting) | Error messages and fixes |
| ❓ [FAQ](FAQ) | Common questions |
| 🛠️ [Development](Development) | Hacking on the code without an RTX GPU, API, contributing |
| 📜 [Credits and Licenses](Credits-and-Licenses) | The projects this builds on |
| 🗒️ [Changelog](Changelog) | Version history |

## In one picture

```
recorded video ─► (cut in/out) ─► DLSS 5 neural rendering ─► color grade + encode ─► your video
                                   ComfyUI + DLSS5 node pack   ffmpeg + NVENC            + before/after
```
