"""Small operating-system adapters shared by the desktop and workers."""
from contextlib import contextmanager
import os
from pathlib import Path
import sys


@contextmanager
def file_lock(path, *, blocking=True):
    """Hold one byte in *path* as a process-wide lock."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as file:
        file.seek(0)
        if not file.read(1):
            file.seek(0)
            file.write(b'0')
            file.flush()
        file.seek(0)
        if sys.platform == 'win32':
            import msvcrt
            try:
                msvcrt.locking(file.fileno(), 2 if blocking else 1, 1)
            except OSError as exc:
                if not blocking:
                    raise BlockingIOError(str(exc)) from exc
                raise
            try:
                yield
            finally:
                file.seek(0)
                msvcrt.locking(file.fileno(), 0, 1)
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

    user32 = ctypes.windll.user32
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
    process = user32.OpenProcess(0x1000, False, pid.value)
    if not process:
        return {'available': bool(title.value), 'app': title.value[:100]} if title.value else {'available': False}
    try:
        path = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(path))
        if not user32.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size)):
            return {'available': bool(title.value), 'app': title.value[:100]} if title.value else {'available': False}
        app = Path(path.value).stem or title.value[:100]
        return {'available': bool(app), 'app': app}
    finally:
        user32.CloseHandle(process)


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


def configure_windows(overlay, click_through=False):
    """Apply native Windows overlay styles after Qt creates the HWND."""
    if sys.platform != 'win32':
        return
    import ctypes

    hwnd = int(overlay.winId())
    user32 = ctypes.windll.user32
    get_style = getattr(user32, 'GetWindowLongPtrW', user32.GetWindowLongW)
    set_style = getattr(user32, 'SetWindowLongPtrW', user32.SetWindowLongW)
    style = get_style(hwnd, -20)
    style |= 0x00080000 | 0x00000080  # WS_EX_LAYERED | WS_EX_TOOLWINDOW
    if click_through:
        style |= 0x00000020  # WS_EX_TRANSPARENT
    else:
        style &= ~0x00000020
    set_style(hwnd, -20, style)
