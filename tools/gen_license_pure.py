# -*- mode: python ; coding: utf-8 -*-
"""零依赖授权码签发（纯 Python 实现 RSASSA-PKCS1-v1_5 / SHA-256）

与 services/license.py 的 rsa_verify 完全对称：
  - 客户端验签 pow(s, e, n)
  - 这里签发 pow(m, d, n)
不依赖 cryptography，避免环境缺库/安全策略拦截。

用法：
  python gen_license_pure.py --plan lifetime --name 船长 --no-bind
  python gen_license_pure.py --mid XXXX-.... --plan pro --name 客户
"""
import os
import sys
import json
import base64
import argparse
import datetime
import hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), 'src')
PRIV_PEM = os.path.join(HERE, '_private_key.pem')
OUT_DIR = os.path.join(HERE, 'licenses')
LEDGER = os.path.join(OUT_DIR, '_ledger.csv')
PREFIX = 'WSLIC1'
_SHA256_PREFIX = bytes.fromhex('3031300d060960864801650304020105000420')

sys.path.insert(0, SRC)


def _b64e(b: bytes) -> str:
    return base64.b64encode(b).decode('ascii').replace('+', '-').replace('/', '_').rstrip('=')


def _der_read(data: bytes, i: int):
    tag = data[i]; i += 1
    b = data[i]; i += 1
    if b < 0x80:
        ln = b
    else:
        nb = b & 0x7f
        ln = int.from_bytes(data[i:i + nb], 'big'); i += nb
    return tag, data[i:i + ln], i + ln


def _load_n_d(pem_path: str):
    """从 PKCS#8 PEM 解析出 (n, d)。"""
    with open(pem_path, 'rb') as f:
        txt = f.read().decode('ascii')
    b64 = ''.join(line for line in txt.splitlines() if not line.startswith('-----'))
    der = base64.b64decode(b64)
    _, seq, _ = _der_read(der, 0)          # PrivateKeyInfo
    i = 0
    _, _, i = _der_read(seq, i)            # version
    _, _, i = _der_read(seq, i)            # AlgorithmIdentifier
    _, pkcs1, _ = _der_read(seq, i)        # privateKey OCTET STRING
    _, rsa, _ = _der_read(pkcs1, 0)        # RSAPrivateKey SEQUENCE
    j = 0
    _, _, j = _der_read(rsa, j)            # version
    _, nb, j = _der_read(rsa, j)           # modulus n
    _, _, j = _der_read(rsa, j)            # publicExponent e
    _, db, j = _der_read(rsa, j)           # privateExponent d
    return int.from_bytes(nb, 'big'), int.from_bytes(db, 'big')


def sign_payload(payload: dict) -> str:
    if not os.path.exists(PRIV_PEM):
        raise SystemExit('找不到私钥 %s' % PRIV_PEM)
    n, d = _load_n_d(PRIV_PEM)
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':')).encode('utf-8')
    digest = hashlib.sha256(body).digest()
    t = _SHA256_PREFIX + digest
    k = (n.bit_length() + 7) // 8
    if k < len(t) + 11:
        raise SystemExit('密钥长度不足')
    em = b'\x00\x01' + b'\xff' * (k - len(t) - 3) + b'\x00' + t
    s = pow(int.from_bytes(em, 'big'), d, n)
    sig = s.to_bytes(k, 'big')
    return '%s.%s.%s' % (PREFIX, _b64e(body), _b64e(sig))


PLAN_PRESETS = {
    'free':     dict(days=None, feat='ai',   note='免费版'),
    'pro':      dict(days=365,  feat='all',  note='专业版 ¥99/年 · $69.9/年'),
    'lifetime': dict(days=0,    feat='all',  note='终身版 ¥199 一次性 · $99.9（永久）'),
    'team':     dict(days=365,  feat='all',  note='企业版 ¥299/年起'),
}


