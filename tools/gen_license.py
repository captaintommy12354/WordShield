"""
授权码签发工具（服务端专用 —— 私钥用这个，软件里只有公钥）

交互用法：
    python gen_license.py

命令行用法：
    # 给指定机器码签发 365 天 VIP（含 AI）
    python gen_license.py --mid XXXX-XXXX-... --name 船长 --days 365 --feat ai
    # 永久授权
    python gen_license.py --mid XXXX-XXXX-... --name 船长 --days 0 --feat all
    # 从用户发来的申请文件签发
    python gen_license.py --request request.json --name 船长 --days 365 --feat ai
    # 宽松模式（换硬件不失效，防误伤客户）
    python gen_license.py --mid XXXX-... --days 365 --feat ai --loose

产出授权码形如：WSLIC1.<payload>.<signature>
把整串发给用户，他在软件里「激活授权」粘贴即可。
"""
import os
import sys
import json
import base64
import argparse
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), 'src')
PRIV_PEM = os.path.join(HERE, '_private_key.pem')
OUT_DIR = os.path.join(HERE, 'licenses')

sys.path.insert(0, SRC)

PREFIX = 'WSLIC1'


def _b64e(b: bytes) -> str:
    return base64.b64encode(b).decode('ascii').replace('+', '-').replace('/', '_').rstrip('=')


def sign_payload(payload: dict) -> str:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    if not os.path.exists(PRIV_PEM):
        raise SystemExit(f'找不到私钥 {PRIV_PEM}，请先运行 gen_keys.py')

    with open(PRIV_PEM, 'rb') as f:
        key = serialization.load_pem_private_key(f.read(), password=None)

    body = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':')).encode('utf-8')
    sig = key.sign(body, padding.PKCS1v15(), hashes.SHA256())
    return f'{PREFIX}.{_b64e(body)}.{_b64e(sig)}'


def build(mid: str, alt=None, name: str = '', days: int = 365,
          feat=None, loose: bool = False, plan: str = '', email: str = '',
          order: str = '') -> dict:
    # ★ v1.13.7 起：不传机器码 = 签发【通用码】，不绑机器。
    #   客户付款后零动作，粘贴即用，换电脑也不用重签。
    #   传了机器码才绑定（用于对个别滥用客户）。
    mid_clean = (mid or '').strip().replace('-', '').lower()
    if mid_clean:
        if len(mid_clean) != 32:
            raise SystemExit(f'机器码长度不对（应为 32 位，去掉横线后）：{mid}')
        fp = mid_clean
    else:
        fp = None

    exp = None
    if days and days > 0:
        exp = (datetime.date.today() + datetime.timedelta(days=days)).isoformat()

    # ★ 新增字段（plan/email/order）对老版本软件完全安全：
    #   parse_license() 用 data.get() 读字段，没有白名单校验，未知字段直接忽略。
    #   所以加了这些字段后，已发出的旧授权码不会失效，老 exe 也能正常验证新码。
    return {
        'v': 1,
        'id': 'WS' + datetime.datetime.now().strftime('%m%d%H%M%S'),
        'name': name or '',
        'fp': fp,                      # None = 通用码（不绑机器）
        'alt': sorted(set(alt or [])),
        'loose': bool(loose),
        'feat': feat or ['ai'],
        'exp': exp,
        'iat': datetime.date.today().isoformat(),
        'mach': 1,
        'plan': (plan or '').strip().lower() or None,
        'email': (email or '').strip().lower() or None,
        'order': (order or '').strip() or None,
    }


def interactive():
    print('=' * 62)
    print(' 词盾授权码签发工具')
    print('=' * 62)
    print('1) 为本机签发（自动读取本机机器码）')
    print('2) 输入机器码签发')
    print('3) 载入用户发来的申请文件（request.json）')
    choice = input('\n请选择 [1/2/3]: ').strip() or '1'

    alt = []
    if choice == '1':
        from services.license import export_request
        req = export_request()
        mid = req['mid']
        alt = req['alt']
        print(f'\n本机机器码: {mid}')
    elif choice == '3':
        p = input('申请文件路径: ').strip().strip('"')
        with open(p, 'r', encoding='utf-8') as f:
            req = json.load(f)
        mid = req['mid']
        alt = req.get('alt', [])
        nm = req.get('name', '')
        print(f'\n机器码: {mid}   申请人备注: {nm}')
    else:
        mid = input('机器码 (XXXX-XXXX-...): ').strip()

    name = input('授权给（姓名/备注，可留空）: ').strip()
    feat_in = input('功能 [ai/all] (默认 ai): ').strip().lower() or 'ai'
    feat = ['all'] if feat_in == 'all' else ['ai']
    days_in = input('有效期天数 (0=永久，默认 365): ').strip() or '365'
    days = int(days_in)
    loose = input('宽松模式？换主板/CPU 也不失效 [y/N]: ').strip().lower() == 'y'

    payload = build(mid, alt, name, days, feat, loose)
    code = sign_payload(payload)
    return payload, code


