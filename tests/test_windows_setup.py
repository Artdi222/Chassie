from pathlib import Path
from unittest.mock import Mock


def test_voicevox_installer_supports_windows(tmp_path, monkeypatch):
    import scripts.install_voicevox as installer

    monkeypatch.setattr(installer.sys, 'platform', 'win32')
    monkeypatch.setattr(installer.platform, 'machine', lambda: 'AMD64')
    monkeypatch.setattr(installer.importlib.metadata, 'version', lambda _: installer.CORE)
    response = Mock()
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    response.read.side_effect = [b'installer', b'']
    monkeypatch.setattr(installer.urllib.request, 'urlopen', Mock(return_value=response))
    run = Mock()
    monkeypatch.setattr(installer.subprocess, 'run', run)

    installer.install(tmp_path)

    download = tmp_path / 'download.exe'
    assert download.is_file()
    assert installer.BASE + '/download-windows-x64.exe' in installer.urllib.request.urlopen.call_args.args
    command = run.call_args.args[0]
    assert command[0] == str(download)
    assert '--models-pattern' in command and '15.vvm' in command


import pytest, subprocess, sys  # noqa: E401,E402


@pytest.mark.skipif(sys.platform != 'win32', reason='PowerShell parser runs on the Windows CI job')
def test_windows_setup_script_parses():
    script = Path(__file__).parents[1] / 'scripts/setup_windows.ps1'
    check = ("$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile("
             f"'{script}',[ref]$null,[ref]$e);$e|ForEach-Object Message;exit $e.Count")
    result = subprocess.run(['powershell', '-NoProfile', '-Command', check], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout
