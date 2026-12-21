# -*- coding: utf-8 -*-
"""v1.13.5 专项自测：授权失败处置（P0-5）—— 花钱买的凭证永远不能被删

核心铁律：
  * 不可恢复失败（格式错 / 签名假）→ 隔离到 license_invalid_*.dat，原件仍在
  * 可自愈失败（换机 / 过期 / 时钟 / WMI 读空）→ 保留 license.dat，下次启动自动复活
  * 时钟回拨分级：>7 天才判失效，1h~7d 只警告（CMOS 没电不能锁死付费用户）
  * 硬件指纹读空时给 7 天宽限期，而不是当场判"换机"

运行：python tools/test_v1135_license.py
"""
import base64
import glob
import io
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

PASS = FAIL = 0
FAILURES = []


def ok(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        FAILURES.append(f'{name}  {detail}')
        print(f'❌ {name}  {detail}')


def section(title):
    print(f'\n=== {title} ===')


def b64u(b):
    return (base64.b64encode(b).decode()
            .replace('+', '-').replace('/', '_').rstrip('='))


# ---------------------------------------------------------------- 签发器
section('0. 准备：用真实私钥自签授权码')

from services import license as L          # noqa: E402
from services.license import (             # noqa: E402
    LicenseManager, LicenseError, parse_license, _fingerprints, _sha,
)

KEY = None
_priv = os.path.join(ROOT, 'tools', '_private_key.pem')
if os.path.exists(_priv):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    KEY = serialization.load_pem_private_key(
        open(_priv, 'rb').read(), password=None)
ok('私钥可用（tools/_private_key.pem）', KEY is not None)

HW = L.collect_hardware()
MAIN, ALT = _fingerprints(HW)
ok('本机指纹可采集', bool(MAIN), MAIN)


def sign(payload: dict) -> str:
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':')).encode('utf-8')
    sig = KEY.sign(body, padding.PKCS1v15(), hashes.SHA256())
    return 'WSLIC1.' + b64u(body) + '.' + b64u(sig)


def base_payload(fp=None, exp='', feat=None):
    return {
        'ver': 1,
        'name': 'Regression Bot',
        'fp': fp if fp is not None else MAIN,
        'alt': sorted(ALT),
        'loose': False,
        'exp': exp,
        'feat': feat or ['ai'],
    }


GOOD = sign(base_payload())
OTHER = sign(base_payload(fp='0' * 32))
EXPIRED = sign(base_payload(exp='2020-01-01'))
ok('自签授权码验签通过', parse_license(GOOD).get('name') == 'Regression Bot')


def fresh():
    """建一个隔离目录 + 干净的 LicenseManager"""
    import tempfile
    d = tempfile.mkdtemp(prefix='wslic_')
    return d, LicenseManager(d)


def lic_path(d):
    return os.path.join(d, 'license.dat')


def state_path(d):
    return os.path.join(d, 'license_state.json')


def quarantined(d):
    return sorted(glob.glob(os.path.join(d, 'license_invalid_*.dat')))


def read_state(d):
    p = state_path(d)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else {}


def write_state(d, st):
    with io.open(state_path(d), 'w', encoding='utf-8') as f:
        json.dump(st, f)


# ---------------------------------------------------------------- 静态扫描
section('1. 静态扫描：源码内不得出现删除授权文件的调用')

_src = io.open(os.path.join(ROOT, 'src', 'services', 'license.py'),
               encoding='utf-8').read()
_stripped = '\n'.join(
    l.split('#')[0] for l in _src.splitlines()
    if not l.strip().startswith('#'))
ok('license.py 不再调用 os.remove',
   'os.remove' not in _stripped and 'os.unlink' not in _stripped,
   [l for l in _stripped.splitlines() if 'os.remove' in l or 'os.unlink' in l])
ok('license.py 不再调用 shutil.rmtree', 'rmtree' not in _src)
ok('隔离区命名常量存在', 'license_invalid_' in _src)
ok('时钟硬阈值 7 天', 'CLOCK_HARD = 7 * 86400' in _src)
ok('宽限期 7 天', 'GRACE_DAYS = 7' in _src)


# ---------------------------------------------------------------- 正常路径
section('2. 正常激活不受影响')

d, m = fresh()
m.activate(GOOD)
ok('激活后 active', m.active)
ok('激活后写入 license.dat', os.path.exists(lic_path(d)))
ok('激活后记录成功指纹', read_state(d).get('last_ok_fp') == MAIN)
ok('激活后无告警', m.warn == '')
ok('激活后不在宽限期', not m.grace)