# ---------------------------------------------------------------- 套餐预设
# ★双轨定价铁律：美元是独立锚定的海外心理价位，绝不是人民币 ÷ 汇率。
#   这里的 days 只管"授权多久"，价格以 plans.py 为准，两边不要互相算。
PLAN_PRESETS = {
    'free':     dict(days=None, feat='ai',  note='免费版（一般不用签发）'),
    'pro':      dict(days=365,  feat='all', note='专业版 ¥99/年 · $69.9/年'),
    'lifetime': dict(days=0,    feat='all', note='终身版 ¥199 一次性 · $99.9（永久）'),
    'team':     dict(days=365,  feat='all', note='企业版 ¥299/年起 · $299/年起'),
}

LEDGER = os.path.join(OUT_DIR, '_ledger.csv')


def append_ledger(payload, code_file):
    """台账：这就是 0 成本版「管理后台」。没有它，10 单以后你会忘光谁买了什么。"""
    import csv
    os.makedirs(OUT_DIR, exist_ok=True)
    new = not os.path.exists(LEDGER)
    with open(LEDGER, 'a', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['issued_at', 'license_id', 'plan', 'name', 'email',
                        'order', 'machine_fp', 'expires', 'loose', 'code_file'])
        w.writerow([
            datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            payload['id'],
            payload.get('plan') or '',
            payload.get('name') or '',
            payload.get('email') or '',
            payload.get('order') or '',
            payload.get('fp') or '通用码',
            payload.get('exp') or '永久',
            'Y' if payload.get('loose') else '',
            code_file,
        ])
    return LEDGER


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mid', help='机器码（★不传=通用码，不绑机器，客户零动作）')
    ap.add_argument('--request', help='申请文件路径')
    ap.add_argument('--name', default='', help='授权给（姓名/备注）')
    ap.add_argument('--email', default='', help='买家邮箱（强烈建议填，换机时用来认人）')
    ap.add_argument('--order', default='', help='订单号（PayPal 交易号）')
    ap.add_argument('--plan', default='',
                    choices=list(PLAN_PRESETS.keys()),
                    help='套餐：pro / lifetime / team（自动套用对应天数）')
    ap.add_argument('--days', type=int, default=365)
    ap.add_argument('--feat', default='ai')
    ap.add_argument('--loose', action='store_true')
    ap.add_argument('--no-bind', action='store_true',
                    help='★签通用码：不绑机器，客户零动作，换电脑也不用重签（对外销售默认用它）')
    args = ap.parse_args()

    # 套餐预设只在你没手动指定 days / feat 时生效，手动优先
    days = args.days
    feat_in = args.feat
    if args.plan:
        p = PLAN_PRESETS[args.plan]
        if args.days == 365 and p['days'] is not None:
            days = p['days']
        if args.feat == 'ai' and p['feat'] == 'all':
            feat_in = 'all'

    if args.mid or args.request or args.no_bind:
        alt = []
        email = args.email
        name = args.name
        mid = args.mid
        if args.request:
            with open(args.request, 'r', encoding='utf-8') as f:
                req = json.load(f)
            mid = req['mid']
            alt = req.get('alt', [])
            email = email or req.get('email', '')
            name = name or req.get('name', '')
        else:
            mid = args.mid
        feat = ['all'] if feat_in == 'all' else ['ai']
        payload = build(mid, alt, name, days, feat, args.loose,
                        plan=args.plan, email=email, order=args.order)
        code = sign_payload(payload)
    else:
        payload, code = interactive()

    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, f"{payload['id']}.txt")
    with open(out, 'w', encoding='utf-8') as f:
        f.write(code)

    led = append_ledger(payload, os.path.basename(out))

    print()
    print('-' * 62)
    print('授权对象 :', payload['name'] or '(未填写)')
    print('买家邮箱 :', payload.get('email') or '(未填写 —— 换机时不好认人)')
    print('套餐     :', payload.get('plan') or '(未指定)',
          '—', PLAN_PRESETS.get(payload.get('plan') or '', {}).get('note', ''))
    print('订单号   :', payload.get('order') or '(未填写)')
    print('授权编号 :', payload['id'])
    print('绑定机器 :', payload['fp'] or '通用码（不绑机器，任意电脑可激活）')
    print('功能     :', ', '.join(payload['feat']))
    print('有效期至 :', payload['exp'] or '永久')
    print('宽松模式 :', '是' if payload['loose'] else '否')
    print('-' * 62)
    print('授权码（整行复制发给用户）:')
    print()
    print(code)
    print()
    print(f'已保存到: {out}')
    print(f'已记账  : {led}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
