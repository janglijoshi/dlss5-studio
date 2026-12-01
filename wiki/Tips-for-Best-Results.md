# Tips for Best Results

## Record clean footage

DLSS 5 treats everything in the frame as image content, including compression artefacts.

| Recorder | Suggested settings |
|---|---|
| **OBS Studio** | Encoder: NVIDIA NVENC (HEVC or AV1). Rate control: **CQP** with CQ 16–20, or a high bitrate. Record at your game's native resolution. Use MKV, then remux if needed. |
| **NVIDIA App / ShadowPlay** | Quality: **High** or a custom maximum bitrate. Resolution: in-game. |
| **Xbox Game Bar** | Video quality: **High** |

As a rough guide for bitrate recording: 1080p60 at 40+ Mbps, 1440p60 at 60+ Mbps, 4K60 at 100+ Mbps. More is better here.

## In-game settings before you record

Turn these **off** if you plan to run DLSS 5 on the recording. DLSS can't tell them apart from real detail:
- film grain
- chromatic aberration
- heavy motion blur
- lens dirt / heavy vignette

You can add grain and vignette back afterwards in the studio's [Detail tab](Color-Grading#detail-tab), on top of the clean DLSS result.

Also hide the HUD if the game allows it. Moving HUD elements are where estimated motion vectors struggle most.

## Choosing a look

| Footage | Start with |
|---|---|
| Realistic games (open-world, shooters) | **Natural** |
| Character close-ups and cutscenes | **Subtle**, Skin detail 0.5–1.0 |
| Moody or story games | **Cinematic** plus the *Film fade* or *Teal & orange* grade |
| Flat, washed-out older games | **Max** at Intensity 0.8, plus the *Punchy* grade |
| Stylised or cartoon games | **Subtle** at Intensity 0.4–0.6; full strength can fight the art style |

## Working efficiently

1. **Find a representative frame** with faces, foliage and textures, and use **Preview DLSS 5 on this frame** to pick a look.
2. **Grade on that frame.** The grade preview is instant.
3. **Make a 5–10 s test render** of the hardest part, with fast motion or a camera cut, before committing.
4. **Save the look as a preset,** then render the queue overnight.
5. **Keep upscaling at 1x for footage that's already 1440p/4K.** Use 2x to turn 1080p into 4K.

## Faces

DLSS 5 can noticeably change faces and skin. If characters stop looking like themselves:
- lower **Skin detail** (try 0 to 0.5, or even negative)
- lower **Intensity** to 0.5–0.7
- use the **Subtle** look

## Uploading

- **YouTube** gives higher-bitrate encodes to 4K uploads. Upscaling 1080p footage 2x often looks better after YouTube's compression even when viewed at 1080p.
- Use **H.264/MP4** for maximum compatibility, or **HEVC/MP4** for smaller files.
