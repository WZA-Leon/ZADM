# -*- coding: utf-8 -*-
"""ZADM 设置窗口

· 入口密码：由用户自行设置（首次打开时设置，之后每次进入需输入）
· 抽选设置：不重复模式 / 每轮抽取人数 / 姓名滚动频率
· 概率设置：自动均衡开关、均衡强度、重置历史、平均概率展示
· 特定人物概率：独立密码（tr520）解锁，手动概率优先于平均 / 均衡
"""

import tkinter as tk
from tkinter import messagebox, ttk

import name_manager
import zadm_bibibobo
import zadm_config as cfg
import zadm_tts
import zadm_theme as themes

# ---------------------------------------------------------------- 主题（与名单管理窗口一致）
BG = '#f4f8fd'
PANEL = '#ffffff'
FIELD = '#f8fbff'
BORDER = '#d5e3f0'
TEXT = '#22313f'
MUTED = '#5a6f88'
ACCENT = '#1b86bd'
ACCENT_DARK = '#15678f'
GREEN = '#2e9e6b'
GREEN_HOVER = '#38b57c'
RED = '#d1495b'
RED_HOVER = '#e05b6d'
DIM = '#e6f1fb'
DIM_HOVER = '#d5e6f6'

TITLE_FONT = ('华文中宋', 16, 'bold')
BODY_FONT = ('微软雅黑', 10)
SMALL_FONT = ('微软雅黑', 9)

ICON_PATH = cfg.icon_path()


def _rgb(color):
    color = color.lstrip('#')
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def _mix(c1, c2, k):
    k = max(0.0, min(1.0, k))
    a, b = _rgb(c1), _rgb(c2)
    return '#%02x%02x%02x' % tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


# ---------------------------------------------------------------- 扁平按钮
class FlatButton(tk.Button):
    def __init__(self, master, base, hover, **kwargs):
        if 'fg' not in kwargs:
            lum = sum(_rgb(base)) / 3.0
            kwargs['fg'] = '#ffffff' if lum < 150 else TEXT
        kwargs.setdefault('font', BODY_FONT)
        kwargs.setdefault('relief', 'flat')
        kwargs.setdefault('bd', 0)
        kwargs.setdefault('cursor', 'hand2')
        kwargs.setdefault('activebackground', hover)
        kwargs.setdefault('activeforeground', kwargs['fg'])
        kwargs.setdefault('highlightthickness', 0)
        kwargs.setdefault('padx', 12)
        kwargs.setdefault('pady', 5)
        tk.Button.__init__(self, master, bg=base, **kwargs)
        self._base = base
        self._hover = hover
        self._t = 0.0
        self._target = 0.0
        self._job = None
        self.bind('<Enter>', self._on_enter)
        self.bind('<Leave>', self._on_leave)

    def _on_enter(self, event=None):
        self._go(1.0)

    def _on_leave(self, event=None):
        self._go(0.0)

    def _go(self, target):
        self._target = target
        if self._job is None:
            self._step()

    def _step(self):
        self._t += (self._target - self._t) * 0.3
        if abs(self._target - self._t) < 0.02:
            self._t = self._target
            self._job = None
        else:
            try:
                self._job = self.after(16, self._step)
            except tk.TclError:
                self._job = None
                return
        try:
            self.configure(bg=_mix(self._base, self._hover, self._t))
        except tk.TclError:
            self._job = None


