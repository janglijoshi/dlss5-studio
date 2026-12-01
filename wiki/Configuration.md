# Configuration

DLSS 5 Studio has almost nothing to configure: settings are made in the UI and remembered. This page covers what's stored where.

## Finding ComfyUI

The launchers (`scripts\env.bat`) and the Python tools search in this order and use the first match:

| # | Source | Example |
|---|---|---|
| 1 | `DLSS5_COMFY_DIR` environment variable | `setx DLSS5_COMFY_DIR "E:\ComfyUI_windows_portable"` |
| 2 | `COMFY_DIR=` in `config.txt` | `COMFY_DIR=D:\AI\ComfyUI_windows_portable` |
| 3 | `ComfyUI_windows_portable` inside the project folder | (default install) |
| 4 | `C:\ComfyUI_windows_portable` | |

`--comfy-dir` on the command line overrides all of them. If the path in `config.txt` no longer exists (for example, after moving folders), the launchers say so and continue with 3 and 4.

## `config.txt`

`install.bat` writes this file in the project folder. Lines starting with `#` are comments; the format is `KEY=VALUE`, without spaces around `=`.

```ini
# Written by install.bat - the launchers read COMFY_DIR from here.
COMFY_DIR=C:\ComfyUI_windows_portable
```

When ComfyUI is inside the project folder, the installer leaves `COMFY_DIR` out, so the folder stays portable. `config.example.txt` is a template. `config.txt` isn't tracked by git.

## The `data` folder

| File | Contents |
|---|---|
| `data\studio_settings.json` | The studio's current settings and your saved presets |
| `data\comfyui.log` | Output of the ComfyUI instance the tools started; check it when ComfyUI fails to start |

Delete `studio_settings.json` to reset the studio completely. `data\` isn't tracked by git.

### Sharing presets

Presets live under `"presets"` in `studio_settings.json`, as plain JSON. To share one, copy its entry into another user's file while the studio is closed.

## Ports

| Service | Port | Change with |
|---|---|---|
| Studio page | 8765 | `DLSS5 Studio.bat --port 8770` |
| ComfyUI | 8188 | `--server http://127.0.0.1:8189` (also pass `--comfy-dir` so it's started on that port) |

If ComfyUI is already running on the port (for example, one you started yourself), the tools use it and don't stop it on exit. It must have the DLSS5 nodes loaded.

## Folders created during rendering

| Folder | |
|---|---|
| `<video folder>\DLSS5\` | Outputs (unless you set an output folder) |
| `<output folder>\.dlss5_tmp\` | Temporary cut and intermediate files; removed after each job |
| `%TEMP%\dlss5studio_*` | Preview frames and thumbnails; removed when the studio quits |
