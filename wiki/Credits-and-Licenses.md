# Credits and Licenses

DLSS 5 Studio is glue and UI around other people's work:

| Project | Role | Licence |
|---|---|---|
| [ComfyUI](https://github.com/Comfy-Org/ComfyUI) | Node-graph engine that hosts the DLSS5 nodes | GPL-3.0 |
| [ComfyUI-DLSS5-Enhancer](https://github.com/Blueforcer/ComfyUI-DLSS5-Enhancer) | The DLSS 5 nodes: video and image enhancement, optical-flow motion vectors, verification | see repository |
| [DLSS 5 Visual Enhancer](https://github.com/Merserk/dlss5-visual-enhancer) | Runtime: standalone D3D12 worker and packaged components | see repository |
| NVIDIA DLSS (`nvngx_dlss.dll`, `nvngx_dlssnr.dll`) | Super Resolution and Neural Rendering | NVIDIA proprietary terms |
| ReShade (`dxgi.dll`) | Carrier for the add-on | BSD-3-Clause |
| RenoDX DLSS 5 add-on | Neural rendering integration | its own distribution terms |
| [FFmpeg](https://ffmpeg.org) | Decoding, grading, encoding | LGPL/GPL (depending on the build) |
| [7-Zip](https://www.7-zip.org) (`7zr.exe`) | Extracting ComfyUI portable | LGPL |

## This repository

The code in this repository is released under the [MIT License](https://github.com/janglijoshi/dlss5-studio/blob/main/LICENSE).

The repository **does not contain or redistribute** any of the components above. `install.bat` downloads them from their official upstream locations, and the DLSS 5 runtime installer shows their licence notice before anything is installed. Install only components you are authorised to use, under the terms of their licences.

## Trademarks

NVIDIA, GeForce, RTX and DLSS are trademarks of NVIDIA Corporation. This project is not affiliated with, endorsed by or sponsored by NVIDIA.