# ---------------------------------------------------------------- 密码对话框
class _PasswordDialog(tk.Toplevel):
    def __init__(self, parent, title, prompt, confirm=False,
                 ok_text='确定', hint=''):
        tk.Toplevel.__init__(self, parent)
        self.withdraw()
        self.result = None
        self.title(title)
        self.configure(bg=PANEL)
        self.resizable(False, False)
        self.transient(parent)

        box = tk.Frame(self, bg=PANEL)
        box.pack(fill=tk.BOTH, expand=True, padx=20, pady=16)

        tk.Label(box, text=prompt, bg=PANEL, fg=TEXT, font=BODY_FONT,
                 wraplength=330, justify=tk.LEFT).pack(anchor=tk.W)
        if hint:
            tk.Label(box, text=hint, bg=PANEL, fg=MUTED, font=SMALL_FONT,
                     wraplength=330, justify=tk.LEFT).pack(anchor=tk.W, pady=(4, 0))

        self.entries = []
        tk.Label(box, text='密码', bg=PANEL, fg=MUTED, font=SMALL_FONT).pack(
            anchor=tk.W, pady=(10, 2))
        first = self._entry(box)
        self.entries.append(first)
        if confirm:
            tk.Label(box, text='确认密码', bg=PANEL, fg=MUTED, font=SMALL_FONT).pack(
                anchor=tk.W, pady=(8, 2))
            self.entries.append(self._entry(box))

        row = tk.Frame(box, bg=PANEL)
        row.pack(fill=tk.X, pady=(14, 0))
        FlatButton(row, GREEN, GREEN_HOVER, text=ok_text, command=self._ok,
                   width=8).pack(side=tk.RIGHT)
        FlatButton(row, DIM, DIM_HOVER, text='取消', command=self._cancel,
                   width=6).pack(side=tk.RIGHT, padx=(0, 8))

        self.bind('<Return>', lambda e: self._ok())
        self.bind('<Escape>', lambda e: self._cancel())
        self.protocol('WM_DELETE_WINDOW', self._cancel)

        self.update_idletasks()
        try:
            px, py = parent.winfo_rootx(), parent.winfo_rooty()
            pw, ph = parent.winfo_width(), parent.winfo_height()
            w, h = self.winfo_reqwidth(), self.winfo_reqheight()
            self.geometry('+%d+%d' % (px + (pw - w) // 2, py + (ph - h) // 3))
        except tk.TclError:
            pass
        self.deiconify()
        self.grab_set()
        first.focus_set()
        self.wait_window(self)

    def _entry(self, master):
        e = tk.Entry(master, font=('微软雅黑', 11), bg=FIELD, fg=TEXT, show='●',
                     insertbackground=ACCENT, relief=tk.FLAT, bd=0,
                     highlightthickness=1, highlightbackground=BORDER,
                     highlightcolor=ACCENT, width=24)
        e.pack(fill=tk.X, ipady=5)
        return e

    def _ok(self, event=None):
        self.result = [e.get() for e in self.entries]
        self.destroy()

    def _cancel(self, event=None):
        self.result = None
        self.destroy()


def ask_password(parent, title='需要密码', prompt='请输入密码',
                 confirm=False, ok_text='确定', hint=''):
    """弹出密码框，返回输入的密码（取消返回 None）"""
    dlg = _PasswordDialog(parent, title, prompt, confirm=confirm,
                          ok_text=ok_text, hint=hint)
    if dlg.result is None:
        return None
    return dlg.result[0]


def setup_password(parent, title='设置密码', prompt='首次使用设置界面，请设置一个密码'):
    """首次设置密码：两次输入需一致"""
    while True:
        dlg = _PasswordDialog(parent, title, prompt, confirm=True,
                              ok_text='设置', hint='密码至少 2 个字符')
        if dlg.result is None:
            return None
        first, second = dlg.result
        if len(first) < 2:
            messagebox.showwarning('密码太短', '密码至少需要 2 个字符。', parent=parent)
            continue
        if first != second:
            messagebox.showwarning('两次输入不一致', '两次输入的密码不一致，请重新设置。',
                                   parent=parent)
            continue
        return first


def _check_access(parent):
    """进入设置界面的密码校验

    · 密码保护已关闭（用户主动清空过）→ 直接进入
    · 还没设置过密码 → 引导设置
    · 已设置 → 输入校验（最多 3 次）
    """
    settings = cfg.load_settings()
    if not settings.get('password_protected', True):
        return True
    if not cfg.has_password(settings):
        password = setup_password(parent)
        if password is None:
            return False
        cfg.set_password(settings, password)
        settings['password_protected'] = True
        cfg.save_settings(settings)
        messagebox.showinfo('设置成功', '密码已设置，请牢记。下次进入设置界面需要输入该密码。',
                            parent=parent)
        return True

    for _ in range(3):
        password = ask_password(parent, title='进入设置',
                                prompt='请输入设置密码',
                                hint='密码由你在首次使用设置界面时设置')
        if password is None:
            return False
        if cfg.verify_password(settings, password):
            return True
        messagebox.showerror('密码错误', '密码不正确，请重试。', parent=parent)
    return False


def _verify_manual_password(parent):
    """特定人物概率区域的独立密码（tr520）"""
    for _ in range(3):
        password = ask_password(parent, title='特定人物概率',
                                prompt='该区域受密码保护，请输入密码',
                                hint='密码区分大小写')
        if password is None:
            return False
        if password == cfg.MANUAL_PASSWORD:
            return True
        messagebox.showerror('密码错误', '密码不正确，请重试。', parent=parent)
    return False


# ---------------------------------------------------------------- 设置窗口
class SettingsWindow:
    def __init__(self, master, app):
        self.master = master
        self.app = app
        self.settings = cfg.load_settings()
        self.names = list(app.names)
        self.manual_unlocked = False
        self.current_tab = 'general'
        self.tabs = {}
        self.tab_buttons = {}
        self.manual_rows = []

        self._build()
        self.master.protocol('WM_DELETE_WINDOW', self.close)
        self.select_tab('general')

    # ---------------- 界面骨架 ----------------
    def _build(self):
        m = self.master
        m.configure(bg=BG)
        m.title('ZADM 设置')
        m.geometry('840x680')
        m.minsize(780, 620)
        try:
            m.iconbitmap(ICON_PATH)
        except Exception:
            pass

        header = tk.Frame(m, bg=BG)
        header.pack(fill=tk.X, padx=20, pady=(16, 6))
        tk.Label(header, text='设置', bg=BG, fg=TEXT, font=TITLE_FONT).pack(side=tk.LEFT)
        tk.Label(header, text='关闭窗口时也会自动保存',
                 bg=BG, fg=MUTED, font=SMALL_FONT).pack(side=tk.RIGHT)

        tabbar = tk.Frame(m, bg=BG)
        tabbar.pack(fill=tk.X, padx=20)
        for key, text in (('general', '抽选设置'), ('names', '名单管理'),
                          ('prob', '概率设置'),
                          ('manual', '特定人物概率'), ('appearance', '外观主题'),
                          ('security', '安全')):
            btn = tk.Button(tabbar, text=text, font=BODY_FONT, bd=0,
                            relief=tk.FLAT, cursor='hand2', padx=16, pady=7,
                            bg=DIM, fg=MUTED, activebackground=DIM_HOVER,
                            activeforeground=TEXT, highlightthickness=0,
                            command=lambda k=key: self.select_tab(k))
            btn.pack(side=tk.LEFT, padx=(0, 8))
            self.tab_buttons[key] = btn

        body_wrap = tk.Frame(m, bg=BG)
        body_wrap.pack(fill=tk.BOTH, expand=True, padx=20, pady=(10, 0))
        self.body_canvas = tk.Canvas(body_wrap, bg=BG, highlightthickness=0, bd=0)
        self.body_scroll = tk.Scrollbar(body_wrap, orient=tk.VERTICAL,
                                        command=self.body_canvas.yview)
        self.body_canvas.configure(yscrollcommand=self.body_scroll.set)
        self.body_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.body = tk.Frame(self.body_canvas, bg=BG)
        self._body_window = self.body_canvas.create_window(
            (0, 0), window=self.body, anchor='nw')
        self.body.bind('<Configure>', self._on_body_configure)
        self.body_canvas.bind('<Configure>', self._on_canvas_configure)

        self.tabs['general'] = self._build_general(self.body)
        self.tabs['names'] = self._build_names(self.body)
        self.tabs['prob'] = self._build_probability(self.body)
        self.tabs['manual'] = self._build_manual(self.body)
        self.tabs['appearance'] = self._build_appearance(self.body)
        self.tabs['security'] = self._build_security(self.body)

        footer = tk.Frame(m, bg=BG)
        footer.pack(fill=tk.X, padx=20, pady=12)
        FlatButton(footer, GREEN, GREEN_HOVER, text='保存并生效',
                   command=lambda: self.save_and_apply(notify=True),
                   width=12).pack(side=tk.LEFT)
        FlatButton(footer, DIM, DIM_HOVER, text='关闭',
                   command=self.close, width=8).pack(side=tk.LEFT, padx=(8, 0))
        self.tip_label = tk.Label(footer, text='', bg=BG, fg=GREEN, font=SMALL_FONT)
        self.tip_label.pack(side=tk.RIGHT)

    def _on_body_configure(self, event=None):
        try:
            self.body_canvas.configure(scrollregion=self.body_canvas.bbox('all'))
        except tk.TclError:
            pass
        self._sync_scrollbar()

    def _on_canvas_configure(self, event):
        try:
            self.body_canvas.itemconfigure(self._body_window, width=event.width)
        except tk.TclError:
            pass
        self._sync_scrollbar()

    def _sync_scrollbar(self):
        """内容装得下就藏起滚动条，装不下才显示"""
        try:
            need = self.body.winfo_reqheight() > self.body_canvas.winfo_height() + 1
            if need:
                self.body_scroll.pack(side=tk.RIGHT, fill=tk.Y)
            else:
                self.body_scroll.pack_forget()
                self.body_canvas.yview_moveto(0.0)
        except tk.TclError:
            pass

    def _bind_wheel(self, widget):
        """给页签内的所有控件挂上滚轮，避免鼠标在标签上时滚不动"""
        try:
            widget.bind('<MouseWheel>', self._on_wheel, add='+')
            for child in widget.winfo_children():
                self._bind_wheel(child)
        except tk.TclError:
            pass

    def _on_wheel(self, event):
        try:
            if not self.body_scroll.winfo_ismapped():
                return
            self.body_canvas.yview_scroll(int(-event.delta / 120) or -1, 'units')
        except tk.TclError:
            pass

    def select_tab(self, key):
        for k, frame in self.tabs.items():
            if k == key:
                frame.pack(fill=tk.BOTH, expand=True)
            else:
                frame.pack_forget()
        for k, btn in self.tab_buttons.items():
            if k == key:
                btn.configure(bg=PANEL, fg=ACCENT_DARK,
                              font=('微软雅黑', 10, 'bold'))
            else:
                btn.configure(bg=DIM, fg=MUTED, font=BODY_FONT)
        self.current_tab = key
        frame = self.tabs.get(key)
        if frame is not None:
            self._bind_wheel(frame)
            try:
                self.body_canvas.yview_moveto(0.0)
            except tk.TclError:
                pass
        self._sync_scrollbar()
        if key == 'names':
            self._refresh_name_list()
        elif key == 'prob':
            self._refresh_stats()
        elif key == 'appearance':
            self._refresh_theme_buttons()
        elif key == 'security':
            self._refresh_security_state()

    # ---------------- 通用小部件 ----------------
    def _panel(self, master, title, hint=''):
        wrap = tk.Frame(master, bg=BG)
        wrap.pack(fill=tk.X)
        card = tk.Frame(wrap, bg=PANEL, highlightthickness=1,
                        highlightbackground=BORDER)
        card.pack(fill=tk.X, pady=(0, 12))
        tk.Label(card, text=title, bg=PANEL, fg=TEXT,
                 font=('微软雅黑', 11, 'bold')).pack(anchor=tk.W,
                                                    padx=14, pady=(12, 2))
        if hint:
            tk.Label(card, text=hint, bg=PANEL, fg=MUTED, font=SMALL_FONT,
                     wraplength=740, justify=tk.LEFT).pack(anchor=tk.W,
                                                           padx=14, pady=(0, 8))
        return card

    def _check(self, master, text, var):
        return tk.Checkbutton(master, text=text, variable=var, bg=PANEL,
                              fg=TEXT, font=BODY_FONT, activebackground=PANEL,
                              activeforeground=TEXT, selectcolor='#ffffff',
                              bd=0, highlightthickness=0, cursor='hand2',
                              anchor=tk.W, padx=14)

    def _slider(self, master, var, low, high, unit='', step=1):
        row = tk.Frame(master, bg=PANEL)
        row.pack(fill=tk.X, padx=14, pady=(0, 10))
        scale = tk.Scale(row, variable=var, from_=low, to=high, orient=tk.HORIZONTAL,
                         resolution=step, bg=PANEL, fg=TEXT, troughcolor='#dbe9f7',
                         activebackground=ACCENT, highlightthickness=0, bd=1,
                         sliderrelief=tk.RAISED, font=SMALL_FONT, length=400,
                         showvalue=0, sliderlength=18, width=12)
        scale.pack(side=tk.LEFT)
        value_label = tk.Label(row, text=str(var.get()), bg=PANEL, fg=ACCENT_DARK,
                               font=('微软雅黑', 10, 'bold'), width=4, anchor='e')
        value_label.pack(side=tk.LEFT, padx=(10, 0))
        tk.Label(row, text=unit, bg=PANEL, fg=MUTED, font=SMALL_FONT).pack(
            side=tk.LEFT, padx=(6, 0))

        def sync(*_args):
            try:
                value_label.configure(text=str(var.get()))
            except tk.TclError:
                pass

        var.trace_add('write', sync)
        return scale

    def _entry_row(self, master, label, var, width=10, show=None):
        row = tk.Frame(master, bg=PANEL)
        row.pack(fill=tk.X, padx=14, pady=(0, 8))
        tk.Label(row, text=label, bg=PANEL, fg=TEXT, font=BODY_FONT,
                 width=10, anchor=tk.W).pack(side=tk.LEFT)
        entry = tk.Entry(row, textvariable=var, font=BODY_FONT, bg=FIELD, fg=TEXT,
                         insertbackground=ACCENT, relief=tk.FLAT, bd=0, width=width,
                         highlightthickness=1, highlightbackground=BORDER,
                         highlightcolor=ACCENT, show=show)
        entry.pack(side=tk.LEFT, ipady=4)
        return entry

    # ---------------- 抽选设置 ----------------
    def _build_general(self, master):
        frame = tk.Frame(master, bg=BG)
        card = self._panel(frame, '抽选方式',
                           '这些设置会立即影响主界面的抽选行为。')

        self.var_bag = tk.BooleanVar(value=bool(self.settings.get('bag_mode', True)))
        self._check(card, '不重复模式（一轮抽完才重新洗牌，任何人都不会连续两轮被抽中）',
                    self.var_bag).pack(fill=tk.X, pady=(0, 8))

        row = tk.Frame(card, bg=PANEL)
        row.pack(fill=tk.X, padx=14, pady=(0, 10))
        tk.Label(row, text='每轮抽取人数', bg=PANEL, fg=TEXT, font=BODY_FONT).pack(
            side=tk.LEFT)
        max_count = max(1, min(cfg.MAX_DRAW, len(self.names) or 1))
        self.var_count = tk.StringVar(value=str(min(int(self.settings.get('draw_count', 1)),
                                                   max_count)))
        self.count_spin = tk.Spinbox(
            row, from_=1, to=max_count, width=4, textvariable=self.var_count,
            font=BODY_FONT, bg=FIELD, fg=TEXT, bd=0, relief=tk.FLAT,
            highlightthickness=1, highlightbackground=BORDER,
            justify=tk.CENTER, buttonbackground=FIELD)
        self.count_spin.pack(side=tk.LEFT, padx=(12, 8), ipady=2)
        self.general_names_label = tk.Label(
            row, text='人（名单共 %d 人，主界面也可直接调整）' % len(self.names),
            bg=PANEL, fg=MUTED, font=SMALL_FONT)
        self.general_names_label.pack(side=tk.LEFT)

        tk.Label(card, text='姓名滚动频率', bg=PANEL, fg=TEXT, font=BODY_FONT).pack(
            anchor=tk.W, padx=14, pady=(4, 0))
        self.var_speed = tk.IntVar(value=self._interval_to_speed(
            int(self.settings.get('roll_interval', 45))))
        self._slider(card, self.var_speed, 1, 10, '（1 = 慢，10 = 很快）')
        self.speed_label = tk.Label(card, text='', bg=PANEL, fg=MUTED, font=SMALL_FONT)
        self.speed_label.pack(anchor=tk.W, padx=14, pady=(0, 10))
        self.var_speed.trace_add('write', lambda *a: self._update_speed_label())
        self._update_speed_label()

        hint = tk.Frame(frame, bg=PANEL, highlightthickness=1,
                        highlightbackground=BORDER)
        hint.pack(fill=tk.X, pady=(0, 12))
        tk.Label(hint, text='提示：每轮人数越多，主界面的姓名滚动区域会自动变大，'
                            '字号相应缩小；名单人数不足时会自动限制。',
                 bg=PANEL, fg=MUTED, font=SMALL_FONT, wraplength=740,
                 justify=tk.LEFT).pack(anchor=tk.W, padx=14, pady=10)
        return frame

    @staticmethod
    def _interval_to_speed(interval):
        interval = max(10, min(400, interval))
        return max(1, min(10, int(round((160 - interval) / 15.0)) + 1))

    @staticmethod
    def _speed_to_interval(speed):
        speed = max(1, min(10, int(speed)))
        return max(15, 160 - (speed - 1) * 15)

    def _update_speed_label(self):
        try:
            interval = self._speed_to_interval(self.var_speed.get())
            self.speed_label.configure(
                text='当前：约每 %d 毫秒切换一次姓名' % interval)
        except (tk.TclError, ValueError):
            pass

    # ---------------- 概率设置 ----------------
    # ---------------- 名单管理（完整版，内嵌） ----------------
    def _build_names(self, master):
        frame = tk.Frame(master, bg=BG)
        self.names_panel = name_manager.NameManagerPanel(
            frame, cfg.NAMES_PATH, on_change=self._on_names_changed)
        self.names_panel.pack(fill=tk.BOTH, expand=True)
        return frame

    def _on_names_changed(self, names):
        """内嵌名单面板增删后回调：同步人数上限、依赖页签与主界面"""
        self.names = list(names or [])
        self._sync_names_dependents()

    def _sync_names_dependents(self):
        """名单变化后同步人数上限、主界面与两个依赖名单的页签"""
        total = len(self.names)
        limit = max(1, min(cfg.MAX_DRAW, total or 1))
        try:
            self.count_spin.configure(to=limit)
        except (tk.TclError, AttributeError):
            pass
        try:
            current = int(self.var_count.get())
        except (tk.TclError, ValueError):
            current = 1
        if current > limit:
            try:
                self.var_count.set(str(limit))
            except tk.TclError:
                pass
        label = getattr(self, 'general_names_label', None)
        if label is not None:
            try:
                label.configure(text='人（名单共 %d 人，主界面也可直接调整）' % total)
            except tk.TclError:
                pass
        self._rebuild_tab('prob', self._build_probability)
        self._rebuild_tab('manual', self._build_manual)
        try:
            self.app.reload_names()
        except Exception as exc:            # noqa: BLE001 - 主界面同步失败不能拖垮设置
            print('[warn] 同步主界面名单失败：%s' % exc)

    def _rebuild_tab(self, key, builder):
        """重建某个页签（名单变化后概率/手动页需要按新名单重算）"""
        old = self.tabs.get(key)
        container = getattr(old, 'master', None) or self.body
        try:
            if old is not None:
                old.destroy()
        except tk.TclError:
            pass
        frame = builder(container)
        self.tabs[key] = frame
        if self.current_tab == key:
            try:
                frame.pack(fill=tk.BOTH, expand=True)
            except tk.TclError:
                pass
        else:
            try:
                frame.pack_forget()
            except tk.TclError:
                pass

    def _refresh_name_list(self):
        """切到名单页时刷新一次（面板自己会重新读取磁盘）"""
        panel = getattr(self, 'names_panel', None)
        if panel is None:
            return
        try:
            panel.refresh_list()
        except Exception as exc:            # noqa: BLE001
            print('[warn] 刷新名单列表失败：%s' % exc)

    def _build_probability(self, master):
        frame = tk.Frame(master, bg=BG)
        card = self._panel(frame, '自动均衡概率',
                           '根据 data/history.json 中记录的抽取次数动态调整概率，'
                           '抽得越少的人权重越高，避免总是抽到固定的几个人。')

        self.var_balance = tk.BooleanVar(value=bool(self.settings.get('auto_balance', True)))
        self._check(card, '开启自动均衡（关闭后所有人概率相同）',
                    self.var_balance).pack(fill=tk.X, pady=(0, 6))

        tk.Label(card, text='均衡强度', bg=PANEL, fg=TEXT, font=BODY_FONT).pack(
            anchor=tk.W, padx=14)
        self.var_strength = tk.IntVar(
            value=int(round(float(self.settings.get('balance_strength', 1.0)) * 100)))
        self._slider(card, self.var_strength, 0, 200, '（100% = 标准，越大越向“抽得少的人”倾斜）')

        self.stats_label = tk.Label(card, text='', bg=PANEL, fg=TEXT, font=SMALL_FONT,
                                    justify=tk.LEFT, anchor=tk.W)
        self.stats_label.pack(anchor=tk.W, padx=14)
        self.avg_label = tk.Label(card, text='', bg=PANEL, fg=MUTED, font=SMALL_FONT)
        self.avg_label.pack(anchor=tk.W, padx=14, pady=(4, 0))

        actions = tk.Frame(card, bg=PANEL)
        actions.pack(anchor=tk.W, padx=14, pady=(10, 12))
        FlatButton(actions, ACCENT, '#15678f', text='平均所有人概率',
                   command=self._average_all).pack(side=tk.LEFT)
        FlatButton(actions, DIM, DIM_HOVER, text='重置抽取历史',
                   command=self._reset_history).pack(side=tk.LEFT, padx=(8, 0))

        note = tk.Frame(frame, bg=PANEL, highlightthickness=1,
                        highlightbackground=BORDER)
        note.pack(fill=tk.X, pady=(0, 12))
        tk.Label(note, text='优先级：特定人物手动概率（绝对百分比）> 历史均衡 > 平均概率。\n'
                            '例如手动给某人设 20%，则他从 100% 中固定拿走 20%，'
                            '其余人再按均衡规则分配剩下的 80%。',
                 bg=PANEL, fg=MUTED, font=SMALL_FONT, wraplength=740,
                 justify=tk.LEFT).pack(anchor=tk.W, padx=14, pady=10)
        self._refresh_stats()
        return frame

    def _refresh_stats(self):
        names = self.names
        if not names:
            text = '名单为空'
            avg = '平均概率：—'
        else:
            summary = cfg.history_summary(names)
            if summary['rounds'] == 0:
                text = '尚无抽取记录：所有人概率相同'
            else:
                text = ('已记录抽取 %d 次 · 合计 %d 人次 · 每人平均 %.1f 次'
                        % (summary['rounds'], summary['total'], summary['avg']))
                if summary['max'] > 0:
                    text += ('\n最多：%s（%d 次）   最少：%s（%d 次）'
                             % (summary['max_name'], summary['max'],
                                summary['min_name'], summary['min']))
            avg = ('平均概率：每人 %.2f%%（1/%d）'
                   % (cfg.average_probability(names), len(names)))
        for label, value in ((self.stats_label, text), (self.avg_label, avg)):
            try:
                label.configure(text=value)
            except (tk.TclError, AttributeError):
                pass

    def _reset_history(self):
        if not messagebox.askyesno('重置历史', '确定要清空所有抽取记录吗？\n'
                                               '清空后概率会回到完全平均。',
                                   parent=self.master):
            return
        cfg.reset_history()
        self._refresh_stats()
        self._refresh_manual_probs()
        if hasattr(self.app, 'reload_history'):
            self.app.reload_history()
        self._tip('抽取历史已清空')

    def _average_all(self):
        """一键把所有人的概率恢复为平均：关闭均衡 + 清空手动概率"""
        if not self.names:
            messagebox.showwarning('名单为空', '名单里还没有姓名，无法设置概率。',
                                   parent=self.master)
            return
        self.var_balance.set(False)
        self.settings['auto_balance'] = False
        self.settings['manual_probs'] = {}
        self.collect()
        cfg.save_settings(self.settings)
        if hasattr(self.app, 'apply_settings'):
            self.app.apply_settings()
        self._refresh_stats()
        if self.manual_unlocked and self.manual_rows:
            for _name, var, _label, _row in self.manual_rows:
                var.set('')
            self._refresh_manual_probs()
        avg = cfg.average_probability(self.names)
        self._tip('已保存：所有人概率已平均')
        messagebox.showinfo('已保存',
                            '已将所有人概率设置为平均：每人 %.2f%%。' % avg,
                            parent=self.master)

    # ---------------- 特定人物概率 ----------------
    def _build_manual(self, master):
        frame = tk.Frame(master, bg=BG)
        self.manual_frame = frame
        # 名单变化会重建本页：已解锁时直接回到编辑态，别又显示成锁定
        if getattr(self, 'manual_unlocked', False):
            self._render_manual_editor()
        else:
            self._render_manual_lock()
        return frame

    def _render_manual_lock(self):
        for widget in self.manual_frame.winfo_children():
            widget.destroy()
        card = tk.Frame(self.manual_frame, bg=PANEL, highlightthickness=1,
                        highlightbackground=BORDER)
        card.pack(fill=tk.BOTH, expand=True)
        inner = tk.Frame(card, bg=PANEL)
        inner.pack(expand=True)
        tk.Label(inner, text='🔒', bg=PANEL, fg=MUTED,
                 font=('微软雅黑', 26)).pack(pady=(40, 6))
        tk.Label(inner, text='特定人物概率区域受密码保护', bg=PANEL, fg=TEXT,
                 font=('微软雅黑', 12, 'bold')).pack()
        tk.Label(inner, text='解锁后可为个别人单独设置中签概率，\n手动概率优先于自动均衡 / 平均概率。',
                 bg=PANEL, fg=MUTED, font=SMALL_FONT,
                 justify=tk.CENTER).pack(pady=(6, 14))
        FlatButton(inner, ACCENT, '#15678f', text='解锁编辑',
                   command=self._unlock_manual, width=10).pack(pady=(0, 40))

    def _unlock_manual(self):
        if not _verify_manual_password(self.master):
            return
        self.manual_unlocked = True
        self._render_manual_editor()

    def _lock_manual(self):
        self.manual_unlocked = False
        self._render_manual_lock()

    def _render_manual_editor(self):
        for widget in self.manual_frame.winfo_children():
            widget.destroy()

        head = tk.Frame(self.manual_frame, bg=BG)
        head.pack(fill=tk.X)
        tk.Label(head, text='在“指定概率”里填写百分比（留空 = 按均衡 / 平均计算）',
                 bg=BG, fg=MUTED, font=SMALL_FONT).pack(anchor=tk.W)
        self.manual_sum_label = tk.Label(self.manual_frame, text='', bg=BG, fg=MUTED,
                                         font=SMALL_FONT)
        self.manual_sum_label.pack(anchor=tk.W, pady=(2, 6))

        card = tk.Frame(self.manual_frame, bg=PANEL, highlightthickness=1,
                        highlightbackground=BORDER)
        card.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(card, bg=PANEL, highlightthickness=0, bd=0)
        scroll = tk.Scrollbar(card, orient=tk.VERTICAL, command=canvas.yview)
        inner = tk.Frame(canvas, bg=PANEL)
        window = canvas.create_window((0, 0), window=inner, anchor='nw')
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(6, 0), pady=6)
        inner.bind('<Configure>',
                   lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',
                    lambda e: canvas.itemconfigure(window, width=e.width))
        for seq in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            canvas.bind(seq, lambda e: self._manual_wheel(e, canvas))

        def make_cell(parent, bg, width, text='', font=SMALL_FONT, color=MUTED):
            box = tk.Frame(parent, bg=bg, width=width, height=26)
            box.pack(side=tk.LEFT)
            box.pack_propagate(False)
            if text:
                tk.Label(box, text=text, bg=bg, fg=color, font=font,
                         anchor='w').pack(fill=tk.BOTH, expand=True)
            return box

        header = tk.Frame(inner, bg='#eef4fb')
        header.pack(fill=tk.X)
        make_cell(header, '#eef4fb', 150, '姓名')
        make_cell(header, '#eef4fb', 150, '指定概率 %')
        make_cell(header, '#eef4fb', 130, '当前概率')

        self.manual_rows = []
        probs = cfg.compute_probabilities(self.names, self.settings,
                                          cfg.load_history())
        manual = self.settings.get('manual_probs') or {}
        for index, name in enumerate(self.names):
            bg = '#ffffff' if index % 2 == 0 else '#f8fbff'
            row = tk.Frame(inner, bg=bg)
            row.pack(fill=tk.X)
            make_cell(row, bg, 150, name, font=BODY_FONT, color=TEXT)
            prob_cell = tk.Frame(row, bg=bg, width=150, height=26)
            prob_cell.pack(side=tk.LEFT)
            prob_cell.pack_propagate(False)
            var = tk.StringVar(value=('%.2f' % manual[name]) if name in manual else '')
            entry = tk.Entry(prob_cell, textvariable=var, font=BODY_FONT, bg=FIELD,
                             fg=TEXT, insertbackground=ACCENT, relief=tk.FLAT,
                             bd=0, width=8, justify=tk.CENTER,
                             highlightthickness=1, highlightbackground=BORDER,
                             highlightcolor=ACCENT)
            entry.pack(side=tk.LEFT, padx=(2, 0), ipady=2)
            entry.bind('<KeyRelease>', lambda e: self._refresh_manual_probs())
            pct_cell = tk.Frame(row, bg=bg, width=130, height=26)
            pct_cell.pack(side=tk.LEFT)
            pct_cell.pack_propagate(False)
            pct_label = tk.Label(pct_cell, text=cfg.format_percent(probs.get(name, 0.0)),
                                 bg=bg, fg=MUTED, font=SMALL_FONT, anchor='w')
            pct_label.pack(fill=tk.BOTH, expand=True)
            self.manual_rows.append((name, var, pct_label, row))

        bar = tk.Frame(self.manual_frame, bg=BG)
        bar.pack(fill=tk.X, pady=(8, 0))
        FlatButton(bar, GREEN, GREEN_HOVER, text='应用并保存',
                   command=self._apply_manual).pack(side=tk.LEFT)
        FlatButton(bar, DIM, DIM_HOVER, text='全部清空',
                   command=self._clear_manual).pack(side=tk.LEFT, padx=(8, 0))
        FlatButton(bar, DIM, DIM_HOVER, text='重新上锁',
                   command=self._lock_manual).pack(side=tk.LEFT, padx=(8, 0))
        self._update_manual_sum()

    def _manual_wheel(self, event, canvas):
        if getattr(event, 'delta', 0):
            canvas.yview_scroll(-1 if event.delta > 0 else 1, 'units')
        elif getattr(event, 'num', None) == 4:
            canvas.yview_scroll(-1, 'units')
        elif getattr(event, 'num', None) == 5:
            canvas.yview_scroll(1, 'units')
        return 'break'

    def _read_manual(self):
        """读取输入框里的手动概率，返回 (dict, 合计, 是否有非法值)"""
        probs = {}
        total = 0.0
        bad = []
        for name, var, _, _ in self.manual_rows:
            text = var.get().strip()
            if not text:
                continue
            try:
                value = float(text)
            except ValueError:
                bad.append(name)
                continue
            if value < 0 or value > 100:
                bad.append(name)
                continue
            if value == 0:
                continue
            probs[name] = round(value, 3)
            total += value
        return probs, total, bad

    def _update_manual_sum(self):
        try:
            _, total, bad = self._read_manual()
            text = '手动概率合计：%.2f%%' % total
            color = RED if (total > 100 or bad) else MUTED
            if bad:
                text += '（有 %d 项无效）' % len(bad)
            self.manual_sum_label.configure(text=text, fg=color)
        except (tk.TclError, AttributeError):
            pass

    def _apply_manual(self):
        probs, total, bad = self._read_manual()
        if bad:
            messagebox.showwarning('数值无效',
                                   '以下姓名的概率不是 0~100 之间的数字：\n%s'
                                   % '、'.join(bad[:10]), parent=self.master)
            return
        if total > 100.0001:
            messagebox.showwarning('合计超过 100%',
                                   '手动概率合计为 %.2f%%，不能超过 100%%。' % total,
                                   parent=self.master)
            return
        self.settings['manual_probs'] = probs
        self.collect()
        cfg.save_settings(self.settings)
        if hasattr(self.app, 'apply_settings'):
            self.app.apply_settings()
        self._refresh_manual_probs()
        self._tip('特定人物概率已保存')

    def _clear_manual(self):
        if not messagebox.askyesno('清空手动概率', '确定清空所有特定人物的手动概率吗？',
                                   parent=self.master):
            return
        self.settings['manual_probs'] = {}
        cfg.save_settings(self.settings)
        if hasattr(self.app, 'apply_settings'):
            self.app.apply_settings()
        for name, var, _, _ in self.manual_rows:
            var.set('')
        self._refresh_manual_probs()
        self._tip('已清空所有手动概率')

    def _refresh_manual_probs(self):
        """刷新“当前概率”列：直接用输入框里的数值做预览"""
        if not self.manual_rows:
            return
        probs_in, total, bad = self._read_manual()
        preview = dict(self.settings)
        if not bad and total <= 100.0001:
            preview['manual_probs'] = probs_in
        probs = cfg.compute_probabilities(self.names, preview, cfg.load_history())
        for name, var, label, _ in self.manual_rows:
            try:
                label.configure(text=cfg.format_percent(probs.get(name, 0.0)))
            except tk.TclError:
                return
        self._update_manual_sum()

    # ---------------- 外观主题 ----------------
    def _build_appearance(self, master):
        frame = tk.Frame(master, bg=BG)

        # 窗口与点名显示
        win_card = self._panel(
            frame, '窗口与点名显示',
            '字号拖动时主界面会立即预览，点“保存并生效”或关闭窗口后写入配置。')
        tk.Label(win_card, text='点名字号', bg=PANEL, fg=TEXT,
                 font=BODY_FONT).pack(anchor=tk.W, padx=14, pady=(2, 0))
        self.var_name_font = tk.IntVar(
            value=self._clamp_name_font(self.settings.get('name_font_size', 64)))
        self._slider(win_card, self.var_name_font, cfg.MIN_NAME_FONT,
                     cfg.MAX_NAME_FONT, '像素（越大字越大）')
        self.var_name_font.trace_add('write', self._on_name_font_change)

        self.var_fullscreen = tk.BooleanVar(
            value=bool(self.settings.get('fullscreen', False)))
        self._check(win_card, '启动时全屏（运行中可用 F11 切换、Esc 退出全屏）',
                    self.var_fullscreen).pack(fill=tk.X, pady=(2, 6))

        self.var_minimize_tray = tk.BooleanVar(
            value=bool(self.settings.get('minimize_to_tray', True)))
        self._check(win_card, '关闭窗口时最小化到系统托盘（托盘菜单里可真正退出）',
                    self.var_minimize_tray).pack(fill=tk.X, pady=(0, 12))

        # 语音播报
        tts_card = self._panel(
            frame, '语音播报',
            '抽中后朗读结果。可选系统语音（Windows 语音包），'
            '或 bibibobo 小人声（哔哔啵啵，零依赖本地合成）。')
        self.TTS_ENGINES = [('off', '关闭'),
                            ('system', '系统语音'),
                            ('bibibobo', 'bibibobo 小人声')]
        self.tts_body = tk.Frame(tts_card, bg=PANEL)
        self.tts_body.pack(fill=tk.X, padx=14, pady=(0, 12))

        engine_row = tk.Frame(self.tts_body, bg=PANEL)
        self.tts_engine_row = engine_row
        tk.Label(engine_row, text='朗读方式', bg=PANEL, fg=TEXT,
                 font=BODY_FONT, width=10, anchor=tk.W).pack(side=tk.LEFT)
        current = dict(self.TTS_ENGINES).get(
            str(self.settings.get('tts_engine') or 'off'), '关闭')
        self.var_tts_engine = tk.StringVar(value=current)
        self.tts_engine_box = ttk.Combobox(
            engine_row, textvariable=self.var_tts_engine, state='readonly',
            width=18, values=[label for _key, label in self.TTS_ENGINES])
        self.tts_engine_box.pack(side=tk.LEFT, padx=(6, 0))
        self.tts_engine_box.bind('<<ComboboxSelected>>',
                                 lambda event: self._refresh_tts_state())

        # 系统语音选项
        self.tts_system_frame = tk.Frame(self.tts_body, bg=PANEL)
        voice_row = tk.Frame(self.tts_system_frame, bg=PANEL)
        voice_row.pack(fill=tk.X, pady=(0, 6))
        tk.Label(voice_row, text='朗读人物', bg=PANEL, fg=TEXT,
                 font=BODY_FONT, width=10, anchor=tk.W).pack(side=tk.LEFT)
        self.voice_options = ['系统默认'] + zadm_tts.voices()
        self.var_tts_voice = tk.StringVar(
            value=self.settings.get('tts_voice') or '系统默认')
        self.voice_box = ttk.Combobox(voice_row, textvariable=self.var_tts_voice,
                                      values=self.voice_options, state='readonly',
                                      width=30)
        self.voice_box.pack(side=tk.LEFT, padx=(6, 0))
        tk.Label(self.tts_system_frame, text='语速', bg=PANEL, fg=TEXT,
                 font=BODY_FONT).pack(anchor=tk.W, pady=(4, 0))
        self.var_tts_rate = tk.IntVar(
            value=int(self.settings.get('tts_rate', 0) or 0))
        self._slider(self.tts_system_frame, self.var_tts_rate, -10, 10,
                     '（-10 最慢，10 最快）')

        # bibibobo 小人声选项
        self.tts_bibi_frame = tk.Frame(self.tts_body, bg=PANEL)
        char_row = tk.Frame(self.tts_bibi_frame, bg=PANEL)
        char_row.pack(fill=tk.X, pady=(0, 4))
        tk.Label(char_row, text='小人声线', bg=PANEL, fg=TEXT,
                 font=BODY_FONT, width=10, anchor=tk.W).pack(side=tk.LEFT)
        self.character_options = [('fish', '大肥鱼（高）'),
                                  ('lumo', '路墨（低）')]
        current_char = dict(self.character_options).get(
            str(self.settings.get('tts_character') or 'fish'), '大肥鱼（高）')
        self.var_tts_character = tk.StringVar(value=current_char)
        self.character_box = ttk.Combobox(
            char_row, textvariable=self.var_tts_character, state='readonly',
            width=18, values=[label for _key, label in self.character_options])
        self.character_box.pack(side=tk.LEFT, padx=(6, 0))
        if not zadm_bibibobo.available():
            tk.Label(self.tts_bibi_frame,
                     text='当前环境缺少 Node.js 或 bibibobo 文件，小人声不可用。',
                     bg=PANEL, fg=RED, font=SMALL_FONT).pack(anchor=tk.W, pady=(2, 0))

        # 公共音量
        self.tts_volume_box = tk.Frame(self.tts_body, bg=PANEL)
        tk.Label(self.tts_volume_box, text='音量', bg=PANEL, fg=TEXT,
                 font=BODY_FONT).pack(anchor=tk.W, pady=(6, 0))
        self.var_tts_volume = tk.IntVar(
            value=int(self.settings.get('tts_volume', 100) or 100))
        self._slider(self.tts_volume_box, self.var_tts_volume, 0, 100, '%')

        # 试听
        self.tts_test_box = tk.Frame(self.tts_body, bg=PANEL)
        self.tts_test_btn = FlatButton(self.tts_test_box, ACCENT, ACCENT_DARK,
                                       text='试听', width=8,
                                       command=self._test_tts)
        self.tts_test_btn.pack(anchor=tk.W, pady=(0, 2))

        self.tts_off_hint = tk.Label(
            self.tts_body, text='当前关闭：抽中后不朗读。',
            bg=PANEL, fg=MUTED, font=SMALL_FONT)
        self._refresh_tts_state()

        card = self._panel(frame, '界面主题',
                           '点击“使用”立即切换主题；如果正在抽选，会在下一轮开始时生效。')
        self.theme_rows = {}
        for theme in themes.theme_list():
            row = tk.Frame(card, bg=PANEL, highlightthickness=1,
                           highlightbackground=BORDER)
            row.pack(fill=tk.X, padx=14, pady=(0, 8))

            swatch = tk.Frame(row, bg=theme['bg_top'], width=66, height=40,
                              highlightthickness=1, highlightbackground=BORDER)
            swatch.pack(side=tk.LEFT, padx=(8, 10), pady=8)
            swatch.pack_propagate(False)
            for i, color in enumerate((theme['accent'], theme['gold'],
                                       theme['text'])):
                tk.Frame(swatch, bg=color, width=14, height=14).place(
                    x=8 + i * 17, y=13)

            info = tk.Frame(row, bg=PANEL)
            info.pack(side=tk.LEFT, fill=tk.X, expand=True)
            tk.Label(info, text=theme['label'], bg=PANEL, fg=TEXT,
                     font=('微软雅黑', 10, 'bold')).pack(anchor=tk.W)
            tk.Label(info, text=theme['desc'], bg=PANEL, fg=MUTED,
                     font=SMALL_FONT).pack(anchor=tk.W)

            btn = FlatButton(row, DIM, DIM_HOVER, text='使用', width=6,
                             command=lambda tid=theme['id']: self._select_theme(tid))
            btn.pack(side=tk.RIGHT, padx=(8, 10))
            self.theme_rows[theme['id']] = (row, btn)
        self._refresh_theme_buttons()
        return frame

    def _engine_key(self):
        label = self.var_tts_engine.get()
        for key, text in self.TTS_ENGINES:
            if text == label:
                return key
        return 'off'

    def _character_key(self):
        label = self.var_tts_character.get()
        for key, text in self.character_options:
            if text == label:
                return key
        return 'fish'

    def _refresh_tts_state(self):
        """按所选引擎显示对应的选项区（off 时全部收起）"""
        key = self._engine_key()
        for widget in self.tts_body.winfo_children():
            try:
                widget.pack_forget()
            except tk.TclError:
                pass
        try:
            self.tts_engine_row.pack(fill=tk.X, pady=(0, 8))
        except (tk.TclError, AttributeError):
            pass
        if key == 'off':
            self.tts_off_hint.pack(anchor=tk.W)
            return
        if key == 'system':
            self.tts_system_frame.pack(fill=tk.X)
        else:
            self.tts_bibi_frame.pack(fill=tk.X)
        self.tts_volume_box.pack(fill=tk.X)
        self.tts_test_box.pack(fill=tk.X)

    def _test_tts(self):
        """用当前界面设置试听一句"""
        key = self._engine_key()
        volume = self.var_tts_volume.get()
        if key == 'system':
            voice = self.var_tts_voice.get()
            started = zadm_tts.speak(
                '恭喜 张三 被抽中',
                voice=None if voice in ('', '系统默认') else voice,
                volume=volume, rate=self.var_tts_rate.get())
        elif key == 'bibibobo':
            started = zadm_bibibobo.speak('恭喜 张三 被抽中',
                                          voice=self._character_key(),
                                          volume=volume)
        else:
            started = False
        self._tip('正在试听…' if started else '试听失败：该朗读方式当前不可用')

    def _clamp_name_font(self, value):
        """把点名字号夹到配置允许的区间"""
        try:
            size = int(value)
        except (TypeError, ValueError):
            size = 64
        return max(cfg.MIN_NAME_FONT, min(cfg.MAX_NAME_FONT, size))

    def _on_name_font_change(self, *_args):
        """字号滑块变化：实时预览到主界面（只改内存，不写盘）"""
        try:
            size = self._clamp_name_font(self.var_name_font.get())
        except (tk.TclError, ValueError):
            return
        preview = getattr(self.app, 'preview_name_font_size', None)
        if callable(preview):
            try:
                preview(size)
            except Exception as exc:       # noqa: BLE001 - 预览失败不能影响保存
                print('[warn] 字号预览失败：%s' % exc)

    def _refresh_theme_buttons(self):
        current = self.settings.get('theme', 'default')
        for theme_id, (_row, btn) in getattr(self, 'theme_rows', {}).items():
            try:
                if theme_id == current:
                    btn.configure(text='当前', bg=GREEN, fg='#ffffff',
                                  activebackground=GREEN_HOVER)
                else:
                    btn.configure(text='使用', bg=DIM, fg=TEXT,
                                  activebackground=DIM_HOVER)
            except tk.TclError:
                pass

    def _select_theme(self, theme_id):
        self.settings['theme'] = theme_id
        cfg.save_settings(self.settings)
        if hasattr(self.app, 'apply_settings'):
            self.app.apply_settings()
        self._refresh_theme_buttons()
        label = themes.get_palette(theme_id)['label']
        self._tip('主题已切换：%s' % label)

    # ---------------- 安全 ----------------
    def _build_security(self, master):
        frame = tk.Frame(master, bg=BG)
        card = self._panel(frame, '设置密码',
                           '设置界面入口需要密码；密码以加盐哈希形式保存在 '
                           'data/settings.json 中。')
        self.pwd_state_label = tk.Label(card, text='', bg=PANEL, fg=MUTED,
                                        font=SMALL_FONT, anchor=tk.W)
        self.pwd_state_label.pack(anchor=tk.W, padx=14, pady=(0, 8))

        self.var_old = tk.StringVar()
        self.var_new = tk.StringVar()
        self.var_new2 = tk.StringVar()
        self._entry_row(card, '当前密码', self.var_old, width=20, show='●')
        self._entry_row(card, '新密码', self.var_new, width=20, show='●')
        self._entry_row(card, '确认新密码', self.var_new2, width=20, show='●')

        actions = tk.Frame(card, bg=PANEL)
        actions.pack(anchor=tk.W, padx=14, pady=(2, 14))
        FlatButton(actions, ACCENT, '#15678f', text='设置 / 修改密码',
                   command=self._change_password).pack(side=tk.LEFT)
        FlatButton(actions, RED, RED_HOVER, text='清空密码',
                   command=self._clear_password).pack(side=tk.LEFT, padx=(8, 0))

        about = self._panel(frame, '关于与数据文件', '')
        info = ('版本：ZADM 2.1.0\n'
                '名单文件：data/names.json\n'
                '设置文件：data/settings.json\n'
                '抽取历史：data/history.json\n'
                '特定人物概率区域密码：由内置规则固定保护')
        tk.Label(about, text=info, bg=PANEL, fg=MUTED, font=SMALL_FONT,
                 justify=tk.LEFT, anchor=tk.W).pack(anchor=tk.W, padx=14,
                                                    pady=(0, 14))
        self._refresh_security_state()
        return frame

    def _refresh_security_state(self):
        try:
            protected = (bool(self.settings.get('password_protected', True))
                         and cfg.has_password(self.settings))
            if protected:
                self.pwd_state_label.configure(text='当前状态：已开启密码保护',
                                               fg=GREEN)
            else:
                self.pwd_state_label.configure(
                    text='当前状态：未设置密码（进入设置无需密码）', fg=MUTED)
        except (tk.TclError, AttributeError):
            pass

    def _change_password(self):
        old = self.var_old.get()
        new = self.var_new.get()
        new2 = self.var_new2.get()
        has = cfg.has_password(self.settings)
        if has and not cfg.verify_password(self.settings, old):
            messagebox.showerror('密码错误', '当前密码不正确。', parent=self.master)
            return
        if len(new) < 2:
            messagebox.showwarning('密码太短', '新密码至少需要 2 个字符。',
                                   parent=self.master)
            return
        if new != new2:
            messagebox.showwarning('两次输入不一致', '两次输入的新密码不一致。',
                                   parent=self.master)
            return
        cfg.set_password(self.settings, new)
        self.settings['password_protected'] = True
        cfg.save_settings(self.settings)
        self.var_old.set('')
        self.var_new.set('')
        self.var_new2.set('')
        self._refresh_security_state()
        self._tip('设置密码已保存')
        messagebox.showinfo('已保存', '设置密码已保存，下次进入设置需要输入它。',
                            parent=self.master)

    def _clear_password(self):
        if not cfg.has_password(self.settings):
            messagebox.showinfo('提示', '当前没有设置密码。', parent=self.master)
            return
        if not messagebox.askyesno('清空密码',
                                   '确定要清空设置界面的密码吗？\n清空后进入设置将不再需要密码。',
                                   parent=self.master):
            return
        self.settings['password_hash'] = ''
        self.settings['password_salt'] = ''
        self.settings['password_protected'] = False
        cfg.save_settings(self.settings)
        self._refresh_security_state()
        self._tip('密码已清空')
        messagebox.showinfo('已保存', '设置密码已清空，下次进入设置不再需要密码。',
                            parent=self.master)

    # ---------------- 保存 / 关闭 ----------------
    def collect(self):
        try:
            self.settings['bag_mode'] = bool(self.var_bag.get())
            self.settings['auto_balance'] = bool(self.var_balance.get())
            self.settings['balance_strength'] = self.var_strength.get() / 100.0
            self.settings['roll_interval'] = self._speed_to_interval(self.var_speed.get())
            count = int(self.var_count.get())
            limit = max(1, min(cfg.MAX_DRAW, len(self.names) or 1))
            self.settings['draw_count'] = max(1, min(limit, count))
        except (tk.TclError, ValueError):
            pass

        # 窗口与点名显示（控件缺失时保持原值，不影响旧流程）
        try:
            self.settings['name_font_size'] = self._clamp_name_font(
                self.var_name_font.get())
        except (tk.TclError, ValueError, AttributeError):
            pass
        for key, var_name in (('fullscreen', 'var_fullscreen'),
                              ('minimize_to_tray', 'var_minimize_tray')):
            var = getattr(self, var_name, None)
            if var is None:
                continue
            try:
                self.settings[key] = bool(var.get())
            except (tk.TclError, ValueError):
                pass

        # 语音播报（关闭 / 系统 TTS / bibibobo 小人声）
        try:
            self.settings['tts_engine'] = self._engine_key()
            voice = self.var_tts_voice.get()
            self.settings['tts_voice'] = '' if voice in ('', '系统默认') else voice
            self.settings['tts_character'] = self._character_key()
            self.settings['tts_volume'] = max(0, min(100, int(self.var_tts_volume.get())))
            self.settings['tts_rate'] = max(-10, min(10, int(self.var_tts_rate.get())))
        except (tk.TclError, ValueError, AttributeError):
            pass

    def save_and_apply(self, notify=False):
        self.collect()
        # 名单面板是即时保存的，这里只需把内存名单与主界面再对齐一次
        names_ok = True
        try:
            panel = getattr(self, 'names_panel', None)
            if panel is not None:
                self.names = list(panel.names)
                if hasattr(self.app, 'reload_names'):
                    self.app.reload_names()
        except Exception as exc:           # noqa: BLE001 - 名单同步失败不阻断其余设置
            print('[warn] 同步名单失败：%s' % exc)
            names_ok = False
        cfg.save_settings(self.settings)
        if hasattr(self.app, 'apply_settings'):
            self.app.apply_settings()
        self._refresh_stats()
        if self.manual_unlocked:
            self._refresh_manual_probs()
        self._refresh_theme_buttons()
        self._refresh_security_state()
        self._tip('已保存并生效' if names_ok else '设置已保存，但名单未更新')
        if notify:
            messagebox.showinfo('已保存', '设置已保存并生效。', parent=self.master)

    def _tip(self, text):
        try:
            self.tip_label.configure(text=text)
            self.master.after(2600, self._clear_tip)
        except tk.TclError:
            pass

    def _clear_tip(self):
        try:
            self.tip_label.configure(text='')
        except tk.TclError:
            pass

    def close(self):
        try:
            self.save_and_apply()
        except tk.TclError:
            pass
        panel = getattr(self, 'names_panel', None)
        if panel is not None:
            try:
                panel.stop()
            except Exception:              # noqa: BLE001
                pass
        try:
            self.master.destroy()
        except tk.TclError:
            pass


# ---------------------------------------------------------------- 外部入口
_window = None


def open_settings(app, tab='general'):
    """打开设置窗口（密码校验通过后才创建）；tab 指定初始页签"""
    global _window
    try:
        if _window is not None and _window.winfo_exists():
            try:
                _window.settings_panel.select_tab(tab)
            except Exception:              # noqa: BLE001
                pass
            _window.lift()
            _window.focus_force()
            return
    except tk.TclError:
        pass

    if not _check_access(app.root):
        return

    win = tk.Toplevel(app.root)
    win.configure(bg=BG)
    try:
        win.iconbitmap(ICON_PATH)
    except Exception:
        pass
    panel = SettingsWindow(win, app)
    win.settings_panel = panel
    try:
        panel.select_tab(tab)
    except Exception:                      # noqa: BLE001
        pass
    _window = win
    # 设置窗口走默认层叠：只用 lift 提到最前，不占用“始终置顶”
    win.lift()
    win.focus_force()
