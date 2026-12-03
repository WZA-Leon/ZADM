# -*- coding: utf-8 -*-
"""桌面浮窗：一个 48×48 的快捷按钮，显示主程序图标

· 左键单击 —— 弹出无边框快捷点名浮层（回调由 main.py 注入）
· 左键拖动 —— 移动按钮位置（不做位置记忆，重启回到默认位）
· 右键    —— 弹出右键菜单（菜单项由 main.py 注入）
· 图标来自 data/zadm.ico；取不到图形时退回「点」字，保证永远有东西显示
"""

import base64
import struct
import tkinter as tk

SIZE = 48                     # 按钮边长（像素）
DRAG_THRESHOLD = 3            # 超过这个位移就算拖动，不再当成单击
DEFAULT_ACCENT = '#1b86bd'
GLYPH_COLOR = '#ffffff'
PNG_SIG = b'\x89PNG\r\n\x1a\n'


# ---------------- 颜色工具 ----------------
def _normalize_hex(color):
    """把 #abc / #aabbcc 统一成 #rrggbb，非法值返回 None"""
    if not isinstance(color, str):
        return None
    text = color.strip().lstrip('#')
    if len(text) == 3:
        text = ''.join(ch * 2 for ch in text)
    if len(text) != 6:
        return None
    try:
        int(text, 16)
    except ValueError:
        return None
    return '#' + text.lower()


def _hex_rgb(color):
    text = _normalize_hex(color) or DEFAULT_ACCENT
    return (int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16))


def _mix(color_a, color_b, k):
    """按比例混合两个颜色（k=0 取 a，k=1 取 b）"""
    a = _normalize_hex(color_a)
    b = _normalize_hex(color_b)
    if a is None or b is None:
        return a or b or DEFAULT_ACCENT
    try:
        k = max(0.0, min(1.0, float(k)))
    except (TypeError, ValueError):
        k = 0.0
    out = []
    for i in (1, 3, 5):
        ca = int(a[i:i + 2], 16)
        cb = int(b[i:i + 2], 16)
        out.append(int(round(ca + (cb - ca) * k)))
    return '#%02x%02x%02x' % tuple(out)


# ---------------- 图标加载 ----------------
def _ico_png_bytes(path):
    """从 .ico 里取出面积最大的一帧内嵌 PNG；没有 PNG 帧返回 None"""
    if not path:
        return None
    try:
        with open(path, 'rb') as handle:
            data = handle.read()
    except OSError:
        return None
    if len(data) < 22:
        return None
    try:
        _reserved, kind, count = struct.unpack_from('<HHH', data, 0)
    except struct.error:
        return None
    if kind != 1 or not count:
        return None
    best = None
    for index in range(count):
        try:
            width, height, _colors, _r, _planes, _bpp, size, offset = \
                struct.unpack_from('<BBBBHHII', data, 6 + index * 16)
        except struct.error:
            break
        blob = data[offset:offset + size]
        if blob[:8] != PNG_SIG:
            continue
        area = (width or 256) * (height or 256)
        if best is None or area > best[0]:
            best = (area, blob)
    return best[1] if best else None


def _resample_png(png_bytes, size, background):
    """把 PNG 缩放到 size×size 并铺在 background 上（需要 Pillow，缺失返回 None）"""
    try:
        import io

        from PIL import Image
    except Exception:              # noqa: BLE001 - 没有 Pillow 就走兜底路径
        return None
    try:
        image = Image.open(io.BytesIO(png_bytes)).convert('RGBA')
        resample = getattr(Image, 'LANCZOS', None) or Image.BICUBIC
        image = image.resize((size, size), resample)
        canvas = Image.new('RGBA', (size, size), tuple(background) + (255,))
        canvas.alpha_composite(image)
        buffer = io.BytesIO()
        canvas.convert('RGB').save(buffer, 'PNG')
        return buffer.getvalue()
    except Exception:              # noqa: BLE001
        return None


def _fit_photo(photo, size):
    """没有 Pillow 时的整数缩放兜底：把图片尽量凑到 size 附近"""
    try:
        while photo.width() > size * 2:
            photo = photo.subsample(2)
        if photo.width() > size:
            factor = int(round(photo.width() / float(size)))
            if factor > 1:
                photo = photo.subsample(factor)
        elif 0 < photo.width() < size:
            factor = int(round(size / float(photo.width())))
            if factor > 1:
                photo = photo.zoom(factor)
    except tk.TclError:
        return photo
    return photo


