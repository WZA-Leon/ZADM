# -*- coding: utf-8 -*-
"""系统托盘图标（Windows，纯 ctypes 实现，不依赖第三方库）

用法：
    tray = TrayIcon('ZADM', callbacks)
    tray.start()        # 在后台线程里跑消息循环
    tray.stop()

callbacks 是一个 {菜单项文字: 回调} 的有序字典；另可提供
    callbacks['__default__']   双击托盘图标时执行
约定所有回调都在托盘线程里被调用，调用方需要自己切回 Tk 主线程
（用 root.after(0, ...) 转发）。
"""

import ctypes
import ctypes.wintypes as wt
import os
import threading

# ---------------------------------------------------------------- Win32 常量
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_COMMAND = 0x0111
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
NIF_INFO = 0x00000010
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x00000010
LR_DEFAULTSIZE = 0x00000040
MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
MF_GRAYED = 0x00000001
MF_CHECKED = 0x00000008
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100
TPM_NONOTIFY = 0x0080
IDI_APPLICATION = 32512
WM_USER = 0x0400
TRAY_CALLBACK_MSG = WM_USER + 20
NIIF_INFO = 0x00000001

user32 = ctypes.WinDLL('user32', use_last_error=True)
shell32 = ctypes.WinDLL('shell32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_void_p, wt.HWND, wt.UINT,
                             wt.WPARAM, wt.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [('style', wt.UINT),
                ('lpfnWndProc', WNDPROC),
                ('cbClsExtra', ctypes.c_int),
                ('cbWndExtra', ctypes.c_int),
                ('hInstance', wt.HINSTANCE),
                ('hIcon', wt.HICON),
                ('hCursor', wt.HANDLE),
                ('hbrBackground', wt.HBRUSH),
                ('lpszMenuName', wt.LPCWSTR),
                ('lpszClassName', wt.LPCWSTR)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [('cbSize', wt.DWORD),
                ('hWnd', wt.HWND),
                ('uID', wt.UINT),
                ('uFlags', wt.UINT),
                ('uCallbackMessage', wt.UINT),
                ('hIcon', wt.HICON),
                ('szTip', wt.WCHAR * 128),
                ('dwState', wt.DWORD),
                ('dwStateMask', wt.DWORD),
                ('szInfo', wt.WCHAR * 256),
                ('uVersion', wt.UINT),
                ('szInfoTitle', wt.WCHAR * 64),
                ('dwInfoFlags', wt.DWORD)]


class GUID(ctypes.Structure):
    _fields_ = [('Data1', wt.DWORD), ('Data2', wt.WORD), ('Data3', wt.WORD),
                ('Data4', ctypes.c_ubyte * 8)]


class MENUITEMINFOW(ctypes.Structure):
    _fields_ = [('cbSize', wt.UINT),
                ('fMask', wt.UINT),
                ('fType', wt.UINT),
                ('fState', wt.UINT),
                ('wID', wt.UINT),
                ('hSubMenu', wt.HMENU),
                ('hbmpChecked', wt.HBITMAP),
                ('hbmpUnchecked', wt.HBITMAP),
                ('dwItemData', ctypes.c_void_p),
                ('dwTypeData', wt.LPWSTR),
                ('cch', wt.UINT),
                ('hbmpItem', wt.HBITMAP)]


MIM_APPLYTOSUBMENUS = 0x80000000
MIIM_ID = 0x00000002
MIIM_STATE = 0x00000001
MIIM_TYPE = 0x00000010
MIIM_FTYPE = 0x00000100
MIIM_STRING = 0x00000040


def _setup_prototypes():
    user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    user32.RegisterClassW.restype = wt.ATOM
    user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR,
                                       wt.DWORD, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_int, wt.HWND,
                                       wt.HMENU, wt.HINSTANCE, ctypes.c_void_p]
    user32.CreateWindowExW.restype = wt.HWND
    user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.DefWindowProcW.restype = ctypes.c_void_p
    user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT,
                                   wt.UINT]
    user32.GetMessageW.restype = wt.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
    user32.DispatchMessageW.restype = ctypes.c_void_p
    user32.DestroyWindow.argtypes = [wt.HWND]
    user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.PostQuitMessage.argtypes = [ctypes.c_int]
    user32.CreatePopupMenu.restype = wt.HMENU
    user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t,
                                   wt.LPCWSTR]
    user32.DestroyMenu.argtypes = [wt.HMENU]
    user32.SetForegroundWindow.argtypes = [wt.HWND]
    user32.TrackPopupMenu.argtypes = [wt.HMENU, wt.UINT, ctypes.c_int,
                                      ctypes.c_int, ctypes.c_int, wt.HWND,
                                      ctypes.c_void_p]
    user32.TrackPopupMenu.restype = ctypes.c_int
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
    user32.LoadImageW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT,
                                  ctypes.c_int, ctypes.c_int, wt.UINT]
    user32.LoadImageW.restype = wt.HANDLE
    user32.LoadIconW.argtypes = [wt.HINSTANCE, ctypes.c_void_p]
    user32.LoadIconW.restype = wt.HICON
    user32.DestroyIcon.argtypes = [wt.HICON]
    user32.InsertMenuItemW.argtypes = [wt.HMENU, wt.UINT, wt.BOOL,
                                       ctypes.POINTER(MENUITEMINFOW)]
    shell32.Shell_NotifyIconW.argtypes = [wt.DWORD,
                                          ctypes.POINTER(NOTIFYICONDATAW)]
    kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wt.HMODULE


_setup_prototypes()


