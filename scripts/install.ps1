<#
  DLSS 5 Studio - installer (Windows PowerShell 5.1+)

  Sets up, inside this project folder unless you already have it:
    1. ComfyUI portable (NVIDIA build)
    2. the ComfyUI-DLSS5-Enhancer node pack
    3. its Python packages (+ OpenCV)
    4. the DLSS 5 runtime (DLSS 5 Visual Enhancer v3.0, downloaded from upstream)
    5. config.txt pointing the launchers at ComfyUI

  Re-running is safe: finished steps are skipped.

  install.bat                      normal install
  install.bat -ComfyDir "D:\X"     use an existing ComfyUI portable folder
  install.bat -Update              refresh the DLSS5 node pack to its latest version
#>
param(
    [string]$ComfyDir = "",
    [switch]$Update
)

# Windows PowerShell 5.1 turns stderr of native programs into errors when the
# preference is Stop, so keep Continue and check exit codes explicitly.
$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}

$Root       = Split-Path -Parent $PSScriptRoot
$Downloads  = Join-Path $Root "downloads"
$ComfyUrl   = "https://github.com/Comfy-Org/ComfyUI/releases/latest/download/ComfyUI_windows_portable_nvidia.7z"
$PackUrl    = "https://github.com/Blueforcer/ComfyUI-DLSS5-Enhancer/archive/refs/heads/main.zip"
$RuntimeUrl = "https://github.com/Merserk/dlss5-visual-enhancer/releases/download/v3.0/DLSS.5.Visual.Enhancer.v3.0.zip"
$SevenZrUrl = "https://www.7-zip.org/a/7zr.exe"

function Step($n, $text) { Write-Host ""; Write-Host "[$n/6] $text" -ForegroundColor Green }
function Info($text)     { Write-Host "      $text" }
function Warn($text)     { Write-Host "      ! $text" -ForegroundColor Yellow }
function Fail($text) {
    Write-Host ""
    Write-Host "ERROR: $text" -ForegroundColor Red
    Write-Host "Fix the problem above and run install.bat again - finished steps are skipped."
    exit 1
}

function Download([string]$Url, [string]$Out) {
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Out) | Out-Null
    $part = "$Out.part"
    if (Test-Path $part) { Remove-Item -Force $part }
    $curl = Join-Path $env:SystemRoot "System32\curl.exe"
    if (Test-Path $curl) {
        & $curl -L --fail --retry 3 --retry-delay 3 -o $part $Url
        if ($LASTEXITCODE -ne 0) { Fail "Download failed: $Url" }
    } else {
        try { Invoke-WebRequest -Uri $Url -OutFile $part -UseBasicParsing -ErrorAction Stop }
        catch { Fail "Download failed: $Url`n       $($_.Exception.Message)" }
    }
    Move-Item -Force $part $Out
}

function Test-Comfy([string]$Dir) {
    if (-not $Dir) { return $false }
    return (Test-Path (Join-Path $Dir "python_embeded\python.exe")) -and (Test-Path (Join-Path $Dir "ComfyUI\main.py"))
}

function Get-SevenZip {
    $candidates = @("$env:ProgramFiles\7-Zip\7z.exe")
    if (${env:ProgramFiles(x86)}) { $candidates += "${env:ProgramFiles(x86)}\7-Zip\7z.exe" }
    foreach ($p in $candidates) { if (Test-Path $p) { return $p } }
    $local = Join-Path $Downloads "7zr.exe"
    if (-not (Test-Path $local)) {
        Info "Downloading 7zr.exe (the official 7-Zip extractor) ..."
        Download $SevenZrUrl $local
    }
    return $local
}

function Read-ConfigComfyDir {
    $cfg = Join-Path $Root "config.txt"
    if (-not (Test-Path $cfg)) { return "" }
    foreach ($line in Get-Content $cfg) {
        if ($line -match '^\s*COMFY_DIR\s*=\s*(.+?)\s*$') { return $Matches[1].Trim('"') }
    }
    return ""
}

Write-Host ""
Write-Host "  DLSS 5 Studio - installer" -ForegroundColor Cyan
Write-Host "  Project folder: $Root"