# ---------------- 浮窗按钮 ----------------
class FloatButton:
    """桌面上的 48×48 方形按钮

    · on_command()            左键单击（未拖动）时触发
    · on_menu(x_root, y_root) 右键时触发，由调用方弹菜单
    · set_palette(palette)    跟随主题换色（图标会按新底色重新合成）
    """

    SIZE = SIZE

    def __init__(self, master, palette=None, glyph='点', icon_path=None,
                 on_command=None, on_menu=None):
        self.master = master
        self.on_command = on_command
        self.on_menu = on_menu
        self.glyph = glyph or '点'
        self.icon_path = icon_path
        self.alive = True

        self._press_xy = None
        self._moved = False
        self._hovered = False
        self._icon_png = _ico_png_bytes(icon_path)
        self.icon_photo = None

        self.accent = DEFAULT_ACCENT
        self._read_palette(palette)

        self.win = tk.Toplevel(master)
        self.win.withdraw()
        self.win.overrideredirect(True)
        try:
            self.win.attributes('-topmost', True)
            # 不进任务栏、不抢焦点
            self.win.attributes('-toolwindow', True)
        except tk.TclError:
            pass

        self.canvas = tk.Canvas(self.win, width=self.SIZE, height=self.SIZE,
                                bg=self.accent, highlightthickness=0, bd=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self._build_icon()
        self._draw()
        self._bind_events()

    # ---------------- 外观 ----------------
    def _read_palette(self, palette):
        """从主题调色板取强调色；取不到就用内置默认色"""
        data = palette if isinstance(palette, dict) else {}
        accent = _normalize_hex(data.get('accent')) or DEFAULT_ACCENT
        self.accent = accent
        self.hover_accent = _mix(accent, '#ffffff', 0.30)

    def _build_icon(self):
        """把 .ico 合成成 48×48 的位图；失败则 photo 为 None（改画「点」字）"""
        self.icon_photo = None
        if not self._icon_png:
            return
        background = _hex_rgb(self.accent)
        data = _resample_png(self._icon_png, self.SIZE, background)
        try:
            if data:
                self.icon_photo = tk.PhotoImage(
                    data=base64.b64encode(data).decode('ascii'))
            else:
                photo = tk.PhotoImage(
                    data=base64.b64encode(self._icon_png).decode('ascii'))
                self.icon_photo = _fit_photo(photo, self.SIZE)
        except tk.TclError:
            self.icon_photo = None

    def _font(self):
        size = max(10, int(self.SIZE * 0.32))
        return ('微软雅黑', size, 'bold')

    def _color(self):
        # 有图标时整块都是图标，悬停不再换底色（否则会露出边）
        if self.icon_photo is not None:
            return self.accent
        return self.hover_accent if self._hovered else self.accent

    def _draw(self):
        """整块方形底色 + 图标（或兜底的「点」字）"""
        try:
            color = self._color()
            self.canvas.configure(bg=color, width=self.SIZE, height=self.SIZE)
            self.win.configure(bg=color)
            self.canvas.delete('all')
            self.canvas.create_rectangle(0, 0, self.SIZE, self.SIZE,
                                         fill=color, outline=color)
            if self.icon_photo is not None:
                self.canvas.create_image(self.SIZE // 2, self.SIZE // 2,
                                         image=self.icon_photo)
            else:
                self.canvas.create_text(self.SIZE // 2, self.SIZE // 2,
                                        text=self.glyph, fill=GLYPH_COLOR,
                                        font=self._font())
        except tk.TclError:
            pass

    def set_palette(self, palette):
        """主题切换后刷新配色，并按新底色重新合成图标"""
        self._read_palette(palette)
        self._build_icon()
        self._draw()

    def set_glyph(self, glyph):
        self.glyph = glyph or '点'
        self._draw()

    # ---------------- 事件 ----------------
    def _bind_events(self):
        for widget in (self.win, self.canvas):
            widget.bind('<Button-1>', self._on_press)
            widget.bind('<B1-Motion>', self._on_drag)
            widget.bind('<ButtonRelease-1>', self._on_release)
            widget.bind('<Button-3>', self._on_menu)
            widget.bind('<Enter>', self._on_enter)
            widget.bind('<Leave>', self._on_leave)

    def _on_enter(self, event=None):
        if self._hovered:
            return
        self._hovered = True
        self._draw()

    def _on_leave(self, event=None):
        if not self._hovered:
            return
        self._hovered = False
        self._draw()

    def _on_press(self, event):
        self._moved = False
        try:
            self._press_xy = (event.x_root, event.y_root,
                              self.win.winfo_x(), self.win.winfo_y())
        except tk.TclError:
            self._press_xy = None
        return 'break'

    def _on_drag(self, event):
        if not self._press_xy:
            return 'break'
        x0, y0, win_x, win_y = self._press_xy
        dx = event.x_root - x0
        dy = event.y_root - y0
        if not self._moved and (abs(dx) > DRAG_THRESHOLD or
                                abs(dy) > DRAG_THRESHOLD):
            self._moved = True
        if self._moved:
            try:
                self.win.geometry('+%d+%d' % (win_x + dx, win_y + dy))
            except tk.TclError:
                pass
        return 'break'

    def _on_release(self, event):
        moved = self._moved
        self._press_xy = None
        self._moved = False
        if not moved:
            self._fire()
        return 'break'

    def _on_menu(self, event):
        if self.on_menu is None:
            return 'break'
        try:
            self.on_menu(event.x_root, event.y_root)
        except tk.TclError:
            pass
        return 'break'

    def _fire(self):
        if self.on_command is None:
            return
        try:
            self.on_command()
        except tk.TclError:
            pass

    # ---------------- 显示控制 ----------------
    def place_default(self):
        """默认位置：屏幕右侧、垂直居中（不记忆用户拖动的位置）"""
        try:
            screen_w = self.win.winfo_screenwidth()
            screen_h = self.win.winfo_screenheight()
            x = max(0, screen_w - self.SIZE - 40)
            y = max(0, (screen_h - self.SIZE) // 2)
            self.win.geometry('%dx%d+%d+%d' % (self.SIZE, self.SIZE, x, y))
        except tk.TclError:
            pass

    def show(self):
        try:
            if not self.win.winfo_exists():
                return
            self._draw()
            self.win.deiconify()
            self.win.attributes('-topmost', True)
            self.win.lift()
        except tk.TclError:
            pass

    def hide(self):
        try:
            self.win.withdraw()
        except tk.TclError:
            pass

    def is_visible(self):
        try:
            return (bool(self.win.winfo_exists()) and
                    self.win.state() != 'withdrawn')
        except tk.TclError:
            return False

    def toggle(self):
        if self.is_visible():
            self.hide()
            return False
        self.show()
        return True

    def destroy(self):
        self.alive = False
        try:
            self.win.destroy()
        except tk.TclError:
            pass
