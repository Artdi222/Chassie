from pathlib import Path
from unittest.mock import Mock

import platform_support


def test_windows_active_application_dispatches_to_native_lookup(monkeypatch):
    monkeypatch.setattr(platform_support.sys, 'platform', 'win32')
    native = Mock(return_value={'available': True, 'app': 'Code'})
    monkeypatch.setattr(platform_support, '_windows_active_application', native)

    assert platform_support.active_application() == {'available': True, 'app': 'Code'}
    native.assert_called_once_with()


def test_windows_screen_capture_dispatches_to_pillow(monkeypatch):
    monkeypatch.setattr(platform_support.sys, 'platform', 'win32')
    frame = object()
    native = Mock(return_value=(frame, 'Editor'))
    monkeypatch.setattr(platform_support, '_windows_screen_capture', native)

    assert platform_support.capture_screen_frame() == (frame, 'Editor')
    native.assert_called_once_with()


def test_file_lock_creates_and_releases_a_linux_lock(tmp_path):
    path = tmp_path / 'state.lock'

    with platform_support.file_lock(path):
        assert path.is_file()


def test_windows_file_lock_uses_msvcrt(monkeypatch, tmp_path):
    calls = []
    msvcrt = Mock(LK_UNLCK=0, LK_LOCK=1, LK_NBLCK=2)  # values from the Windows CRT
    msvcrt.locking.side_effect = lambda fd, mode, size: calls.append((fd, mode, size))
    monkeypatch.setitem(__import__('sys').modules, 'msvcrt', msvcrt)
    monkeypatch.setattr(platform_support.sys, 'platform', 'win32')
    path = Path(tmp_path) / 'state.lock'

    with platform_support.file_lock(path):
        pass

    with platform_support.file_lock(path, blocking=False):
        pass

    assert [call[1:] for call in calls] == [(1, 1), (0, 1), (2, 1), (0, 1)]


def test_windows_active_application_reads_process_from_kernel32(monkeypatch):
    import ctypes
    user32 = Mock(spec=['GetForegroundWindow', 'GetWindowTextW', 'GetClassNameW', 'GetWindowThreadProcessId'])
    user32.GetForegroundWindow.return_value = 7
    kernel32 = Mock()
    kernel32.QueryFullProcessImageNameW.side_effect = lambda h, f, buf, size: setattr(buf, 'value', r'C:\Apps\Code.exe') or 1
    monkeypatch.setattr(ctypes, 'windll', Mock(user32=user32, kernel32=kernel32), raising=False)
    monkeypatch.setattr(platform_support.sys, 'platform', 'win32')

    assert platform_support.active_application() == {'available': True, 'app': 'Code'}
    kernel32.CloseHandle.assert_called_once()


def test_autohidden_taskbar_reports_edge_and_thickness(monkeypatch):
    import ctypes
    def message(code, ref):
        data = ref._obj
        if code == 4: return 1  # ABM_GETSTATE: ABS_AUTOHIDE
        data.uEdge, data.rc.top, data.rc.bottom = 3, 1032, 1080
        return 1
    monkeypatch.setattr(ctypes, 'windll', Mock(shell32=Mock(SHAppBarMessage=Mock(side_effect=message))), raising=False)
    monkeypatch.setattr(platform_support.sys, 'platform', 'win32')
    assert platform_support.autohidden_taskbar() == (3, 48)

    monkeypatch.setattr(ctypes.windll.shell32, 'SHAppBarMessage', Mock(return_value=0))
    assert platform_support.autohidden_taskbar() is None
    monkeypatch.setattr(platform_support.sys, 'platform', 'linux')
    assert platform_support.autohidden_taskbar() is None


def test_windows_reruns_once_in_utf8_mode(monkeypatch):
    from types import SimpleNamespace
    import pytest
    fake = SimpleNamespace(platform='win32', flags=SimpleNamespace(utf8_mode=0), executable='pythonw.exe', argv=['launch.py'])
    monkeypatch.setattr(platform_support, 'sys', fake)
    monkeypatch.delenv('PYTHONUTF8', raising=False)
    call = Mock(return_value=3)
    monkeypatch.setattr('subprocess.call', call)
    with pytest.raises(SystemExit) as stop:
        platform_support.ensure_utf8_mode()
    assert stop.value.code == 3 and call.call_args.args[0] == ['pythonw.exe', 'launch.py']
    assert platform_support.os.environ['PYTHONUTF8'] == '1'  # Child processes inherit it.
    fake.flags.utf8_mode = 1
    platform_support.ensure_utf8_mode()  # Already UTF-8: nothing happens.


def test_desktop_grant_is_a_no_op_without_the_linux_wrapper(monkeypatch):
    from brain import desktop_grant
    monkeypatch.delattr(desktop_grant.os, 'getuid', raising=False)  # As on Windows.
    desktop_grant.grant(30)
    desktop_grant.revoke()