# ---------------------------------------------------------------- 不可恢复
section('3. 不可恢复失败（签名假 / 格式错）→ 隔离而非删除')

for label, bad in (('伪造签名', GOOD[:-6] + 'xxxxxx'), ('格式错误', 'HELLO')):
    d, _ = fresh()
    with io.open(lic_path(d), 'w', encoding='utf-8') as f:
        f.write(bad)
    mm = LicenseManager(d)
    ok(f'{label}：判定失效', not mm.active)
    ok(f'{label}：license.dat 已移走', not os.path.exists(lic_path(d)))
    qs = quarantined(d)
    ok(f'{label}：隔离文件存在', len(qs) == 1, qs)
    if qs:
        saved = io.open(qs[0], encoding='utf-8').read().strip()
        ok(f'{label}：隔离文件保留原件内容', saved == bad, saved[:40])
    ok(f'{label}：隔离文件名带时间戳',
       bool(qs) and 'license_invalid_' in os.path.basename(qs[0]))

d, _ = fresh()
with io.open(lic_path(d), 'w', encoding='utf-8') as f:
    f.write(GOOD[:-6] + 'xxxxxx')
LicenseManager(d)
with io.open(lic_path(d), 'w', encoding='utf-8') as f:
    f.write('HELLO')
LicenseManager(d)
ok('多次隔离互不覆盖', len(quarantined(d)) == 2, len(quarantined(d)))


# ---------------------------------------------------------------- 可自愈
section('4. 可自愈失败（换机 / 过期 / 时钟）→ license.dat 必须原样保留')

for label, code, reason in (
        ('换机（指纹不符）', OTHER, 'bad_machine'),
        ('已过期', EXPIRED, 'expired')):
    d, _ = fresh()
    with io.open(lic_path(d), 'w', encoding='utf-8') as f:
        f.write(code)
    mm = LicenseManager(d)
    ok(f'{label}：判定失效', not mm.active, mm.error)
    ok(f'{label}：license.dat 保留', os.path.exists(lic_path(d)))
    ok(f'{label}：未产生隔离文件', not quarantined(d), quarantined(d))
    ok(f'{label}：状态里记了原因', read_state(d).get('last_reason') == reason,
       read_state(d).get('last_reason'))

# 自愈验证：环境恢复后下次启动自动复活
d, _ = fresh()
with io.open(lic_path(d), 'w', encoding='utf-8') as f:
    f.write(EXPIRED)
mm = LicenseManager(d)
ok('过期：首次载入失效', not mm.active)
with io.open(lic_path(d), 'w', encoding='utf-8') as f:
    f.write(GOOD)
ok('凭证修好后下次启动自动复活', LicenseManager(d).active)


# ---------------------------------------------------------------- 时钟
section('5. 时钟回拨分级处置')

# 注意：必须先建实例（走 _load）再篡改 last_ok，否则 _load 会把基线刷回当前时间
d, m = fresh()
m.activate(GOOD)
m2 = LicenseManager(d)
st = read_state(d)
st['last_ok'] = int(time.time()) + 86400 * 2      # 回拨 2 天（CMOS 没电）
write_state(d, st)
m2.check_clock()
ok('回拨 2 天：仍可用（只警告）', m2.active)
ok('回拨 2 天：warn=clock', m2.warn == 'clock', m2.warn)
ok('回拨 2 天：license.dat 保留', os.path.exists(lic_path(d)))
ok('回拨 2 天：不把回拨时间写成新基线',
   int(read_state(d).get('last_ok', 0)) >= int(time.time()) + 86400 * 2 - 5,
   read_state(d).get('last_ok'))

d, m = fresh()
m.activate(GOOD)
m3 = LicenseManager(d)
st = read_state(d)
st['last_ok'] = int(time.time()) + 86400 * 30     # 回拨 30 天（明显恶意）
write_state(d, st)
m3.check_clock()
ok('回拨 30 天：判失效', not m3.active)
ok('回拨 30 天：错误码 clock_back',
   'clock' in (read_state(d).get('last_reason') or ''),
   read_state(d).get('last_reason'))
ok('回拨 30 天：license.dat 仍保留（校准后可复活）',
   os.path.exists(lic_path(d)))

