"""
授权密钥对生成工具（服务端专用，私钥绝不打包进软件）

用法：
    python gen_keys.py

产出：
    _private_key.pem   私钥 —— 只留在本机，用来签发授权码
    src/services/license_pubkey.py   公钥常量 —— 编译进软件，用于验签

原理（smart-license 同款）：非对称加密。私钥签名，公钥验签。
私钥不泄露，授权码就无法伪造。
"""
import os
import sys
import textwrap

SRC = r'D:\华为云盘\20260904 提示词智能管理器研发中\src'
PRIV_PEM = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        '_private_key.pem')
PUB_PY = os.path.join(SRC, 'services', 'license_pubkey.py')


def main():
    try:
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives import serialization
    except ImportError:
        print('缺少 cryptography 库，请先: pip install cryptography')
        return 1

    if os.path.exists(PRIV_PEM):
        ans = input(f'私钥已存在: {PRIV_PEM}\n重新生成会作废所有已签发授权码！确认？(y/N): ')
        if ans.strip().lower() != 'y':
            print('已取消')
            return 0

    print('正在生成 RSA-2048 密钥对（约需几秒）...')
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    priv_bytes = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    with open(PRIV_PEM, 'wb') as f:
        f.write(priv_bytes)
    print(f'私钥已保存: {PRIV_PEM}')

    pub = key.public_key()
    numbers = pub.public_numbers()
    n = numbers.n
    e = numbers.e

    # 公钥以十进制整数写入源码 —— 验签端零第三方依赖
    code = f'''"""
授权验签公钥 —— 自动生成，请勿手工修改

由 tools/gen_keys.py 生成，对应私钥 _private_key.pem（不打包、不分发）。
软件端只用这两个整数做 RSA 验签，因此不需要 cryptography 之类的第三方库。
"""
# RSA 公钥模数 n（2048 位）
PUBKEY_N = {n}

# RSA 公钥指数 e
PUBKEY_E = {e}
'''
    os.makedirs(os.path.dirname(PUB_PY), exist_ok=True)
    with open(PUB_PY, 'w', encoding='utf-8') as f:
        f.write(code)
    print(f'公钥已写入: {PUB_PY}')
    print()
    print('n 的十进制长度:', len(str(n)), '位')
    print('e =', e)
    print()
    print('!!! 私钥 _private_key.pem 请妥善备份，丢失后无法再签发新授权码 !!!')
    return 0


if __name__ == '__main__':
    sys.exit(main())
