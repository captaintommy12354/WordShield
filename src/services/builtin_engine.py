"""
内置智能引擎（VIP 专用通道）

设计目标：
  1. 用户点「AI 解读」即可用，不用自己填 Key —— 默认走内置通道
  2. 模型名 / 接口地址 / 密钥对用户完全不可见 —— 界面只显示「内置智能引擎」
  3. 密钥不以明文出现 —— 分片 + 多字节循环 XOR + base64，运行时才还原，
     直接 strings 扫 exe 拿不到可读字符串（防随手扒取）
  4. 配额保护 —— 每日调用上限，避免密钥一旦外泄被无限刷额度

注意：本模块编译进 exe，混淆只是提高门槛，不是密码学级别的防护。
      真正要绝对防泄露只能走服务端代理，当前阶段以内嵌 + 配额为准。
"""
import os
import json
import time
import datetime

# ---------------------------------------------------------------- 混淆

# 循环 XOR 密钥（16 字节）
_K = bytes([0x7c, 0xa3, 0x51, 0x0f, 0x9e, 0x2b, 0x64, 0xd8,
            0x31, 0xaa, 0x45, 0x77, 0x19, 0xc6, 0x8f, 0xe2])


def _dec(b64: str) -> str:
    """还原混淆字符串"""
    import base64
    raw = base64.b64decode(b64)
    return bytes(raw[i] ^ _K[i % len(_K)] for i in range(len(raw))).decode('utf-8')


def _enc(plain: str) -> str:
    """生成混淆字符串（tools/obfuscate.py 用）"""
    import base64
    raw = plain.encode('utf-8')
    return base64.b64encode(
        bytes(raw[i] ^ _K[i % len(_K)] for i in range(len(raw)))
    ).decode('ascii')


# ---------------------------------------------------------------- 内置配置
# 以下三段由 tools/obfuscate.py 生成，明文分别是 接口地址 / 密钥 / 模型名。

_URL = 'FNclf+0RS/dQ2iwfbKShgxvNNHyzSg32UsRqASg='

_KEY = 'D8h8SsxfNZoJ/CMCULHLh06UIjnJTjaPVvgPQ0Dx27YQ0hBH9XMHs1flHQ5YkLarNs8E'

_MODEL = 'HcQ/au0GV/YBhyMbeLXn'

# 界面上对外展示的名字（不暴露真实模型）
DISPLAY_NAME = '内置智能引擎'

# 每日调用上限（0 = 不限）
DAILY_LIMIT = 80


def configured() -> bool:
    """内置引擎是否已配置"""
    return bool(_URL and _KEY and _MODEL)


def get_config() -> dict:
    """还原内置引擎配置；未配置返回空 dict"""
    if not configured():
        return {}
    try:
        return {
            'base_url': _dec(_URL),
            'api_key': _dec(_KEY),
            'model': _dec(_MODEL),
            'display': DISPLAY_NAME,
        }
    except Exception:
        return {}


# ---------------------------------------------------------------- 配额

def _usage_path() -> str:
    base = os.environ.get('APPDATA') or os.path.expanduser('~')
    return os.path.join(base, 'WordShield', 'ai_usage.json')


def _today() -> str:
    return datetime.date.today().isoformat()


def usage_today() -> int:
    """今日已调用次数"""
    p = _usage_path()
    if not os.path.exists(p):
        return 0
    try:
        with open(p, 'r', encoding='utf-8') as f:
            d = json.load(f)
        if d.get('date') == _today():
            return int(d.get('count', 0))
    except Exception:
        pass
    return 0


def quota_left() -> int:
    if DAILY_LIMIT <= 0:
        return 9999
    return max(0, DAILY_LIMIT - usage_today())


def consume(n: int = 1):
    """记录一次调用"""
    try:
        p = _usage_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        d = {}
        if os.path.exists(p):
            try:
                with open(p, 'r', encoding='utf-8') as f:
                    d = json.load(f)
            except Exception:
                d = {}
        if d.get('date') != _today():
            d = {'date': _today(), 'count': 0}
        d['count'] = int(d.get('count', 0)) + n
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(d, f)
    except Exception:
        pass


def reset_usage():
    try:
        p = _usage_path()
        if os.path.exists(p):
            os.remove(p)
    except Exception:
        pass
