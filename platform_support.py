"""Small operating-system adapters shared by the desktop and workers."""
from contextlib import contextmanager
import os
from pathlib import Path, PureWindowsPath
import sys


@contextmanager
def file_lock(path, *, blocking=True):
    """Hold one byte in *path* as a process-wide lock."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as file:
        if file.seek(0, os.SEEK_END) == 0:  # Size check, not a read: Windows refuses reads of a locked byte.
            file.write(b'0')
            file.flush()
        file.seek(0)
        if sys.platform == 'win32':
            import msvcrt
            try:
                msvcrt.locking(file.fileno(), msvcrt.LK_LOCK if blocking else msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                if not blocking:
                    raise BlockingIOError(str(exc)) from exc
                raise
            try:
                yield
            finally:
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX if blocking else fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                yield
            finally:
                fcntl.flock(file, fcntl.LOCK_UN)


def active_application():
    if sys.platform == 'win32':
        return _windows_active_application()
    return {'available': False}


def _windows_active_application():
    import ctypes
    from ctypes import wintypes

    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return {'available': False}
    title = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, title, len(title))
    class_name = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, class_name, len(class_name))
    if class_name.value.casefold() == 'chassie-overlay' or title.value.startswith('Chassie'):
        return {'available': False, 'overlay_focused': True}
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    process = kernel32.OpenProcess(0x1000, False, pid.value)
    if not process:
        return {'available': bool(title.value), 'app': title.value[:100]} if title.value else {'available': False}
    try:
        path = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(path))
        if not kernel32.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size)):
            return {'available': bool(title.value), 'app': title.value[:100]} if title.value else {'available': False}
        app = PureWindowsPath(path.value).stem or title.value[:100]
        return {'available': bool(app), 'app': app}
    finally:
        kernel32.CloseHandle(process)


def capture_screen_frame():
    if sys.platform == 'win32':
        return _windows_screen_capture()
    raise RuntimeError('Native screen capture is only available on Windows')


def _windows_screen_capture():
    import cv2
    import numpy as np
    from PIL import ImageGrab

    image = ImageGrab.grab(all_screens=True)
    frame = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
    if frame is None:
        raise RuntimeError('Desktop capture returned no image')
    title = _windows_window_title()
    return frame, title


def _windows_window_title():
    import ctypes

    title = ctypes.create_unicode_buffer(512)
    ctypes.windll.user32.GetWindowTextW(ctypes.windll.user32.GetForegroundWindow(), title, len(title))
    return title.value[:300]


def autohidden_taskbar():
    """(edge, thickness in device px) of an auto-hidden Windows taskbar, else None.

    Windows leaves the work area at full screen then, so the overlay would sit under the bar when it slides in.
    """
    if sys.platform != 'win32':
        return None
    import ctypes
    from ctypes import wintypes

    class AppBarData(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.DWORD), ('hWnd', wintypes.HWND), ('uCallbackMessage', wintypes.UINT),
                    ('uEdge', wintypes.UINT), ('rc', wintypes.RECT), ('lParam', wintypes.LPARAM)]

    data = AppBarData(cbSize=ctypes.sizeof(AppBarData))
    message = ctypes.windll.shell32.SHAppBarMessage
    if not message(4, ctypes.byref(data)) & 1 or not message(5, ctypes.byref(data)):  # ABM_GETSTATE, ABM_GETTASKBARPOS
        return None
    rc = data.rc
    return data.uEdge, (rc.right - rc.left if data.uEdge in (0, 2) else rc.bottom - rc.top)


def ensure_utf8_mode():
    """Windows reads and writes text as cp1252 unless told otherwise; Chassie's files and replies are UTF-8.

    Re-run the entry script once in Python's UTF-8 mode; every child process inherits PYTHONUTF8.
    """
    if sys.platform != 'win32' or sys.flags.utf8_mode:
        return
    import subprocess
    os.environ['PYTHONUTF8'] = '1'
    raise SystemExit(subprocess.call([sys.executable, *sys.argv]))
