"""One window at a time: opening DYS-fr again brings the open one to the front."""
from __future__ import annotations

import os
import threading
from typing import Callable

MUTEX = "DYS-fr-2"      # same name as AppMutex in packaging/v2/windows/installer.iss


class SingleInstance:
    """A named mutex says who came first; a named event asks that one to come to the front.

    The event stays set until somebody waits for it, so a request made while the first program is still
    starting is not lost. DYSFR_INSTANCE gives tests a name of their own.
    """

    def __init__(self, name: str = "") -> None:
        self.first, self._open = True, True
        self._mutex = self._event = None
        if os.name != "nt":
            return
        import ctypes
        from ctypes import wintypes

        self._user = ctypes.WinDLL("user32", use_last_error=True)
        self._kernel = kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.restype = kernel.CreateEventW.restype = wintypes.HANDLE
        kernel.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
        kernel.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.SetEvent.argtypes = kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        name = name or os.environ.get("DYSFR_INSTANCE") or MUTEX
        ctypes.set_last_error(0)
        self._mutex = kernel.CreateMutexW(None, False, f"Local\\{name}")
        self.first = ctypes.get_last_error() != 183                     # ERROR_ALREADY_EXISTS
        self._event = kernel.CreateEventW(None, False, False, f"Local\\{name}.focus")

    def ask_first_to_focus(self) -> None:
        """For the second program, just before it ends."""
        if self._event:
            # Only the program the user has just opened may take the foreground, so it hands that right over.
            self._user.AllowSetForegroundWindow(0xFFFFFFFF)             # ASFW_ANY
            self._kernel.SetEvent(self._event)

    def on_focus_request(self, callback: Callable[[], None]) -> None:
        """`callback` runs in its own thread, once per request."""
        def listen() -> None:
            while self._kernel.WaitForSingleObject(self._event, 0xFFFFFFFF) == 0 and self._open:
                callback()

        if self._event:
            threading.Thread(target=listen, name="focus-requests", daemon=True).start()

    def release(self) -> None:
        """Call it as soon as the window starts closing: whoever opens DYS-fr now must get a new window."""
        if self._open and self._mutex:
            self._open = False
            self._kernel.CloseHandle(self._mutex)
            self._kernel.SetEvent(self._event)                          # wakes `listen` up, so that it ends


def bring_to_front(handle: int) -> bool:
    """Restore and focus a window. If Windows refuses, its taskbar button flashes and it returns False."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes

    class Flash(ctypes.Structure):
        _fields_ = [("size", wintypes.UINT), ("window", wintypes.HWND), ("flags", wintypes.DWORD),
                    ("count", wintypes.UINT), ("timeout", wintypes.DWORD)]

    user = ctypes.WinDLL("user32")
    user.GetForegroundWindow.restype = wintypes.HWND
    for function in (user.IsIconic, user.SetForegroundWindow):
        function.argtypes = [wintypes.HWND]
    user.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    if user.IsIconic(handle):
        user.ShowWindow(handle, 9)                                      # SW_RESTORE
    if user.SetForegroundWindow(handle) or user.GetForegroundWindow() == handle:
        return True
    user.FlashWindowEx(ctypes.byref(Flash(ctypes.sizeof(Flash), handle, 0xF, 3, 0)))    # until it gets the focus
    return False
