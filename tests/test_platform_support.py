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
    msvcrt = Mock()
    msvcrt.locking.side_effect = lambda fd, mode, size: calls.append((fd, mode, size))
    monkeypatch.setitem(__import__('sys').modules, 'msvcrt', msvcrt)
    monkeypatch.setattr(platform_support.sys, 'platform', 'win32')
    path = Path(tmp_path) / 'state.lock'

    with platform_support.file_lock(path):
        pass

    assert [call[1:] for call in calls] == [(2, 1), (0, 1)]
