# Changelog

## 1.1.0 (2026-12-01)

- **Portable project.**
  - `install.bat` sets up ComfyUI portable, the DLSS5 node pack, Python packages and the DLSS 5 runtime (v3.0) inside the project folder.
  - Re-running it is safe; `-ComfyDir` reuses an existing ComfyUI and `-Update` refreshes the node pack.
- **Launchers find ComfyUI automatically:** environment variable → `config.txt` → project folder → `C:\ComfyUI_windows_portable`. No hard-coded paths.
- **Studio:**
  - Built-in file browser for adding videos and folders and for picking LUTs and output folders. It replaces the Windows dialog, which could open hidden behind the browser.
  - A banner when the studio isn't running or the page was opened as a file.
- **Settings and logs** moved to `data\`.
- **Mock ComfyUI** for development without an RTX GPU.
- **Docs:** README and this wiki.

## 1.0.0 (2026-12-01)

- **DLSS 5 Studio:**
  - Browser UI with a before/after wipe viewer and single-frame DLSS 5 preview.
  - Color grading: looks, light, tone, color, color balance and LUTs.
  - Detail effects: sharpen, denoise, vignette and grain.
  - Trims, test renders and a render queue.
  - NVENC export and presets.
- **`dlss5_reprocess.py` CLI:** batch processing, presets, test clips, resume, comparison videos and a progress display.
- **Drag-and-drop launchers.**
