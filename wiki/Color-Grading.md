# Color Grading

The grade is applied **after DLSS 5** by ffmpeg, as part of the final encode. The preview shows it live; no re-render is needed to see a change.

The **Color grading** switch at the top of the Color tab turns the whole grade on or off, including the [Detail](#detail-tab) effects. With every value at its default, no grading pass runs at all, and the DLSS 5 file is written directly.

## Looks

Clicking a look resets the color sliders and applies the look's values. It doesn't touch the LUT or the Detail effects, which makes it a good starting point to fine-tune from.

| Look | Values |
|---|---|
| **None** | All color sliders at 0 |
| **Vivid** | Saturation +18, Vibrance +35, Contrast +12 |
| **Warm** | Temperature +35, Tint +6, Vibrance +10, Highlights −8 |
| **Cool** | Temperature −30, Contrast +8, Vibrance +8 |
| **Teal & orange** | Shadows balance: red −12, green +6, blue +22 · Highlights balance: red +18, green +6, blue −14 · Contrast +15, Saturation +10 |
| **Punchy** | Contrast +30, Shadows −15, Highlights +12, Vibrance +25 |
| **HDR-ish** | Shadows +40, Highlights −45, Vibrance +20, Contrast +10 |
| **Film fade** | Blacks +22, Contrast −10, Saturation −15, Temperature +8 |
| **Bleach** | Saturation −45, Contrast +35, Highlights −10 |
| **Mono** | Saturation −100, Contrast +15 |

## Light

| Control | Range | Effect |
|---|---|---|
| **Exposure** | −2 to +2 EV | Brightens or darkens like a camera exposure change (×2 per stop), with highlights clipping softly at white |
| **Contrast** | −100 to +100 | Spreads (+) or compresses (−) tones around the midpoint |
| **Brightness** | −100 to +100 | Lifts or lowers everything evenly |
| **Gamma (mids)** | −100 to +100 | Brightens (+) or darkens (−) midtones while keeping black and white |

## Tone

| Control | Range | Effect |
|---|---|---|
| **Highlights** | −100 to +100 | Recovers (−) or boosts (+) bright areas |
| **Shadows** | −100 to +100 | Opens up (+) or deepens (−) dark areas |
| **Whites** | −100 to +100 | Pulls the white point down (−) or pushes brights up (+) |
| **Blacks / fade** | 0 to 100 | Lifts the black point for a matte, filmic fade |

## Color

| Control | Range | Effect |
|---|---|---|
| **Temperature** | −100 (blue) to +100 (orange) | White balance |
| **Tint** | −100 (green) to +100 (magenta) | White balance |
| **Saturation** | −100 to +100 | All colors equally; −100 is black and white |
| **Vibrance** | −100 to +100 | Boosts muted colors more than already-saturated ones, so it's kinder to skin |
| **Hue shift** | −180° to +180° | Rotates every hue |

### Shadows / Midtones / Highlights balance

These three folding sections work as color wheels, each with three sliders (−100 to +100):

| Slider | − | + |
|---|---|---|
| **Cyan ↔ Red** | cyan | red |
| **Magenta ↔ Green** | magenta | green |
| **Yellow ↔ Blue** | yellow | blue |

The classic teal-and-orange look is blue/cyan in the shadows and red/yellow in the highlights.

## LUT

| Control | |
|---|---|
| **LUT file** | A `.cube` (or `.3dl`) 3D LUT. Use **Browse** or paste a path. |
| **LUT strength** | 0–100 %. Below 100 blends the LUT with the un-LUT'd image. |

The LUT is applied **first**, then every slider. So you can use a LUT for the base look and fine-tune on top of it. Many free "film emulation" and "cinematic" `.cube` LUTs work. Make sure a LUT is meant for Rec.709 / sRGB input (not Log footage).

## Detail tab

| Control | Range | Effect |
|---|---|---|
| **Sharpen** | 0–100 | Contrast-adaptive sharpening (ffmpeg `cas`). DLSS 5 already adds detail, so values of 10–30 are usually enough. |
| **Denoise** | 0–100 | Removes compression noise and blocking. Applied early in the chain. Useful for low-bitrate recordings. |
| **Vignette** | 0–100 | Darkens the corners |
| **Grain** | 0–100 | Animated film grain; it also hides banding |

The preview is scaled to at most 1600 px wide, so sharpening and grain look a little weaker there than in the full-resolution output. Check with a [test render](Output-and-Export#test-renders).

## Processing order

```
LUT → denoise → tone curve (exposure, highlights, shadows, whites, blacks)
    → contrast / brightness / gamma / saturation → color balance + temperature/tint
    → vibrance → hue → sharpen → vignette → grain
```

If your ffmpeg build lacks a filter, that control is skipped. The ffmpeg pill in the top bar lists any missing filters when you hover it; the ffmpeg bundled with the runtime has them all.
