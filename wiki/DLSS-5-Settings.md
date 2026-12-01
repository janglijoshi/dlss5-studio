# DLSS 5 Settings

These controls are passed to the **DLSS5 Settings** node of [ComfyUI-DLSS5-Enhancer](https://github.com/Blueforcer/ComfyUI-DLSS5-Enhancer). The studio reads the installed node pack's own option list at startup, so a newer node pack may show extra options. Ranges and defaults below are from the node pack version tested with runtime v3.0.

**Enhance with DLSS 5** (master switch): turn it off to skip neural rendering and only color-grade and encode, which is fast and works on any GPU.

## Looks

A look is a starting point that sets several values at once. Changing any value afterwards switches the look to **Custom**.

| Look | Style | Intensity | Local tone | Local structure | Skin detail | Skin mask | Character |
|---|---|---|---|---|---|---|---|
| **Natural** *(default)* | Natural | 0.85 | 1.0 | 1.2 | *(2.0)* | *(on)* | Realistic, slightly restrained |
| **Subtle** | Natural | 0.5 | 0.8 | 1.0 | 1.0 | *(on)* | Keeps most of the original look and faces |
| **Cinematic** | Cinematic | 1.0 | 1.2 | 1.5 | *(2.0)* | *(on)* | Filmic contrast and mood |
| **Max** | *(Default)* | 1.0 | 1.5 | 2.0 | 2.0 | on | Everything turned up |
| **Balanced** | Default | 1.0 | 1.0 | 1.5 | 2.0 | on | The node pack's own defaults |

*(values in italics are the node defaults, unchanged by that look)*

## Neural rendering

| Setting | Range | Default | What it does |
|---|---|---|---|
| **Upscaling** (`upscaling_mode`) | 1x (DLAA / native), 1.5x (Quality), 1.724x (Balanced), 2x (Performance), 3x (Ultra Performance) | 1x | Output resolution relative to the source. 1080p at 2x gives 4K. 1x keeps the resolution and uses DLAA. |
| **Style** (`nr_style`) | Default, Natural, Cinematic | Default | The renderer's overall look |
| **Intensity** (`nr_intensity`) | 0 – 1 | 1.0 | Strength of the neural rendering. Values below 1 blend back toward the original. The node accepts up to 2, but values above 1 have no extra effect, so the studio limits the slider to 1. |
| **Local tone** (`local_tone_strength`) | 0 – 2 | 1.0 | Local contrast and lighting rebalancing |
| **Local structure** (`local_structure_strength`) | 0 – 2 | 1.5 | Fine texture and surface detail |
| **Skin detail** (`skin_structure_strength`) | -1 – 2 | 2.0 | Skin texture. Lower it, or go negative, if faces change too much. Needs the skin mask. |
| **Skin mask** (`automatic_mask`) | on / off | on | Detects skin so it can be treated separately |

The **Output: W × H** line under the looks shows the resolution you'll get for the selected video.

## Advanced

| Setting | Range | Default | What it does |
|---|---|---|---|
| **NR preset** (`nr_preset`) | Default, Preset #1, Preset #2, Preset #3 | Default | Alternative neural-rendering presets from the runtime |
| **DLSS model** (`dlss_model_preset`) | Default, J, K, L, M | M | Super-resolution / DLAA model preset used before neural rendering |
| **Motion vectors** (`motion`) | auto, optical_flow, none | auto | Recorded video has no engine motion vectors, so they're estimated from the footage with dense optical flow. *none* disables temporal data: every frame is processed on its own, which flickers more. |
| **Scene cut** (`scene_change_threshold`) | 0.01 – 1 | 0.24 | Sensitivity for detecting cuts, where temporal history is reset. Lower detects more cuts. Lower it if you see ghosting after cuts; raise it if fast motion is wrongly treated as a cut. |
| **Warm-up** (`warmup_frames`) | 0 – 16 | 0 | Frames used to settle temporal history at the start |
| **Runtime folder** (`runtime_dir`) | path | *(auto)* | Leave empty. Only set it if the runtime lives somewhere unusual. |

## Recipes

| Goal | Try |
|---|---|
| Faces look like different people | **Subtle**, or Skin detail 0 to 0.5, and Intensity 0.6 |
| Too "AI" / oversharpened | Intensity 0.6 to 0.8 and Local structure 1.0 |
| Flat, washed-out game | **Cinematic**, or Local tone 1.3 |
| Low-res recording (720p/1080p) for a 4K upload | Upscaling 2x (1080p → 4K) |
| Ghosting after camera cuts | Scene cut 0.12 to 0.18 |
| Flicker in static scenes | Make sure Motion vectors is *auto*; Warm-up 4 to 8 |

DLSS changes need **Preview DLSS 5 on this frame** to be re-run before the preview shows them. See also [Tips for Best Results](Tips-for-Best-Results).