class TrayIcon:
    """Windows 托盘图标

    回调签名统一为 () -> None，在主线程以外执行，调用方自行切回 Tk 线程。
    items: [(文字, 回调), ...]，文字为 None 时渲染一条分隔线。
    """

    def __init__(self, tooltip='ZADM', items=None, icon_path=None,
                 on_activate=None):
        self.tooltip = tooltip[:127]
        self.items = list(items or [])
        self.icon_path = icon_path
        self.on_activate = on_activate
        self.hwnd = None
        self.hicon = None
        self._thread = None
        self._wndproc = None       # 必须保持引用，否则回调会被 GC
        self._class = 'ZADM_TrayIcon_Window_%d' % os.getpid()
        self._ready = threading.Event()
        self._error = None

    # ---------------- 生命周期 ----------------
    def start(self):
        """启动托盘线程；失败时返回 False 并记录 self._error"""
        if self._thread is not None:
            return True
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, name='zadm-tray',
                                        daemon=True)
        self._thread.start()
        self._ready.wait(3.0)
        return self._error is None and self.hwnd is not None

    @property
    def error(self):
        return self._error

    def stop(self):
        """删除托盘图标并退出消息循环"""
        hwnd = self.hwnd
        if hwnd:
            try:
                user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            except OSError:
                pass
        self._thread = None
        self.hwnd = None

    # ---------------- 线程内部 ----------------
    def _run(self):
        try:
            self._create_window()
            self._add_icon()
            self._ready.set()
            self._pump()
        except Exception as exc:          # noqa: BLE001 - 任何失败都不能拖垮主程序
            self._error = str(exc)
            self._ready.set()
        finally:
            self._cleanup()

    def _create_window(self):
        hinst = kernel32.GetModuleHandleW(None)
        self._wndproc = WNDPROC(self._handle_message)
        wc = WNDCLASSW()
        wc.style = 0
        wc.lpfnWndProc = self._wndproc
        wc.cbClsExtra = 0
        wc.cbWndExtra = 0
        wc.hInstance = hinst
        wc.hIcon = None
        wc.hCursor = None
        wc.hbrBackground = None
        wc.lpszMenuName = None
        wc.lpszClassName = self._class
        if not user32.RegisterClassW(ctypes.byref(wc)):
            err = ctypes.get_last_error()
            if err not in (0, 1410):      # 1410: 类已存在（重复创建时忽略）
                raise OSError('RegisterClassW failed: %d' % err)
        self.hwnd = user32.CreateWindowExW(0, self._class, 'ZADM Tray', 0,
                                           0, 0, 0, 0, None, None, hinst, None)
        if not self.hwnd:
            raise OSError('CreateWindowExW failed: %d' % ctypes.get_last_error())

    def _load_icon(self):
        if self.icon_path and os.path.exists(self.icon_path):
            handle = user32.LoadImageW(None, self.icon_path, IMAGE_ICON, 0, 0,
                                       LR_LOADFROMFILE | LR_DEFAULTSIZE)
            if handle:
                return handle, True
        return user32.LoadIconW(None, ctypes.c_void_p(IDI_APPLICATION)), False

    def _add_icon(self):
        self.hicon, self._icon_owned = self._load_icon()
        nid = self._make_nid()
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = TRAY_CALLBACK_MSG
        nid.hIcon = self.hicon
        nid.szTip = self.tooltip
        if not shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)):
            raise OSError('Shell_NotifyIconW(NIM_ADD) failed: %d'
                          % ctypes.get_last_error())

    def _make_nid(self):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        return nid

    def set_tooltip(self, text):
        """更新鼠标悬停提示（可从任意线程调用）"""
        self.tooltip = text[:127]
        if not self.hwnd:
            return
        try:
            nid = self._make_nid()
            nid.uFlags = NIF_TIP
            nid.szTip = self.tooltip
            shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))
        except OSError:
            pass

    def notify(self, title, message):
        """弹一条气泡提示（可用时）"""
        if not self.hwnd:
            return
        try:
            nid = self._make_nid()
            nid.uFlags = NIF_INFO
            nid.szInfo = str(message)[:255]
            nid.szInfoTitle = str(title)[:63]
            nid.dwInfoFlags = NIIF_INFO
            shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))
        except OSError:
            pass

    def _pump(self):
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _cleanup(self):
        if self.hwnd:
            try:
                nid = self._make_nid()
                shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
            except OSError:
                pass
        if getattr(self, '_icon_owned', False) and self.hicon:
            try:
                user32.DestroyIcon(self.hicon)
            except OSError:
                pass
            self.hicon = None

    # ---------------- 回调 ----------------
    def _handle_message(self, hwnd, msg, wparam, lparam):
        try:
            if msg == TRAY_CALLBACK_MSG:
                event = lparam & 0xFFFF
                if event in (WM_LBUTTONDBLCLK, WM_LBUTTONUP):
                    if self.on_activate:
                        self.on_activate()
                elif event == WM_RBUTTONUP:
                    self._show_menu()
                return 0
            if msg in (WM_CLOSE, WM_DESTROY):
                if msg == WM_CLOSE:
                    user32.DestroyWindow(hwnd)
                    return 0
                user32.PostQuitMessage(0)
                return 0
        except Exception:                 # noqa: BLE001
            pass
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _show_menu(self):
        menu = user32.CreatePopupMenu()
        if not menu:
            return
        index = 0
        mapping = {}
        try:
            for entry in self.items:
                text, callback = entry
                if text is None:
                    user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
                    continue
                index += 1
                state = MF_STRING
                if callback is None:
                    state |= MF_GRAYED
                user32.AppendMenuW(menu, state, index, text)
                mapping[index] = callback

            pt = wt.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetForegroundWindow(self.hwnd)
            chosen = user32.TrackPopupMenu(
                menu, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY,
                pt.x, pt.y, 0, self.hwnd, None)
            if chosen and chosen in mapping and mapping[chosen]:
                mapping[chosen]()
        finally:
            user32.DestroyMenu(menu)
