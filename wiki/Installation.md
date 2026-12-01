# Installation

## One-click install (recommended)

1. **Download the project.**
   - [Download the ZIP](https://github.com/janglijoshi/dlss5-studio/archive/refs/heads/main.zip), right-click it, choose **Extract All…**, and pick a short path such as `C:\DLSS5-Studio`, **or**
   - clone it: `git clone https://github.com/janglijoshi/dlss5-studio.git C:\DLSS5-Studio`
2. **Double-click `install.bat`.** It runs six steps:

   | Step | What happens |
   |---|---|
   | 1. Checking this PC | Unblocks the downloaded scripts, detects your GPU and checks free disk space |
   | 2. ComfyUI | Uses an existing ComfyUI if found. Otherwise it asks, then downloads ComfyUI portable (NVIDIA build, about 2 GB) and extracts it into the project folder. 7-Zip's official `7zr.exe` is fetched if 7-Zip isn't installed. |
   | 3. DLSS5 node pack | Downloads [ComfyUI-DLSS5-Enhancer](https://github.com/Blueforcer/ComfyUI-DLSS5-Enhancer) into `ComfyUI\custom_nodes` |
   | 4. Python packages | Installs the node pack's requirements and OpenCV into ComfyUI's own Python |
   | 5. DLSS 5 runtime | Runs the node pack's `install_runtime.py` with the DLSS 5 Visual Enhancer **v3.0** release (about 467 MB). **It shows a licence notice; read it and type `y`.** It also provides ffmpeg. |
   | 6. Saving settings | Writes `config.txt` (see [Configuration](Configuration)) |

3. **Double-click `DLSS5 Check Setup.bat`.** It should end with:
   ```
   feature 18   : verified, native fallback=False
   ```
4. **Double-click `DLSS5 Studio.bat`.** Continue with the [Quick Start](Quick-Start).

The install takes 10–30 minutes, depending on your connection. Running `install.bat` again is safe, because finished steps are skipped.

### Where to put the folder

- **Use a short path,** such as `C:\DLSS5-Studio` or `D:\Tools\DLSS5-Studio`.
- **Avoid OneDrive-synced folders** (Desktop or Documents when OneDrive backup is on), because the install is several GB.
- If ComfyUI is installed inside the project folder, the **whole folder is portable**: move it, copy it to another PC or put it on another drive, and it still works.

## Using a ComfyUI you already have

If you already have ComfyUI portable, for example `C:\ComfyUI_windows_portable`:

```bat
install.bat -ComfyDir "C:\ComfyUI_windows_portable"
```

This installs the node pack, its packages and the runtime into **that** ComfyUI and stores the path in `config.txt`. `C:\ComfyUI_windows_portable` is also detected automatically without the option.

ComfyUI must be the **portable** build (it contains `python_embeded`). Desktop-app or manual installs aren't supported by the launchers, but you can still run the tools by passing `--server` (see [Command Line](Command-Line)).

## Antivirus

The runtime contains a worker executable named `nvngx.dll`, and Windows Security sometimes blocks or quarantines it. If the installer warns about it, or the setup check fails with *"native DLSS worker … could not be started"*:

1. Open **Windows Security → Virus & threat protection → Manage settings → Exclusions → Add an exclusion → Folder**.
2. Add `…\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-DLSS5-Enhancer\runtime`.
3. Run `install.bat` again; it restores anything that's missing.

## Updating

| What | How |
|---|---|
| DLSS 5 Studio | `git pull`, or download the ZIP again and extract it over the old folder. Your `config.txt`, `data\` folder and ComfyUI are kept. |
| The DLSS5 node pack | `install.bat -Update` (keeps the runtime and its config) |
| ComfyUI | Use ComfyUI's own `update\update_comfyui.bat` |

## Uninstalling

- **Everything inside the project folder** (default install): delete the folder.
- **With an external ComfyUI:** delete the project folder, and optionally `ComfyUI\custom_nodes\ComfyUI-DLSS5-Enhancer` in that ComfyUI.

Nothing is written to the registry or outside these folders. The installer's antivirus exclusion is the only manual change; remove it in Windows Security if you added one.
