# Troubleshooting

**First steps for any problem:**
1. Run **`DLSS5 Check Setup.bat`**. It should end with `feature 18 : verified, native fallback=False`.
2. Look at `data\comfyui.log` if ComfyUI is involved.
3. Still stuck? [Open an issue](https://github.com/janglijoshi/dlss5-studio/issues) with your GPU, driver, the console output and the log.

## Installation

| Problem | Fix |
|---|---|
| `install.bat` window closes instantly | Right-click the downloaded ZIP → **Properties** → tick **Unblock** → OK, then extract again. Or run it from a terminal to see the message. |
| *Download failed* | Check your internet connection, firewall or proxy, then run `install.bat` again. Finished steps are skipped. |
| Runtime download: *HTTP Error 404* | Upstream renamed its release. Update `$RuntimeUrl` in `scripts\install.ps1`. The node pack expects **v3.0**. |
| *Extracting ComfyUI failed* | Delete the `downloads` folder and run `install.bat` again. Check free disk space. |
| *pip could not install …* | Usually a network hiccup; run `install.bat` again. Behind a proxy, set `HTTPS_PROXY` first. |
| *runtime\nvngx.dll is missing* | Antivirus removed it. Add the exclusion ([Installation → Antivirus](Installation#antivirus)) and run `install.bat` again. |
| `ComfyUI was not found` (launchers) | Run `install.bat`, or set `COMFY_DIR=` in `config.txt` ([Configuration](Configuration)) |
| *python_embeded was not found* | `COMFY_DIR` points at the wrong folder. It must be the folder that **contains** `python_embeded`. |

## Setup check / DLSS 5

| Message | Fix |
|---|---|
| `The DLSS5 nodes are not loaded` | The node pack is missing or failed to import. Run `install.bat`, and check `data\comfyui.log` for an import error, usually a missing Python package. |
| `No DLSS 5 runtime was found` | Run `install.bat` (step 5), or set **Runtime folder** under DLSS 5 → Advanced |
| `native DLSS worker … could not be started` | Antivirus is blocking `nvngx.dll`; add the exclusion |
| `Feature 18 execution could not be proven` | DLSS 5 didn't really run: (1) update the GeForce driver, (2) close games, overlays and screen recorders, (3) reboot, (4) run the check again |
| `RTX 20 and older are refused` / unsupported GPU | DLSS 5 needs RTX 30 or newer ([Requirements](Requirements)). Turn DLSS 5 off to use color grading only. |
| *ComfyUI exited during startup* | Read the log lines shown. A common cause is another program using port 8188. |
| *ComfyUI did not come up within 300 s* | Slow first start or a slow disk. Try again, or raise `--launch-timeout`. |

## Studio

| Problem | Fix |
|---|---|
| Buttons do nothing and a **red banner** appears | The studio's console window was closed, or `studio.html` was opened directly as a file. Start `DLSS5 Studio.bat`. |
| Most buttons are greyed out | Add a video first. **Preview DLSS 5 on this frame** also needs "DLSS 5 ready" and no render running. |
| Page doesn't open | Open `http://127.0.0.1:8765` yourself. If the port is in use: `DLSS5 Studio.bat --port 8770`. |
| Top bar: **ComfyUI error / offline** | Hover the pill for the reason, fix it, click **Retry**. |
| Preview error *"could not read a frame"* | The file is damaged or uses an unusual codec. Remux it with OBS (File → Remux Recordings), or try another file. |
| A grade control does nothing | Your ffmpeg lacks that filter. Hover the ffmpeg pill to see which filters are missing. |
| *A render is running - frame previews are available when it finishes* | DLSS frame previews share the GPU worker; wait for the queue to finish |
| Grade changes don't show | Turn off **Show rendered file**. Changing a setting normally does this automatically. |

## Rendering

| Problem | Fix |
|---|---|
| Very slow | Expected for long or 4K files. Use 1x for footage that's already high-res, close other GPU apps, and use test renders while tuning. |
| Flicker or shimmer | Make sure **Motion vectors** is `auto`. Try Warm-up 4–8. Record at a higher bitrate. |
| Ghosting after camera cuts | Lower **Scene cut** to about 0.12–0.18 |
| Faces change too much | Use the **Subtle** look, lower Skin detail, lower Intensity ([DLSS 5 Settings](DLSS-5-Settings#recipes)) |
| NVENC fails and it falls back to CPU (slow) | Update the driver, and check that no other app is using all NVENC sessions (OBS, the NVIDIA overlay) |
| AV1 is slow on RTX 30 | RTX 30 has no AV1 encoder; use HEVC |
| Missing second audio track | Only the first audio track is kept ([Output → Audio](Output-and-Export#audio)) |
| *DLSS 5 finished but its output file was not found* | Antivirus or OneDrive moved the file; check the output folder, and avoid OneDrive-synced folders |
