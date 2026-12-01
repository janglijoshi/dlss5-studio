# Command Line

## Launchers (`.bat` files)

| File | What it does |
|---|---|
| `install.bat` | Installs or repairs everything ([Installation](Installation)). Options: `-ComfyDir "<path>"`, `-Update`. |
| `DLSS5 Studio.bat` | Opens the studio. Extra arguments go to `dlss5_studio.py`, for example `DLSS5 Studio.bat --port 8770`. |
| `DLSS5 Check Setup.bat` | Lists the node options, then runs the DLSS 5 selftest on 5 synthetic frames |
| `DLSS5 Test Clip.bat` | Double-click to choose a video, or drag one onto it. Renders the first 240 frames, plus a split comparison. |
| `DLSS5 Reprocess.bat` | Double-click, or drag videos or folders onto it. Renders whole files. Edit `PRESET`, `UPSCALE`, `COMPARE` and `EXTRA` at the top of the file. |

All launchers find ComfyUI's Python through `scripts\env.bat` (see [Configuration](Configuration)).

## Running the Python tools yourself

Use ComfyUI's bundled Python:

```bat
set PY=C:\DLSS5-Studio\ComfyUI_windows_portable\python_embeded\python.exe
%PY% src\dlss5_reprocess.py --help
```

Both tools use only the Python standard library.

## `dlss5_reprocess.py`: batch CLI

```
dlss5_reprocess.py [inputs ...] [options]
```

**inputs:** video files, folders or wildcards (`D:\Videos\*.mp4`). With no inputs on Windows, a file-picker window opens.

### Files

| Option | Meaning |
|---|---|
| `-r`, `--recursive` | Search folders recursively |
| `-o DIR`, `--out DIR` | One output folder for everything (default: a `DLSS5` folder next to each input) |
| `--suffix TEXT` | Added to output names (default `_DLSS5`) |
| `--overwrite` | Re-render even if an output already exists (otherwise it's skipped) |
| `--pick` | Choose files in a window |

### ComfyUI

| Option | Meaning |
|---|---|
| `--server URL` | ComfyUI address (default `http://127.0.0.1:8188`). If ComfyUI is already running there, it is used. |
| `--comfy-dir DIR` | ComfyUI portable folder; started headless if it isn't running. Auto-detected if omitted. |
| `--keep-comfy` | Leave a ComfyUI started by the tool running afterwards |
| `--launch-timeout SEC` | How long to wait for ComfyUI to start (default 300) |

### Look ([DLSS 5 Settings](DLSS-5-Settings))

| Option | Node input | Values |
|---|---|---|
| `--preset` | – | `natural` (default), `subtle`, `cinematic`, `max`, `balanced` |
| `--upscale` | `upscaling_mode` | `1x`, `1.5x`, `1.724x`, `2x`, `3x` (`2` also works) |
| `--style` | `nr_style` | `Default`, `Natural`, `Cinematic` |
| `--intensity` | `nr_intensity` | 0–1 |
| `--tone` | `local_tone_strength` | 0–2 |
| `--structure` | `local_structure_strength` | 0–2 |
| `--skin` | `skin_structure_strength` | −1 to 2 (turns the mask on automatically) |
| `--mask` | `automatic_mask` | `on`, `off` |
| `--model` | `dlss_model_preset` | `Default`, `J`, `K`, `L`, `M` |
| `--nr-preset` | `nr_preset` | `Default`, `Preset #1` … `#3` |
| `--motion` | `motion` | `auto`, `optical_flow`, `none` |
| `--scene-threshold` | `scene_change_threshold` | 0.01–1 |
| `--warmup` | `warmup_frames` | 0–16 |
| `--runtime-dir` | `runtime_dir` | Path to the runtime |
| `--set NAME=VALUE` | any | Set any DLSS5 Settings input by its exact name (repeatable) |

Option values are matched against the installed node pack: case doesn't matter, and unique prefixes work (`--style cin`). If a value is wrong, the valid choices are listed.

### Output

| Option | Meaning |
|---|---|
| `--codec` | `H.264`, `HEVC`, `AV1`, `ProRes Proxy` (node default HEVC) |
| `--container` | `MP4`, `MKV`, `MOV` (node default MKV) |
| `--quality` | `Auto`, `Good`, `Best`, `Max` |
| `--test N` | Render only the first N frames |
| `--no-audio` | Don't copy audio |
| `--no-verify` | Skip the proof that DLSS 5 ran (not recommended) |
| `--video-set NAME=VALUE` | Set any DLSS5 Enhance Video File input by name |
| `--compare split\|side\|none` | Also write a before/after video |
| `--ffmpeg PATH` | ffmpeg(.exe) or its folder (default: PATH, then the copy bundled with the runtime) |

The CLI doesn't color-grade; grading is a studio feature.

### Diagnostics

| Option | Meaning |
|---|---|
| `--check` | Show ComfyUI version, GPU and every node option with its range, then exit |
| `--selftest` | Run the node pack's DLSS 5 selftest (5 synthetic frames), then exit |
| `--dry-run` | Print the ComfyUI workflow JSON for each file without rendering |
| `--version` | Print the version |

### Examples

```bat
:: one file, defaults
%PY% src\dlss5_reprocess.py "D:\Videos\boss.mp4"

:: a whole folder tree, cinematic, 2x upscale, side-by-side comparisons
%PY% src\dlss5_reprocess.py "D:\Videos" -r --preset cinematic --upscale 2x --compare side

:: gentle on faces, AV1 in MKV, everything into one folder
%PY% src\dlss5_reprocess.py "D:\Videos\*.mp4" --preset subtle --skin 0.5 --codec AV1 --container MKV -o E:\Out

:: 10-second preview of a 60 fps clip
%PY% src\dlss5_reprocess.py clip.mp4 --test 600 --compare split --overwrite
```

Exit code: `0` when everything succeeded or was skipped, `1` on any failure, `2` with no inputs, and `130` when interrupted with Ctrl+C. Ctrl+C cancels the running render in ComfyUI.

## `dlss5_studio.py`: the studio

| Option | Default | Meaning |
|---|---|---|
| `files …` | | Videos to add to the queue at startup |
| `--comfy-dir DIR` | auto | ComfyUI portable folder |
| `--server URL` | `http://127.0.0.1:8188` | ComfyUI address |
| `--port N` | `8765` | Port for the studio page |
| `--ffmpeg PATH` | auto | ffmpeg(.exe) or its folder |
| `--launch-timeout SEC` | 300 | ComfyUI startup timeout |
| `--no-browser` | | Don't open the browser automatically |
