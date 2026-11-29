# Chassie setup for Windows 10/11: .venv, packages, voice, models, Hermes memory plugin, Start Menu entry.
# Run from PowerShell:  Set-ExecutionPolicy -Scope Process Bypass; .\scripts\setup_windows.ps1
# Safe to run again: finished parts are skipped.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$root = (Get-Location).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
$summary = @()
function Ok($text) { $script:summary += "OK $text"; Write-Host "OK $text" }
function Bad($text) { $script:summary += "!! $text"; Write-Host "!! $text" }
# Native programs do not throw on failure in PowerShell 5.1, so check the exit code.
function Run($what, $hint, [scriptblock]$command) {
  try { & $command; if ($LASTEXITCODE) { throw "exit code $LASTEXITCODE" }; Ok $what } catch { Bad "${what}: $hint" }
}

if (!(Get-Command uv -ErrorAction SilentlyContinue)) { throw 'uv was not found. Install it from https://astral.sh/uv, reopen PowerShell, then run this again.' }
if (!(Test-Path $python)) { uv venv --python 3.12 .venv; if ($LASTEXITCODE) { throw 'Could not create .venv' } }
Ok 'Python environment (.venv)'
uv pip install --python $python -r requirements.txt -r requirements-overlay.txt
if ($LASTEXITCODE) { throw 'Python packages failed to install; run the setup again.' }
Ok 'Python packages'

Write-Host '== Voice, vision, speaker and memory models (a few GB on first run)'
Run 'voice VOICEVOX Mochiko-san' "run '.venv\Scripts\python scripts\install_voicevox.py' to see the error" { & $python scripts\install_voicevox.py }
foreach ($step in 'install_vision', 'install_speaker', 'install_memory_model') {
  Run $step "run '.venv\Scripts\python scripts\$step.py' to see the error" { & $python "scripts\$step.py" }
}

$hermes = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $HOME '.hermes' }
if (Test-Path $hermes) {
  # A junction is Windows' folder link; it needs no administrator rights. Hermes then loads the repo copy.
  $target = Join-Path $hermes 'plugins\chassie'
  try {
    New-Item -ItemType Directory -Force (Split-Path $target) | Out-Null
    $existing = Get-Item $target -ErrorAction SilentlyContinue
    if ($existing -and $existing.LinkType) { $existing.Delete() }
    elseif ($existing) { Rename-Item $target ("chassie.bak-" + (Get-Date -Format 'yyyyMMdd-HHmmss')) }
    New-Item -ItemType Junction -Path $target -Target (Join-Path $root 'hermes_plugin\chassie') | Out-Null
    Ok "memory plugin linked into $target"
  } catch { Bad "memory plugin: $($_.Exception.Message)" }
} else { Bad "Hermes not found ($hermes): install Hermes, then run this again (README, steps 3 and 4)" }

try {
  $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('StartMenu')) 'Programs\Chassie.lnk'))
  $shortcut.TargetPath = Join-Path $root '.venv\Scripts\pythonw.exe'
  $shortcut.Arguments = 'launch.py'; $shortcut.WorkingDirectory = $root; $shortcut.Save()
  Ok 'Chassie in the Start Menu'
} catch { Bad "Start Menu entry: $($_.Exception.Message)" }

if (Get-ChildItem model -Recurse -Filter *.model3.json -ErrorAction SilentlyContinue | Select-Object -First 1) { Ok 'Live2D model found in model\' }
else { Ok 'Live2D model: none yet, you add one when Chassie first opens (README, step 6)' }
if (Test-Path '.chassie\hermes-api-key') { Ok 'Hermes API key (.chassie\hermes-api-key)' } else { Bad 'no Hermes API key yet: README, step 4' }

Write-Host "`n== Chassie setup summary"
$summary
Write-Host "`nDone. Next: start her from the Start Menu, or with  .venv\Scripts\python launch.py"
