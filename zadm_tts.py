# -*- coding: utf-8 -*-
"""系统 TTS 语音播报（Windows / System.Speech）

不依赖第三方库：借助 PowerShell 调用 System.Speech.Synthesis 朗读文本。
· voices()  列出系统已安装的音色（人物）
· speak()   朗读一段文本（立即返回，后台进程朗读）
· stop()    停止正在朗读的内容
"""

import shutil
import subprocess
import threading

CREATE_NO_WINDOW = 0x08000000

_powershell = None
_voices = None
_proc = None
_lock = threading.Lock()


def _powershell_path():
    """找到 powershell.exe / pwsh.exe 的绝对路径（只找一次）"""
    global _powershell
    if _powershell is not None:
        return _powershell
    for name in ('powershell.exe', 'pwsh.exe'):
        path = shutil.which(name)
        if path:
            _powershell = path
            return path
    _powershell = ''
    return ''


def _quote(text):
    """PowerShell 单引号字符串转义"""
    return "'" + str(text).replace("'", "''") + "'"


def _run_script(script, timeout=20):
    exe = _powershell_path()
    if not exe:
        return ''
    try:
        done = subprocess.run(
            [exe, '-NoProfile', '-NonInteractive', '-Command', script],
            capture_output=True, text=True, timeout=timeout,
            creationflags=CREATE_NO_WINDOW)
        return done.stdout or ''
    except Exception:                  # noqa: BLE001 - 没有 PowerShell 就当作不可用
        return ''


def voices():
    """系统已安装的音色名称列表（结果缓存）"""
    global _voices
    if _voices is not None:
        return list(_voices)
    script = ('Add-Type -AssemblyName System.Speech;'
              '$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;'
              '$s.GetInstalledVoices()|ForEach-Object{$_.VoiceInfo.Name};'
              '$s.Dispose()')
    out = _run_script(script)
    _voices = [line.strip() for line in out.splitlines() if line.strip()]
    return list(_voices)


def available():
    """当前环境能否朗读"""
    return bool(_powershell_path()) and bool(voices())


def speak(text, voice=None, volume=100, rate=0):
    """朗读文本；返回是否已启动"""
    text = (text or '').strip()
    if not text:
        return False
    exe = _powershell_path()
    if not exe:
        return False
    try:
        volume = max(0, min(100, int(volume)))
    except (TypeError, ValueError):
        volume = 100
    try:
        rate = max(-10, min(10, int(rate)))
    except (TypeError, ValueError):
        rate = 0

    stop()                              # 上一句还没读完就先掐掉
    parts = ['Add-Type -AssemblyName System.Speech;',
             '$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;',
             '$s.Volume=%d;' % volume,
             '$s.Rate=%d;' % rate]
    if voice:
        parts.append('try{$s.SelectVoice(%s)}catch{};' % _quote(voice))
    parts.append('$s.Speak(%s);' % _quote(text))
    parts.append('$s.Dispose();')
    script = ''.join(parts)
    try:
        proc = subprocess.Popen(
            [exe, '-NoProfile', '-NonInteractive', '-Command', script],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW)
    except Exception:                  # noqa: BLE001
        return False
    global _proc
    with _lock:
        _proc = proc
    return True


def stop():
    """停止正在朗读的内容"""
    global _proc
    with _lock:
        proc = _proc
        _proc = None
    if proc is None:
        return
    try:
        if proc.poll() is None:
            proc.terminate()
    except Exception:                  # noqa: BLE001
        pass
