$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$root = Get-Location
$python = Join-Path $root '.venv\Scripts\python.exe'
$summary = @()
function Ok($text) { $script:summary += "OK $text"; Write-Host "OK $text" }
function Bad($text) { $script:summary += "!! $text"; Write-Host "!! $text" }
if (!(Get-Command uv -ErrorAction SilentlyContinue)) { throw 'uv was not found. Install it from https://astral.sh/uv, reopen PowerShell, then run this again.' }
if (!(Test-Path $python)) { uv venv --python 3.12 .venv }
Ok "Python environment (.venv)"
try { uv pip install --python $python -r requirements.txt -r requirements-overlay.txt; Ok 'Python packages' } catch { Bad 'Python packages'; throw }
try { & $python scripts/install_voicevox.py; Ok 'voice VOICEVOX Mochiko-san' } catch { Bad 'voice'; throw }
foreach ($step in @('install_vision.py','install_speaker.py','install_memory_model.py')) {
  try { & $python (Join-Path 'scripts' $step); Ok $step } catch { Bad $step }
}
$hermes = Join-Path $HOME '.hermes'
if (Test-Path $hermes) { Ok 'Hermes found. Install its Windows package, then run its install.ps1.' } else { Bad 'Hermes not found' }
$start = Join-Path ([Environment]::GetFolderPath('StartMenu')) 'Programs\Chassie.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($start)
$shortcut.TargetPath = (Join-Path $root '.venv\Scripts\pythonw.exe')
$shortcut.Arguments = 'launch.py'; $shortcut.WorkingDirectory = $root; $shortcut.Save()
Ok 'Chassie in the Start Menu'
Write-Host "`n== Chassie setup summary"; $summary