# ---------------------------------------------------------------------------
Step 1 "Checking this PC"
# files downloaded as a zip from GitHub are 'blocked' by Windows; unblock ours
foreach ($d in @($Root, (Join-Path $Root "src"), (Join-Path $Root "scripts"), (Join-Path $Root "tests"))) {
    if (Test-Path $d) { Get-ChildItem -Path $d -File | Unblock-File -ErrorAction SilentlyContinue }
}

$gpus = @()
try { $gpus = @(Get-CimInstance Win32_VideoController -ErrorAction Stop | ForEach-Object { $_.Name }) } catch {}
$rtx = @($gpus | Where-Object { $_ -match 'RTX\s*(30|40|50)\d\d' })
if ($rtx.Count -gt 0) {
    Info ("GPU: " + ($rtx -join ", "))
} else {
    Warn ("No RTX 30/40/50 GPU found (found: " + ($gpus -join ", ") + ").")
    Warn "DLSS 5 will not run on this PC. Color grading in the studio still works."
}
try {
    $drive = (Split-Path -Qualifier $Root).TrimEnd(":")
    $free = (Get-PSDrive -Name $drive -ErrorAction Stop).Free / 1GB
    Info ("Free space on {0}: {1:N0} GB" -f $drive, $free)
} catch { $free = 999 }

# ---------------------------------------------------------------------------
Step 2 "ComfyUI"
$Comfy = ""
if ($ComfyDir) {
    if (Test-Comfy $ComfyDir) { $Comfy = (Resolve-Path $ComfyDir).Path }
    else { Fail "No ComfyUI portable found in '$ComfyDir' (expected python_embeded and ComfyUI\main.py inside)." }
} else {
    foreach ($c in @((Read-ConfigComfyDir), (Join-Path $Root "ComfyUI_windows_portable"), "C:\ComfyUI_windows_portable")) {
        if (Test-Comfy $c) { $Comfy = (Resolve-Path $c).Path; break }
    }
}

