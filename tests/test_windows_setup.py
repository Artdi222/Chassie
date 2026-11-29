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
