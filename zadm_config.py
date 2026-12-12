# -*- coding: utf-8 -*-
"""ZADM 配置 / 抽取历史 / 概率引擎

集中管理三件事，供主界面和设置界面共用：

1. data/settings.json —— 用户设置（每轮人数、滚动间隔、不重复、均衡、密码、手动概率）
2. data/history.json  —— 每次抽取的结果记录，用于自动平衡概率
3. 概率计算 —— 平均概率 → 历史均衡 → 特定人物手动概率（手动优先）
"""

import hashlib
import json
import os
import random
import secrets
import shutil
import sys
from datetime import datetime

# ---------------------------------------------------------------- 路径
def _base_dir():
    """程序根目录（data/ 的父目录）

    用 PyInstaller 打包成 exe 后，__file__ 指向 %TEMP%\\_MEIxxxx 这样的临时解包
    目录，程序退出就删除，配置和历史写进去等于没写。所以冻结运行时一律以 exe
    所在目录为根目录，保证 data/ 始终和 exe 同级。
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = _base_dir()
# 内置只读资源目录：打包后是 PyInstaller 的解包目录，开发运行时与 BASE_DIR 相同
BUNDLE_DIR = getattr(sys, '_MEIPASS', BASE_DIR)

DATA_DIR = os.path.join(BASE_DIR, 'data')
BUNDLE_DATA_DIR = os.path.join(BUNDLE_DIR, 'data')

NAMES_PATH = os.path.join(DATA_DIR, 'names.json')
SETTINGS_PATH = os.path.join(DATA_DIR, 'settings.json')
HISTORY_PATH = os.path.join(DATA_DIR, 'history.json')

# 特定人物概率区域的固定密码（设置界面入口密码由用户自行设置）
MANUAL_PASSWORD = 'tr520'

MAX_DRAW = 10          # 每轮最多抽取人数
HISTORY_LIMIT = 5000   # 历史最多保留的记录条数

# 点名姓名字号范围（设置界面可调）
MIN_NAME_FONT = 24
MAX_NAME_FONT = 120

DEFAULT_SETTINGS = {
    'draw_count': 1,          # 每轮抽取人数
    'roll_interval': 45,      # 姓名滚动间隔（毫秒），越小越快
    'bag_mode': True,         # 不重复模式
    'auto_balance': True,     # 按历史自动均衡概率
    'balance_strength': 1.0,  # 均衡强度（0 ~ 2）
    'password_hash': '',      # 设置界面密码（加盐 SHA-256）
    'password_salt': '',
    'password_protected': True,   # 是否启用设置界面密码
    'manual_probs': {},       # 特定人物概率（百分比，覆盖均衡/平均）
    'theme': 'default',       # 界面主题：default / circuit / sakura / minimal
    'name_font_size': 64,     # 点名区域姓名字号（主界面会按格子大小自动收敛）
    'fullscreen': False,      # 启动时是否全屏
    'minimize_to_tray': True,  # 关闭窗口时最小化到系统托盘而非退出
    'tts_engine': 'off',      # 朗读引擎：off / system（系统 TTS）/ bibibobo（小人声）
    'tts_voice': '',          # 系统 TTS 音色（空 = 系统默认）
    'tts_character': 'fish',  # 小人声声线：fish / lumo
    'tts_volume': 100,        # 音量 0 ~ 100
    'tts_rate': 0,            # 系统 TTS 语速 -10 ~ 10
}


# ---------------------------------------------------------------- 基础读写
def _ensure_data_dir():
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
    except OSError:
        pass


def _bundle_path(name):
    """内置只读资源的路径（打包后位于解包目录）"""
    return os.path.join(BUNDLE_DATA_DIR, name)


def icon_path():
    """图标路径：优先 data/ 下的副本，缺失时回退到内置副本"""
    local = os.path.join(DATA_DIR, 'zadm.ico')
    if os.path.exists(local):
        return local
    bundled = _bundle_path('zadm.ico')
    return bundled if os.path.exists(bundled) else local


def ensure_data_files():
    """把内置的默认数据补到 data/ 下

    只补缺失的文件，不覆盖用户已有数据。打包后 data/ 在 exe 同级，
    安装包漏装、首次运行或 data/ 被清空时都能自动补齐。
    """
    _ensure_data_dir()
    for name in ('names.json', 'settings.json', 'history.json'):
        target = os.path.join(DATA_DIR, name)
        source = _bundle_path(name)
        if os.path.exists(target) or not os.path.exists(source):
            continue
        if os.path.abspath(source) == os.path.abspath(target):
            continue
        try:
            shutil.copyfile(source, target)
        except OSError:
            pass


def _read_json(path, default, fallback_path=None):
    """读 JSON；文件缺失或损坏时尝试内置默认副本，最后返回 default"""
    candidates = [path] if fallback_path is None else [path, fallback_path]
    for candidate in candidates:
        try:
            with open(candidate, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError, ValueError):
            continue
    return default


def _write_json(path, data):
    """先写临时文件再替换，避免写一半时崩溃导致配置文件损坏"""
    _ensure_data_dir()
    tmp = path + '.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except OSError:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        return False


def clamp(value, low, high, default):
    try:
        value = int(round(float(value)))
    except (TypeError, ValueError):
        return default
    return max(low, min(high, value))


def clamp_float(value, low, high, default):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, value))


# ---------------------------------------------------------------- 设置
def _normalize_settings(raw):
    s = dict(DEFAULT_SETTINGS)
    if not isinstance(raw, dict):
        return s
    s['draw_count'] = clamp(raw.get('draw_count', 1), 1, MAX_DRAW, 1)
    s['roll_interval'] = clamp(raw.get('roll_interval', 45), 10, 400, 45)
    s['bag_mode'] = bool(raw.get('bag_mode', True))
    s['auto_balance'] = bool(raw.get('auto_balance', True))
    s['balance_strength'] = round(clamp_float(raw.get('balance_strength', 1.0),
                                              0.0, 2.0, 1.0), 3)
    s['password_hash'] = str(raw.get('password_hash') or '')
    s['password_salt'] = str(raw.get('password_salt') or '')
    s['password_protected'] = bool(raw.get('password_protected', True))
    s['theme'] = str(raw.get('theme') or 'default')
    s['name_font_size'] = clamp(raw.get('name_font_size', 64),
                                MIN_NAME_FONT, MAX_NAME_FONT, 64)
    s['fullscreen'] = bool(raw.get('fullscreen', False))
    s['minimize_to_tray'] = bool(raw.get('minimize_to_tray', True))
    engine = str(raw.get('tts_engine') or 'off').strip().lower()
    s['tts_engine'] = engine if engine in ('off', 'system', 'bibibobo') else 'off'
    s['tts_voice'] = str(raw.get('tts_voice') or '')
    character = str(raw.get('tts_character') or 'fish').strip().lower()
    s['tts_character'] = character if character in ('fish', 'lumo') else 'fish'
    s['tts_volume'] = clamp(raw.get('tts_volume', 100), 0, 100, 100)
    s['tts_rate'] = clamp(raw.get('tts_rate', 0), -10, 10, 0)
    probs = {}
    manual = raw.get('manual_probs')
    if isinstance(manual, dict):
        for name, value in manual.items():
            try:
                pct = float(value)
            except (TypeError, ValueError):
                continue
            if pct > 0:
                probs[str(name)] = round(min(pct, 100.0), 3)
    s['manual_probs'] = probs
    return s


def load_settings():
    return _normalize_settings(_read_json(SETTINGS_PATH, {}, _bundle_path('settings.json')))


def save_settings(settings):
    return _write_json(SETTINGS_PATH, _normalize_settings(settings))


def update_settings(**changes):
    """局部更新并落盘，返回更新后的完整设置"""
    settings = load_settings()
    settings.update(changes)
    settings = _normalize_settings(settings)
    save_settings(settings)
    return settings


# ---------------------------------------------------------------- 密码
def _hash_password(password, salt):
    return hashlib.sha256((salt + password).encode('utf-8')).hexdigest()


def has_password(settings=None):
    settings = settings if settings is not None else load_settings()
    return bool(settings.get('password_hash'))


def set_password(settings, password):
    """在设置字典中写入新密码（需自行 save_settings）"""
    salt = secrets.token_hex(8)
    settings['password_salt'] = salt
    settings['password_hash'] = _hash_password(password, salt)


def verify_password(settings, password):
    salt = settings.get('password_salt') or ''
    expected = settings.get('password_hash') or ''
    if not expected:
        return False
    return secrets.compare_digest(_hash_password(password, salt), expected)


# ---------------------------------------------------------------- 名单
def load_names():
    """读取名单；文件缺失时回退到内置默认名单，全部不可用时返回 None"""
    data = _read_json(NAMES_PATH, None, _bundle_path('names.json'))
    if isinstance(data, list):
        return [str(n).strip() for n in data if str(n).strip()]
    return None


# ---------------------------------------------------------------- 历史记录
def clean_names(items):
    """去掉空白项与重复项，保持原顺序"""
    cleaned = []
    seen = set()
    for item in items or []:
        name = str(item).strip()
        if name and name not in seen:
            seen.add(name)
            cleaned.append(name)
    return cleaned


def save_names(names):
    """保存名单（设置界面“名单管理”用）；返回写入后的名单，失败返回 None"""
    cleaned = clean_names(names)
    if _write_json(NAMES_PATH, cleaned):
        return cleaned
    return None


def load_history():
    data = _read_json(HISTORY_PATH, [], _bundle_path('history.json'))
    entries = []
    if not isinstance(data, list):
        return entries
    for item in data:
        if isinstance(item, dict) and isinstance(item.get('names'), list):
            names = [str(n).strip() for n in item['names'] if str(n).strip()]
            if names:
                entries.append({
                    'time': str(item.get('time') or ''),
                    'names': names,
                    'mode': str(item.get('mode') or ''),
                })
        elif isinstance(item, str) and item.strip():
            # 兼容极简格式：["张三", "李四"]
            entries.append({'time': '', 'names': [item.strip()], 'mode': ''})
    return entries


def save_history(entries):
    entries = list(entries)[-HISTORY_LIMIT:]
    return _write_json(HISTORY_PATH, entries)


def append_history(names, mode=''):
    """追加一次抽取记录"""
    entries = load_history()
    entries.append({
        'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'names': [str(n) for n in names],
        'mode': mode,
    })
    save_history(entries)
    return entries


def reset_history():
    return save_history([])


def history_counts(names=None, entries=None):
    """统计每个人的累计被抽中次数（只统计仍在名单中的人）"""
    entries = load_history() if entries is None else entries
    counts = {}
    for entry in entries:
        for name in entry.get('names', []):
            if names is not None and name not in names:
                continue
            counts[name] = counts.get(name, 0) + 1
    return counts


def history_summary(names, entries=None):
    """返回用于设置界面展示的统计信息"""
    entries = load_history() if entries is None else entries
    names = list(names)
    counts = history_counts(names, entries)
    total = sum(counts.values())
    values = [counts.get(n, 0) for n in names]
    if not values:
        return {'total': total, 'rounds': len(entries), 'avg': 0.0,
                'max': 0, 'min': 0, 'max_name': '', 'min_name': '', 'counts': counts}
    most = max(values)
    least = min(values)
    return {
        'total': total,
        'rounds': len(entries),
        'avg': total / float(len(values)),
        'max': most,
        'min': least,
        'max_name': next(n for n in names if counts.get(n, 0) == most),
        'min_name': next(n for n in names if counts.get(n, 0) == least),
        'counts': counts,
    }


# ---------------------------------------------------------------- 概率
def average_probability(names):
    return 100.0 / float(len(names)) if names else 0.0


def compute_probabilities(names, settings=None, entries=None):
    """计算每个人的中签概率（百分比，总和 100）

    优先级：特定人物手动概率 > 历史均衡 / 平均概率
        · 手动概率是"绝对百分比"，直接从 100% 中切走
        · 剩余概率按历史次数做均衡：抽得越少，权重越大
        · 关闭均衡（或强度为 0）时，剩余概率平均分配
    """
    names = [n for n in names if str(n).strip()]
    if not names:
        return {}
    settings = load_settings() if settings is None else settings
    entries = load_history() if entries is None else entries

    manual = {}
    raw = settings.get('manual_probs') or {}
    for name in names:
        try:
            pct = float(raw.get(name, 0) or 0)
        except (TypeError, ValueError):
            pct = 0.0
        if pct > 0:
            manual[name] = pct

    manual_total = sum(manual.values())
    if manual_total >= 100.0:
        # 手动概率合计已满，按比例归一（保证总和 100）
        return {name: manual.get(name, 0.0) / manual_total * 100.0
                for name in names}

    counts = history_counts(names, entries)
    total_draws = sum(counts.values())
    auto = bool(settings.get('auto_balance', True))
    strength = clamp_float(settings.get('balance_strength', 1.0), 0.0, 2.0, 1.0)

    weights = {}
    for name in names:
        if name in manual:
            continue
        weight = 1.0
        if auto and strength > 0 and total_draws > 0:
            expected = total_draws / float(len(names))
            weight = ((expected + 1.0) / (counts.get(name, 0) + 1.0)) ** strength
        weights[name] = weight

    weight_sum = sum(weights.values())
    if weight_sum <= 0:
        for name in weights:
            weights[name] = 1.0
        weight_sum = float(len(weights)) or 1.0

    remaining = max(0.0, 100.0 - manual_total)
    probs = {}
    for name in names:
        if name in manual:
            probs[name] = manual[name]
        else:
            probs[name] = remaining * weights.get(name, 0.0) / weight_sum
    return probs


def weighted_pick(candidates, probs):
    """按概率从候选名单中挑一个（概率缺失时按 1 处理）"""
    if not candidates:
        return None
    weights = [max(float(probs.get(n, 0.0)), 1e-9) for n in candidates]
    total = sum(weights)
    point = random.random() * total
    acc = 0.0
    for name, weight in zip(candidates, weights):
        acc += weight
        if point <= acc:
            return name
    return candidates[-1]


def format_percent(value):
    return '%.2f%%' % value