if ($Comfy) {
    Info "Using existing ComfyUI: $Comfy"
} else {
    if ($free -lt 10) { Warn ("Only {0:N0} GB free - ComfyUI plus the runtime need about 8 GB." -f $free) }
    Info "ComfyUI portable is not installed yet. It is about 2 GB to download"
    Info "and about 6 GB on disk, and goes into this project folder."
    $ans = Read-Host "      Download and install it now? [Y/n]"
    if ($ans -match '^\s*[nN]') {
        Fail "Cancelled. To use a ComfyUI you already have, run:  install.bat -ComfyDir `"D:\path\to\ComfyUI_windows_portable`""
    }
    $archive = Join-Path $Downloads "ComfyUI_windows_portable_nvidia.7z"
    if (-not (Test-Path $archive)) {
        Info "Downloading ComfyUI portable ..."
        Download $ComfyUrl $archive
    }
    $sevenZip = Get-SevenZip
    Info "Extracting (this takes a few minutes) ..."
    & $sevenZip x $archive "-o$Root" -y | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Fail "Extracting ComfyUI failed. Delete the 'downloads' folder and run install.bat again."
    }
    $Comfy = Join-Path $Root "ComfyUI_windows_portable"
    if (-not (Test-Comfy $Comfy)) {
        $found = Get-ChildItem -Path $Root -Directory | Where-Object { Test-Comfy $_.FullName } | Select-Object -First 1
        if ($found) { $Comfy = $found.FullName } else { Fail "ComfyUI was extracted, but python_embeded was not found in it." }
    }
    Remove-Item -Force $archive -ErrorAction SilentlyContinue
    Info "Installed to $Comfy"
}
$Py    = Join-Path $Comfy "python_embeded\python.exe"
$Nodes = Join-Path $Comfy "ComfyUI\custom_nodes"
$Pack  = Join-Path $Nodes "ComfyUI-DLSS5-Enhancer"

# ---------------------------------------------------------------------------
Step 3 "DLSS5 node pack (ComfyUI-DLSS5-Enhancer)"
if ((Test-Path (Join-Path $Pack "install_runtime.py")) -and -not $Update) {
    Info "Already installed. (Use install.bat -Update to refresh it.)"
} else {
    $zip = Join-Path $Downloads "dlss5-node-pack.zip"
    Download $PackUrl $zip
    $tmp = Join-Path $Downloads "nodepack"
    if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
    try { Expand-Archive -Path $zip -DestinationPath $tmp -Force -ErrorAction Stop }
    catch { Fail "Could not unpack the node pack: $($_.Exception.Message)" }
    $src = Get-ChildItem -Path $tmp -Directory | Select-Object -First 1
    if (-not $src) { Fail "The node pack download was empty." }
    New-Item -ItemType Directory -Force -Path $Nodes | Out-Null
    if (Test-Path $Pack) {
        # update in place: keeps runtime\, ffmpeg\ and config.json
        Copy-Item -Path (Join-Path $src.FullName "*") -Destination $Pack -Recurse -Force
        Info "Updated."
    } else {
        Move-Item -Path $src.FullName -Destination $Pack
        Info "Installed to $Pack"
    }
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
    Remove-Item -Force $zip -ErrorAction SilentlyContinue
}

# ---------------------------------------------------------------------------
Step 4 "Python packages"
$req = Join-Path $Pack "requirements.txt"
if (Test-Path $req) {
    & $Py -m pip install --disable-pip-version-check --no-warn-script-location -r $req
    if ($LASTEXITCODE -ne 0) { Fail "pip could not install the node pack requirements (see above)." }
}
& $Py -c "import importlib.util,sys; sys.exit(0 if importlib.util.find_spec('cv2') else 1)"
if ($LASTEXITCODE -ne 0) {
    Info "Installing OpenCV ..."
    & $Py -m pip install --disable-pip-version-check --no-warn-script-location opencv-python
    if ($LASTEXITCODE -ne 0) { Fail "pip could not install opencv-python (see above)." }
} else {
    Info "OpenCV is present."
}

# ---------------------------------------------------------------------------
Step 5 "DLSS 5 runtime (about 467 MB)"
$Runtime = Join-Path $Pack "runtime"
if (Test-Path (Join-Path $Runtime "nvngx_dlssnr.dll")) {
    Info "Already installed."
} else {
    Info "The runtime installer shows a licence notice. Read it, then type y to continue."
    & $Py (Join-Path $Pack "install_runtime.py") --url $RuntimeUrl
    if ($LASTEXITCODE -ne 0) { Fail "The DLSS 5 runtime was not installed (see above)." }
    if (-not (Test-Path (Join-Path $Runtime "nvngx.dll"))) {
        Warn "runtime\nvngx.dll is missing - your antivirus probably removed it."
        Warn "Add an exclusion for: $Runtime"
        Warn "then run install.bat again."
    }
}

# ---------------------------------------------------------------------------
Step 6 "Saving settings"
$cfgPath = Join-Path $Root "config.txt"
if ($Comfy.StartsWith($Root.TrimEnd("\") + "\", [StringComparison]::OrdinalIgnoreCase)) {
    # ComfyUI lives inside the project: it is found automatically, so no absolute
    # path is stored and the whole folder stays portable (move/copy it anywhere).
    Set-Content -Path $cfgPath -Encoding UTF8 -Value @(
        "# Written by install.bat. ComfyUI is inside this folder and is found automatically.",
        "# To use a ComfyUI somewhere else instead, add a line like:",
        "# COMFY_DIR=D:\ComfyUI_windows_portable"
    )
    Info "ComfyUI is inside the project folder - the folder is fully portable."
} else {
    Set-Content -Path $cfgPath -Encoding UTF8 -Value @(
        "# Written by install.bat - the launchers read COMFY_DIR from here.",
        "COMFY_DIR=$Comfy"
    )
    Info "config.txt -> COMFY_DIR=$Comfy"
}
if ((Test-Path $Downloads) -and -not (Get-ChildItem $Downloads -Recurse -File | Where-Object { $_.Name -ne "7zr.exe" })) {
    Remove-Item -Recurse -Force $Downloads -ErrorAction SilentlyContinue
}

Write-Host ""
Write-Host "  All set." -ForegroundColor Cyan
Write-Host "  1. Double-click 'DLSS5 Check Setup.bat' - it should end with 'feature 18 : verified'."
Write-Host "  2. Double-click 'DLSS5 Studio.bat' to open the studio."
Write-Host ""
Write-Host "  If Windows Security blocks nvngx.dll, add an exclusion for:"
Write-Host "  $Runtime"
exit 0
