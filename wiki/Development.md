# Development

You can work on the studio and pipeline **without an RTX GPU or Windows** by using the mock ComfyUI server.

## Setup

Requirements: Python 3.10+ and ffmpeg on `PATH`. There are no pip packages; everything uses the standard library.

```bash
git clone https://github.com/janglijoshi/dlss5-studio.git
cd dlss5-studio
python tests/mock_comfy.py          # fake ComfyUI on 127.0.0.1:8188
python src/dlss5_studio.py          # studio on http://127.0.0.1:8765
```

The mock emulates the parts of the ComfyUI API the tools use:
- `/object_info` with the real DLSS5 node schemas
- `/prompt` and `/history`
- WebSocket progress
- `/upload/image` and `/view`

It "renders" by applying an ffmpeg color filter instead of DLSS 5. It reports a fake GPU named *RTX (mock)*.

CLI against the mock:

```bash
python src/dlss5_reprocess.py some.mp4 --test 30 --compare split
python src/dlss5_reprocess.py --check
python src/dlss5_reprocess.py some.mp4 --dry-run    # print the workflow JSON
```

## Code layout

```
src/dlss5_reprocess.py   ComfyUI client (HTTP + minimal WebSocket), schema handling,
                         workflow builder, ComfyUI launcher, ffmpeg comparisons, CLI
src/dlss5_studio.py      web server, job queue/worker, ffmpeg wrapper (FF),
                         grade_graph(), encoder selection, previews, file browser API
src/studio.html          the whole UI (vanilla JS + CSS, no build step)
scripts/install.ps1      installer (Windows PowerShell 5.1 compatible)
scripts/env.bat          ComfyUI discovery for the launchers
tests/mock_comfy.py      mock ComfyUI
```

## Studio HTTP API

All endpoints are on `127.0.0.1:<port>`. POST endpoints take and return JSON and require the header `X-Studio: 1`.

| Method / path | Body | Returns |
|---|---|---|
| `GET /api/state` | | ComfyUI status, ffmpeg/NVENC info, all jobs |
| `GET /api/schema` | | DLSS5 Settings fields (type, range, options, default), video node options, look presets |
| `GET /api/settings` | | `{current, presets}` |
| `GET /api/thumb?id=` | | Thumbnail JPEG |
| `GET /img/<name>` | | A cached preview image |
| `POST /api/ls` | `{path, kind}` | Folder listing for the file browser (`kind`: `videos` or `lut`) |
| `POST /api/add` | `{paths: [...]}` | `{added: [ids]}` |
| `POST /api/remove` | `{id}` | |
| `POST /api/clear_done` | `{}` | |
| `POST /api/trim` | `{id, in, out}` | |
| `POST /api/settings` | `{current, presets?}` | Saves to `data\studio_settings.json` |
| `POST /api/render` | `{ids: [...] or null, settings}` | `{queued: n}` |
| `POST /api/test` | `{id, t, settings}` | `{id}` of the test job |
| `POST /api/cancel` | `{}` | |
| `POST /api/preview` | `{id, t, settings, use_output}` | `{original, result, kind, dlss_cached}` |
| `POST /api/preview_dlss` | `{id, t, settings}` | Same as preview, after running DLSS 5 on the frame |
| `POST /api/open` | `{id, what: output\|compare\|source, select}` | Opens the file, or shows it in Explorer |
| `POST /api/restart_comfy` | `{}` | Retries ComfyUI startup |
| `POST /api/quit` | `{}` | Stops the studio and ComfyUI |

## Adding a color control

1. **`src/dlss5_studio.py`**: add the key with its neutral value to `DEFAULT_GRADE`, and add the ffmpeg filter in `grade_graph()` at the right point of the chain.
2. **`src/studio.html`**: add the same key to `GRADE_DEF`, and add a `slider(...)` call in `buildColor()` or `buildDetail()`.
3. Check the preview, then a test render, against the mock.

## Guidelines

- **Standard library only.** The tools must run on ComfyUI's embedded Python, without pip.
- **Don't hard-code node options.** Read them from the schema (`core.parse_spec`, `build_inputs`) so new node pack versions keep working.
- **Keep `.bat` and `.ps1` files ASCII with CRLF.** `.gitattributes` stores them as-is.
- **PowerShell:** keep `$ErrorActionPreference = "Continue"` and check `$LASTEXITCODE`. PowerShell 5.1 turns native stderr into errors under `Stop`.
- **Batch files:** avoid parenthesised `if (...)` blocks; paths containing `)` break them. Use `goto` labels.

## Contributing

1. Fork and create a branch.
2. Test with the mock, and on real hardware if you have it (`DLSS5 Check Setup.bat`).
3. Open a pull request describing the change and what you tested.

Bug reports are welcome in [Issues](https://github.com/janglijoshi/dlss5-studio/issues). Include the GPU, the driver, the console output and `data\comfyui.log`.