def build(mid, name, days, feat_in, plan, email, order, loose, no_bind):
    mid_clean = (mid or '').strip().replace('-', '').lower()
    if mid_clean and len(mid_clean) != 32:
        raise SystemExit('机器码长度不对（应为 32 位，去横线）：%s' % mid)
    fp = None if (no_bind or not mid_clean) else mid_clean
    exp = None
    if days and days > 0:
        exp = (datetime.date.today() + datetime.timedelta(days=days)).isoformat()
    feat = ['all'] if feat_in == 'all' else ['ai']
    return {
        'v': 1,
        'id': 'WS' + datetime.datetime.now().strftime('%m%d%H%M%S'),
        'name': name or '',
        'fp': fp,
        'alt': [],
        'loose': bool(loose),
        'feat': feat,
        'exp': exp,
        'iat': datetime.date.today().isoformat(),
        'mach': 1,
        'plan': (plan or '').strip().lower() or None,
        'email': (email or '').strip().lower() or None,
        'order': (order or '').strip() or None,
    }


def append_ledger(payload, code_file):
    os.makedirs(OUT_DIR, exist_ok=True)
    new = not os.path.exists(LEDGER)
    with open(LEDGER, 'a', newline='', encoding='utf-8-sig') as f:
        import csv
        w = csv.writer(f)
        if new:
            w.writerow(['issued_at', 'license_id', 'plan', 'name', 'email',
                        'order', 'machine_fp', 'expires', 'loose', 'code_file'])
        w.writerow([datetime.datetime.now().isoformat(timespec='seconds'),
                    payload['id'], payload.get('plan') or '', payload.get('name') or '',
                    payload.get('email') or '', payload.get('order') or '',
                    payload['fp'] or '通用码', payload.get('exp') or '永久',
                    payload['loose'], code_file])
    return LEDGER


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mid')
    ap.add_argument('--name', default='')
    ap.add_argument('--email', default='')
    ap.add_argument('--order', default='')
    ap.add_argument('--plan', default='', choices=['', 'free', 'pro', 'lifetime', 'team'])
    ap.add_argument('--days', type=int, default=365)
    ap.add_argument('--feat', default='ai')
    ap.add_argument('--loose', action='store_true')
    ap.add_argument('--no-bind', action='store_true')
    a = ap.parse_args()

    days, feat = a.days, a.feat
    if a.plan:
        p = PLAN_PRESETS[a.plan]
        if a.days == 365 and p['days'] is not None:
            days = p['days']
        if a.feat == 'ai' and p['feat'] == 'all':
            feat = 'all'

    payload = build(a.mid, a.name, days, feat, a.plan, a.email, a.order, a.loose, a.no_bind)
    code = sign_payload(payload)
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, payload['id'] + '.txt')
    with open(out, 'w', encoding='utf-8') as f:
        f.write(code)
    led = append_ledger(payload, os.path.basename(out))

    # 自检：用客户端验签逻辑复验
    try:
        from services import license as lic
        parsed = lic.parse_license(code, verify_machine=False)
        selfcheck = 'PASS (plan=%s, exp=%s, feat=%s)' % (
            parsed.get('plan'), parsed.get('exp') or '永久', parsed.get('feat'))
    except Exception as e:
        selfcheck = 'FAIL: %s' % e

    print('=' * 62)
    print('授权对象 :', payload['name'] or '(未填写)')
    print('套餐     :', payload.get('plan') or '(未指定)', '—', PLAN_PRESETS.get(payload.get('plan') or '', {}).get('note', ''))
    print('绑定机器 :', payload['fp'] or '通用码（不绑机器，任意电脑可激活）')
    print('功能     :', ', '.join(payload['feat']))
    print('有效期至 :', payload.get('exp') or '永久')
    print('自检     :', selfcheck)
    print('-' * 62)
    print('授权码（整行复制）:')
    print(code)
    print()
    print('已保存到:', out)
    print('已记账  :', led)
    return 0


if __name__ == '__main__':
    sys.exit(main())