d, m = fresh()
m.activate(GOOD)
m4 = LicenseManager(d)
st = read_state(d)
st['last_ok'] = int(time.time()) - 30           # 正常：只差 30 秒
write_state(d, st)
m4.check_clock()
ok('时间正常推进：无告警', m4.warn == '' and m4.active)


# ---------------------------------------------------------------- 宽限期
section('6. 硬件指纹读空 → 7 天宽限期')

d, m = fresh()
m.activate(GOOD)
_ok_hw = L.collect_hardware
try:
    L.collect_hardware = lambda: {'cpu': 'X', 'board': 'Y', 'bios': 'Z'}
    mg = LicenseManager(d)
    ok('指纹突变：宽限期内仍可用', mg.active)
    ok('指纹突变：grace=True', mg.grace)
    ok('指纹突变：license.dat 保留', os.path.exists(lic_path(d)))
    ok('指纹突变：摘要提示宽限期', '宽限期' in mg.summary('zh'), mg.summary('zh'))
    ok('指纹突变：英文摘要提示 grace',
       'grace' in mg.summary('en').lower(), mg.summary('en'))
finally:
    L.collect_hardware = _ok_hw

# 超出宽限期（上次成功在 30 天前）→ 不再豁免，但凭证仍不删
d, m = fresh()
m.activate(GOOD)
st = read_state(d)
st['last_ok'] = int(time.time()) - 86400 * 30
write_state(d, st)
try:
    L.collect_hardware = lambda: {'cpu': 'X', 'board': 'Y', 'bios': 'Z'}
    mo = LicenseManager(d)
    ok('超宽限期：判失效', not mo.active)
    ok('超宽限期：grace=False', not mo.grace)
    ok('超宽限期：license.dat 仍保留', os.path.exists(lic_path(d)))
finally:
    L.collect_hardware = _ok_hw

# 从未在本机成功过 → 不给宽限
d, _ = fresh()
with io.open(lic_path(d), 'w', encoding='utf-8') as f:
    f.write(OTHER)
mn = LicenseManager(d)
ok('从未成功过的机器码：不给宽限', not mn.active and not mn.grace)


# ---------------------------------------------------------------- 指纹兜底
section('7. 硬件全读不到时的指纹兜底')

f1, a1 = _fingerprints({})
ok('全空时不再退化成常量 sha("|||")', f1 != _sha('||'), f1)
ok('全空时指纹仍唯一且稳定', _fingerprints({})[0] == f1)
ok('全空时也有备选指纹', len(a1) >= 1, len(a1))
ok('只缺一项时走原逻辑（老用户不受影响）',
   _fingerprints({'cpu': 'C1'})[0] == _sha('C1||'))
ok('本机 alt 仍为 3 项（不破坏既有行为）', len(ALT) == 3, len(ALT))


# ---------------------------------------------------------------- 验签不被绕过
section('8. 宽限期通道不得绕过签名')

try:
    parse_license(GOOD[:-6] + 'xxxxxx', verify_machine=False)
    ok('verify_machine=False 仍验签名', False)
except LicenseError as e:
    ok('verify_machine=False 仍验签名', e.code == 'bad_sign', e.code)

try:
    parse_license(EXPIRED, verify_machine=False)
    ok('verify_machine=False 仍验有效期', False)
except LicenseError as e:
    ok('verify_machine=False 仍验有效期', e.code == 'expired', e.code)


# ---------------------------------------------------------------- 注销与重载
section('9. 注销 / 重载')

d, m = fresh()
m.activate(GOOD)
m.deactivate()
ok('注销后失效', not m.active)
qs = quarantined(d)
ok('注销：凭证进隔离区而非删除', len(qs) == 1, qs)
if qs:
    ok('注销：隔离文件保留原件（可找回）',
       io.open(qs[0], encoding='utf-8').read().strip() == GOOD)

d, m = fresh()
m.activate(GOOD)
m2 = LicenseManager(d)
ok('新实例读到已激活状态', m2.active)
m2.deactivate()
ok('reload 拿到磁盘最新状态（旧实例）', m.reload() is not None and not m.active)

ok('reset_manager 可重建单例', callable(getattr(L, 'reset_manager', None)))

# ================================================================
print(f'\n{"=" * 46}')
print(f'通过 {PASS} 项，失败 {FAIL} 项')
if FAILURES:
    print('失败清单：')
    for f in FAILURES:
        print(' -', f)
sys.exit(1 if FAIL else 0)
