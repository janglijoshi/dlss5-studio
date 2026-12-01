# FAQ

**Is this real DLSS 5?**
Yes. Frames go through NVIDIA's DLSS Neural Rendering runtime (NGX feature 18), and the node pack verifies that it really ran. The difference from in-game DLSS 5 is the input: a recording has no engine motion vectors, so they're estimated with optical flow. See [How It Works](How-It-Works).

**Is it official or from NVIDIA?**
No. It's an unofficial community project that builds on community tools ([Credits](Credits-and-Licenses)).

**Can I use this to get DLSS 5 in my games?**
No. This processes **recorded video files**. In-game DLSS 5 needs game support or game-specific mods.

**Which GPUs work?**
RTX 30, 40 and 50 ([Requirements](Requirements)). On other GPUs the studio still works for color grading and encoding only.

**Does it upload my videos anywhere?**
No. Everything runs locally. The studio is only reachable from your own PC, and the internet is only used by `install.bat`.

**Why does the single-frame preview look a little different from the video?**
DLSS 5 uses temporal history (previous frames). A single frame has none. Use a short test render to judge the final look.

**Why do faces look different?**
DLSS 5's neural rendering re-renders skin and facial detail. Lower Skin detail and Intensity, or use the Subtle look.

**How long does a render take?**
It depends on your GPU, the resolution, upscaling and the clip length. Long 4K renders can take a long time, so start with test renders. The queue shows fps and an ETA.

**Can I use my existing ComfyUI?**
Yes, if it's the Windows portable build: `install.bat -ComfyDir "D:\ComfyUI_windows_portable"`. For other setups, start ComfyUI yourself and pass `--server` ([Command Line](Command-Line)).

**Does it run on Linux or macOS?**
No. The DLSS 5 runtime is Windows/D3D12 only. The code itself is portable Python, so development with the [mock server](Development) works anywhere.

**Can I move the folder to another drive or PC?**
Yes, when ComfyUI was installed inside the project folder (the default). The new PC still needs a supported GPU and driver.

**How do I update?**
Run `git pull` (or download the ZIP again), and `install.bat -Update` for the node pack ([Installation → Updating](Installation#updating)).

**Why does the installer show a licence notice?**
The DLSS 5 runtime components belong to their upstream authors and NVIDIA, under their own terms. This repository doesn't contain or redistribute them; you install them yourself from upstream.

**Can I keep HDR?**
No. HDR recordings are processed as 8-bit SDR.

**Where are my settings?**
In `data\studio_settings.json` ([Configuration](Configuration)).
