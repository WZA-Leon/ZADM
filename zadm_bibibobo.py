# -*- coding: utf-8 -*-
"""小人声播报（bibibobo）

把抽奖结果交给 bibibobo 合成「哔哔啵啵」的小人说话声，再用 winsound 播放。
· 依赖本机的 Node.js（用于跑 bibibobo.js 合成 WAV），无需安装任何 npm 包
· 合成结果按 (文本/声线/语速/音量) 缓存，重复念同一句不再重新合成
· 播放全部在后台线程里做，不阻塞 Tk 主循环
"""

import hashlib
import os
import shutil
import subprocess
import tempfile
import threading

try:
    import winsound
except ImportError:                    # 非 Windows 平台直接降级
    winsound = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CLI_PATH = os.path.join(BASE_DIR, 'bibibobo_cli.mjs')
MODULE_PATH = os.path.join(BASE_DIR, 'bibibobo.js')

CREATE_NO_WINDOW = 0x08000000

# 声线：bibibobo 内置 fish（大肥鱼，高）/ lumo（路墨，低）
VOICES = {
    'fish': '大肥鱼（高）',
    'lumo': '路墨（低）',
}

_lock = threading.Lock()
_node = None
_cache_dir = None
_last = None                       # (wav路径, 线程) —— 用来打断上一句


def _node_path():
    global _node
    if _node is not None:
        return _node
    for name in ('node.exe', 'node'):
        path = shutil.which(name)
        if path:
            _node = path
            return path
    _node = ''
    return ''


def _cache_path():
    global _cache_dir
    if _cache_dir is None:
        path = os.path.join(tempfile.gettempdir(), 'zadm_bibibobo')
        try:
            os.makedirs(path, exist_ok=True)
        except OSError:
            path = tempfile.gettempdir()
        _cache_dir = path
    return _cache_dir


def available():
    """是否具备播放条件（Windows + Node + 合成脚本齐全）"""
    return bool(winsound) and bool(_node_path()) \
        and os.path.exists(CLI_PATH) and os.path.exists(MODULE_PATH)


def _wav_for(text, voice, step, volume):
    key = '|'.join([text, str(voice), str(step), str(volume)])
    digest = hashlib.sha1(key.encode('utf-8')).hexdigest()[:16]
    return os.path.join(_cache_path(), 'bb_%s.wav' % digest)


def synthesize(text, voice='fish', step=None, volume=100, timeout=20):
    """合成 WAV 并返回路径；失败返回 None"""
    if not available():
        return None
    wav = _wav_for(text, voice, step, volume)
    if os.path.exists(wav) and os.path.getsize(wav) > 1024:
        return wav
    args = [_node_path(), CLI_PATH, text, wav, voice or 'fish',
            '--volume=%d' % int(volume)]
    if step:
        args.append('--step=%s' % step)
    try:
        done = subprocess.run(args, cwd=BASE_DIR, capture_output=True, text=True,
                              timeout=timeout, creationflags=CREATE_NO_WINDOW)
        if done.returncode != 0:
            print('[warn] 小人声合成失败：%s' % (done.stderr or '').strip())
            return None
    except Exception as exc:           # noqa: BLE001
        print('[warn] 小人声合成异常：%s' % exc)
        return None
    if not os.path.exists(wav):
        return None
    return wav


def speak(text, voice='fish', step=None, volume=100, done=None):
    """后台合成并播放；返回是否已开始"""
    text = (text or '').strip()
    if not text or not available():
        return False
    stop()

    def worker():
        wav = synthesize(text, voice=voice, step=step, volume=volume)
        if not wav:
            return
        try:
            winsound.PlaySound(wav, winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception as exc:       # noqa: BLE001
            print('[warn] 小人声播放失败：%s' % exc)
            return
        if callable(done):
            try:
                done()
            except Exception:          # noqa: BLE001
                pass

    thread = threading.Thread(target=worker, name='bibibobo-speak', daemon=True)
    global _last
    _last = (None, thread)
    thread.start()
    return True


def stop():
    """打断上一句"""
    global _last
    with _lock:
        last = _last
        _last = None
    if not last:
        return
    if winsound is not None:
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:              # noqa: BLE001
            pass


def clear_cache():
    """清掉合成缓存（切换音色/音量时不用，仅调试用）"""
    folder = _cache_path()
    try:
        for name in os.listdir(folder):
            if name.startswith('bb_') and name.endswith('.wav'):
                os.remove(os.path.join(folder, name))
    except OSError:
        pass
