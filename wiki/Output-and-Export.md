# Output and Export

## Output tab

| Setting | Options | Default | Notes |
|---|---|---|---|
| **Codec** | H.264, HEVC, AV1, ProRes (Proxy) | HEVC | H.264 plays everywhere. HEVC is smaller at the same quality. AV1 is smallest, but needs RTX 40/50 for hardware encoding. ProRes is for editing and is always written as `.mov`. |
| **Container** | MP4, MKV, MOV | MP4 | MP4 for sharing and uploading. MKV keeps every audio format untouched. |
| **Quality** | Good, Best, Max | Best | See the table below |
| **Encoder** | Auto, NVENC, CPU | Auto | Auto uses the GPU encoder (NVENC) and falls back to the CPU if it fails |
| **Keep audio** | on/off | on | The first audio track of the source |
| **Output folder** | path | *(empty)* | Empty means a `DLSS5` folder next to each source video |
| **Name suffix** | text | `_DLSS5` | Added to output file names |
| **Comparison** | None, Split, Side | None | Also writes a before/after video (see below) |
| **Test length** | 1–30 s | 5 s | Length of **Test render** clips |
| **Verify DLSS 5** (Safety) | on/off | on | The node proves that DLSS 5 (feature 18) really ran, and fails the job if it didn't. Leave it on. |

### Quality levels

| Quality | NVENC (`-cq`) | x264 (CRF) | x265 (CRF) | SVT-AV1 (CRF) |
|---|---|---|---|---|
| Good | 24 | 23 | 25 | 34 |
| Best | 19 | 18 | 20 | 29 |
| Max | 15 | 14 | 16 | 25 |

NVENC uses preset `p5`, `tune hq` and VBR with constant quality. Lower numbers mean higher quality and bigger files.

### Who encodes the final file

| Situation | Final encode |
|---|---|
| DLSS 5 on, **no grade** | The DLSS5 node writes the file directly, using its own codec/quality mapping |
| DLSS 5 on, **with grade** | The node writes a near-lossless HEVC/MKV intermediate into `DLSS5\.dlss5_tmp`. ffmpeg then grades and encodes it with the encoder you chose, and the intermediate is deleted. |
| DLSS 5 off | ffmpeg grades and encodes the source directly |

## File names

| Render | File name |
|---|---|
| Whole video | `clip_DLSS5.mp4` |
| Trimmed (in 12 s, out 40 s) | `clip_DLSS5_12-40s.mp4` |
| Trimmed, in only | `clip_DLSS5_12-ends.mp4` |
| Test render from 1:05 | `clip_DLSS5_test65s.mp4` |
| CLI test (`--test 240`) | `clip_DLSS5_test240f.mkv` |
| Comparison | `…_compare_split.mp4` / `…_compare_side.mp4` |

The CLI skips videos that already have an output (use `--overwrite`). The studio always renders what you queue and overwrites a file with the same name.

## Trim (in / out points)

Set them with **Set in** / **Set out** (or **I** / **O**) on the selected video. Only that range is rendered. The range is cut first into a high-quality temporary file (H.264 CRF 10, AAC 320k), so the cut is frame-accurate.

## Test renders

**Test render N s from here** creates a separate queue entry that renders N seconds from the current timeline position, with every setting: DLSS 5, grade and output. It starts right away (after any running job). This is the most reliable way to judge a look, because the single-frame preview has no motion history.

## Comparison videos

| Mode | Layout | Size |
|---|---|---|
| **Split** | Left half original, right half result, white divider | Up to 3840 px wide |
| **Side** | Original and result side by side | Each side up to 1920 px wide |

Comparisons are H.264 (CRF 18), with audio from the source, and are useful for sharing before/afters.

## Audio

- **One track only.** Only the **first** audio track is kept. OBS multi-track recordings lose the other tracks, so record a mixed track 1 if you need all audio.
- **MKV** copies audio untouched. **MP4/MOV** re-encode it to AAC (256 kbps after grading).
