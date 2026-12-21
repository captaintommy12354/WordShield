"""
生成内置引擎的混淆字符串，并可直接写回 src/services/builtin_engine.py

用法：
    # 交互模式（老用法，手工粘贴）
    python obfuscate.py

    # 自动模式：从 ~/.agnes/config.json 读 Key，直接写回源码（推荐）
    python obfuscate.py --apply
    python obfuscate.py --apply --key sk-xxx --model agnes-3.0-flash

    # 只打印混淆串，不改文件
    python obfuscate.py --key sk-xxx

设计说明：
    明文 Key 只在内存中出现，落盘的只有 XOR+base64 的混淆串；
    控制台也只打印混淆串与长度，不打印明文。
"""
import os
import re
import sys
import json
import argparse

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')
sys.path.insert(0, os.path.join(SRC, 'services'))

from builtin_engine import _enc, _dec  # noqa: E402

TARGET = os.path.join(SRC, 'services', 'builtin_engine.py')
DEFAULT_URL = 'https://apihub.agnes-ai.cn/v1'
DEFAULT_MODEL = 'agnes-3.0-flash'


def load_key() -> str:
    """按 环境变量 -> ~/.agnes/config.json 的顺序取 Key"""
    k = os.environ.get('AGNES_API_KEY', '').strip()
    if k:
        return k
    p = os.path.expanduser('~/.agnes/config.json')
    if os.path.exists(p):
        try:
            with open(p, 'r', encoding='utf-8') as f:
                return (json.load(f).get('api_key') or '').strip()
        except Exception:
            pass
    return ''


def apply_to_source(url: str, key: str, model: str) -> bool:
    """把三段混淆串写回 builtin_engine.py（正则替换 _URL/_KEY/_MODEL 三行）"""
    with open(TARGET, 'r', encoding='utf-8') as f:
        src = f.read()

    for name, plain in (('_URL', url), ('_KEY', key), ('_MODEL', model)):
        enc = _enc(plain)
        new, n = re.subn(rf"^{name} = ''$", f"{name} = '{enc}'", src, flags=re.M)
        if n != 1:
            # 已有值的情况：整行替换（避免重复运行时匹配不到空串）
            new, n = re.subn(rf"^{name} = '.*?'$", f"{name} = '{enc}'", src, flags=re.M)
        if n != 1:
            print(f'!! 未能定位 {name} 赋值行，中止（未写入任何内容）')
            return False
        src = new

    with open(TARGET, 'w', encoding='utf-8') as f:
        f.write(src)
    return True


def selfcheck(url: str, key: str, model: str) -> bool:
    return (_dec(_enc(url)) == url and _dec(_enc(key)) == key
            and _dec(_enc(model)) == model)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default=DEFAULT_URL)
    ap.add_argument('--key', default='')
    ap.add_argument('--model', default=DEFAULT_MODEL)
    ap.add_argument('--apply', action='store_true', help='直接写回 builtin_engine.py')
    args = ap.parse_args()

    key = args.key.strip() or load_key()

    if not key:
        # 交互兜底（老用法）
        print('未取到 API Key，改用交互输入（Key 从 ~/.agnes/config.json 或 --key 提供）')
        url = input('接口地址 Base URL: ').strip()
        key = input('API Key: ').strip()
        model = input('模型名: ').strip()
    else:
        url, model = args.url, args.model
        print(f'已取到 API Key（{key[:7]}…，长度 {len(key)}）')
        print(f'接口地址: {url}')
        print(f'模型名  : {model}')

    ok = selfcheck(url, key, model)
    print('还原自检:', '通过' if ok else '失败')
    if not ok:
        return 1

    print()
    print('混淆串（可手工粘贴）:')
    print(f"_URL = '{_enc(url)}'")
    print(f"_KEY = '{_enc(key)}'")
    print(f"_MODEL = '{_enc(model)}'")

    if args.apply:
        if apply_to_source(url, key, model):
            print(f'\n已写回: {TARGET}')
        else:
            return 1

    # 写回后再从源码实际导入一次，确认真的可用（不是只验函数）
    sys.path.insert(0, SRC)
    for m in list(sys.modules):
        if m in ('services.builtin_engine', 'builtin_engine'):
            del sys.modules[m]
    try:
        from services.builtin_engine import configured, get_config  # noqa
        print('源码复核: configured() =', configured())
        if configured():
            c = get_config()
            print('  还原出的模型名:', c.get('model'))
            print('  还原出的地址  :', c.get('base_url'))
            print('  密钥长度      :', len(c.get('api_key', '')))
    except Exception as e:
        print('源码复核失败:', e)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
