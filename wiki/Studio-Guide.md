# Studio Guide

Start the studio with **`DLSS5 Studio.bat`**. It runs at `http://127.0.0.1:8765` and is only reachable from your own PC. Keep the black console window open; closing it stops the studio and ComfyUI.

```
┌──────────── top bar: GPU / ComfyUI status · ffmpeg / NVENC · Quit studio ─────────────┐
│  QUEUE            │              VIEWER                          │  SETTINGS           │
│  Add videos       │   Wipe | Side by side | Original | Result     │  DLSS 5 · Color ·   │
│  Add folder       │   ┌──────────────┬──────────────┐            │  Detail · Output    │
│  [paste a path]   │   │  ORIGINAL    │     RESULT   │            │                     │
│  ┌─ video card ─┐ │   └──────────────┴──────────────┘            │  sliders, toggles   │
│  └──────────────┘ │   timeline ───────●────────────              │                     │
│  Render queue     │   Set in · Set out · DLSS frame · Test       │  My presets · Save  │
└───────────────────┴──────────────────────────────────────────────┴─────────────────────┘
```

## Top bar

| Indicator | Meaning |
|---|---|
| 🟢 **GPU · DLSS 5 ready** | ComfyUI is running and the DLSS5 nodes are loaded |
| 🟡 **Starting ComfyUI…** | First start can take a minute |
| 🔴 **ComfyUI error / offline** | Hover for the reason, fix it, then click **Retry**. Color grading still works. |
| **ffmpeg · NVENC** | ffmpeg was found, and your GPU's hardware encoders are available. Hover to see any ffmpeg filters missing from your build. |
| **Quit studio** | Stops the studio and ComfyUI |

If a **red banner** says *"The studio isn't running"*, the console window was closed. Start `DLSS5 Studio.bat` again and the page reconnects by itself.

## Queue (left)

- **Add videos** opens the built-in file browser. It has shortcuts to Videos, Captures (Xbox Game Bar), Desktop, Downloads and every drive. Tick files and click **Add selected**, or double-click one file.
- **Add folder** adds every video in a folder, including subfolders.
- **Paste a path** works for a file or folder path. *Shift + right-click → Copy as path* in Explorer is the easiest way to get one.

Each **video card** shows a thumbnail, resolution, frame rate, length and any trim range (✂). Its status is one of:

| Status | Meaning |
|---|---|
| `READY` | Added, not rendered |
| `QUEUED` | Waiting its turn |
| stage + progress bar | Rendering. Stages are `cutting`, `DLSS 5` (with frame count, fps and ETA), `grading` and `comparison`. |
| `DONE` | Finished, with **Open**, **Folder** and **Compare** buttons |
| `FAILED` | The error is shown on the card; click **Retry** |

- **Render queue (N)** renders every `READY`, `FAILED` or `CANCELLED` video with the current settings. The settings are copied into each job when it is queued, so you can keep tweaking while the queue runs.
- **Cancel** stops the current job and clears the queue.
- **Clear done** removes finished cards (not files).
- **✕** removes a card.

Test renders appear indented under their source video.

## Viewer (center)

### View modes

| Mode | |
|---|---|
| **Wipe** | Drag anywhere on the picture to move the divider. Original is on the left, result on the right. |
| **Side by side** | Original and result next to each other |
| **Original** / **Result** | Only one of the two |

Press **C** to cycle through the modes.

The badge next to the modes tells you what the right side shows:

| Badge | Right side shows |
|---|---|
| *No changes yet* | The original, because there is no grade and no DLSS frame |
| *Color grade only* | Your grade applied to the original frame. Click **Preview DLSS 5 on this frame** to add DLSS. |
| *DLSS 5 frame + color grade* | Real DLSS 5 output for this frame, with your grade on top |
| *Rendered file* | A frame from the finished output file (when **Show rendered file** is on) |

### Timeline and buttons

| Control | |
|---|---|
| Timeline | Scrub to any moment. The trimmed range is highlighted in green. |
| **Set in** / **Set out** (**I** / **O**) | Render only part of the video. The trim is saved on that video. |
| **Clear trim** | Back to the whole video |
| **Preview DLSS 5 on this frame** | Runs the real renderer on the current frame (a few seconds). The result is cached for this frame and these DLSS settings; changing a DLSS setting means clicking it again. A single frame has no motion history, so the video can look slightly different. Not available while a render is running. |
| **Test render N s from here** | Queues a short clip starting at the current position with all your settings. Set N in **Output → Test length**. |
| **Show rendered file** | Appears when a video is done. Compares the actual output with the original. Changing any setting switches back to the live preview. |

### Keyboard shortcuts

| Key | Action |
|---|---|
| **←** / **→** | Seek 1 second |
| **Shift + ←** / **Shift + →** | Seek 10 seconds |
| **I** / **O** | Set in / out point |
| **C** | Cycle view mode |
| **Esc** | Close the file browser |

## Settings (right)

| Tab | Page |
|---|---|
| **DLSS 5** | [DLSS 5 Settings](DLSS-5-Settings) |
| **Color** | [Color Grading](Color-Grading) |
| **Detail** | [Color Grading → Detail](Color-Grading#detail-tab) |
| **Output** | [Output and Export](Output-and-Export) |

Every slider works the same way:
- **Drag** the slider, or **type** a value into the number box on the right.
- **Double-click the label** to reset the value.
- A **green dot** after a label means the value differs from its default.
- **Hover** a label for an explanation.

### Presets

The bar at the bottom of the panel:
- **My presets… → ＋ Save current as new…** stores the DLSS settings, the grade and the detail effects under a name.
- **Choosing a preset** loads it. Your output settings are kept.
- **Delete** removes the selected preset.
- **Reset** returns the DLSS look and the grade to defaults. Output settings are kept.

Your current settings and presets are saved automatically in `data\studio_settings.json`.
