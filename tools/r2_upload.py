"""Cloudflare R2 上传器 —— 纯标准库 AWS SigV4，零第三方依赖。

★ 为什么不用浏览器 UI 上传：dashboard 的 file input 上传 48 MB 实测卡死
  （进度条 70s 后消失、桶仍 0 B）。官方对大文件本来就推荐 S3 兼容 API。

凭证来源（按优先级）:
  1. 环境变量 R2_ACCESS_KEY_ID / R2_SECRET_ACCESS_KEY / R2_ACCOUNT_ID
  2. tools/_r2_credentials.json（本地，已在 .gitignore）

用法:
  python tools/r2_upload.py release/WordShield_v1.13.6.zip
  python tools/r2_upload.py release/WordShield_v1.13.6.zip --key WordShield_v1.13.6.zip
  python tools/r2_upload.py --list
  python tools/r2_upload.py --check WordShield_v1.13.6.zip
"""
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CRED = os.path.join(ROOT, 'tools', '_r2_credentials.json')

REGION = 'auto'
SERVICE = 's3'


def log(s):
    print(s, flush=True)


# ------------------------------ 凭证 ------------------------------
def load_cred():
    ak = os.environ.get('R2_ACCESS_KEY_ID')
    sk = os.environ.get('R2_SECRET_ACCESS_KEY')
    acc = os.environ.get('R2_ACCOUNT_ID')
    bucket = os.environ.get('R2_BUCKET')
    pub = os.environ.get('R2_PUBLIC_URL')
    if ak and sk and acc:
        return dict(access_key_id=ak, secret_access_key=sk, account_id=acc,
                    bucket=bucket or 'wordshield', public_url=pub or '')
    if os.path.exists(CRED):
        with open(CRED, encoding='utf-8') as f:
            return json.load(f)
    raise SystemExit('!! 没有 R2 凭证。先跑 python tools/cf_token2.py 创建，'
                     '或设置环境变量 R2_ACCESS_KEY_ID / R2_SECRET_ACCESS_KEY / R2_ACCOUNT_ID')


# ------------------------------ SigV4 ------------------------------
def _hmac(key, msg):
    return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()


def sign_request(cred, method, host, path, query, headers, payload_hash):
    """返回补全了 Authorization / x-amz-date / x-amz-content-sha256 的 headers 副本。"""
    ak, sk = cred['access_key_id'], cred['secret_access_key']
    now = datetime.datetime.now(datetime.timezone.utc)
    amz_date = now.strftime('%Y%m%dT%H%M%SZ')
    date_stamp = now.strftime('%Y%m%d')

    h = dict(headers)
    h['host'] = host
    h['x-amz-date'] = amz_date
    h['x-amz-content-sha256'] = payload_hash

    # canonical headers：小写名排序，值 strip
    ch_items = sorted((k.lower(), str(v).strip()) for k, v in h.items())
    canonical_headers = ''.join(f'{k}:{v}\n' for k, v in ch_items)
    signed_headers = ';'.join(k for k, _ in ch_items)

    canonical_request = '\n'.join([
        method.upper(),
        path,
        query,
        canonical_headers,
        signed_headers,
        payload_hash,
    ])

    scope = f'{date_stamp}/{REGION}/{SERVICE}/aws4_request'
    string_to_sign = '\n'.join([
        'AWS4-HMAC-SHA256',
        amz_date,
        scope,
        hashlib.sha256(canonical_request.encode('utf-8')).hexdigest(),
    ])

    k = _hmac(('AWS4' + sk).encode('utf-8'), date_stamp)
    k = _hmac(k, REGION)
    k = _hmac(k, SERVICE)
    k = _hmac(k, 'aws4_request')
    sig = hmac.new(k, string_to_sign.encode('utf-8'), hashlib.sha256).hexdigest()

    h['Authorization'] = (
        f'AWS4-HMAC-SHA256 Credential={ak}/{scope}, '
        f'SignedHeaders={signed_headers}, Signature={sig}'
    )
    return h


def r2_request(cred, method, key, body=None, content_type='application/zip',
               extra_query=''):
    host = urllib.parse.urlparse(cred['endpoint']).netloc
    bucket = cred['bucket']
    path = f'/{bucket}/{urllib.parse.quote(key, safe="/~")}' if key else f'/{bucket}'
    payload_hash = hashlib.sha256(body or b'').hexdigest()
    headers = {'content-type': content_type}
    if body is not None:
        headers['content-length'] = str(len(body))
    headers = sign_request(cred, method, host, path, extra_query, headers, payload_hash)

    url = f'{cred["endpoint"]}{path}'
    if extra_query:
        url += '?' + extra_query
    req = urllib.request.Request(url, data=body, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:800], dict(e.headers)


# ------------------------------ 动作 ------------------------------
def do_upload(cred, local, key):
    size = os.path.getsize(local)
    log(f'文件: {local}')
    log(f'大小: {size} bytes ({size/1024/1024:.2f} MB)')
    log(f'目标: s3://{cred["bucket"]}/{key}')

    sha = hashlib.sha256()
    with open(local, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            sha.update(chunk)
    log(f'SHA-256: {sha.hexdigest()}')

    t0 = time.time()
    with open(local, 'rb') as f:
        body = f.read()
    log(f'读盘 {time.time()-t0:.1f}s，开始 PUT...')

    t1 = time.time()
    st, resp, _ = r2_request(cred, 'PUT', key, body)
    dt = time.time() - t1
    log(f'PUT -> {st}  ({dt:.1f}s, {size/1024/1024/max(dt,0.01):.1f} MB/s)')
    if st != 200:
        log('响应: ' + resp.decode('utf-8', 'ignore')[:600])
        return 1

    log('上传成功')
    # HEAD 复核
    st2, _, hd = r2_request(cred, 'HEAD', key)
    cl = hd.get('Content-Length') or hd.get('content-length')
    log(f'HEAD -> {st2}  size={cl}  (本地 {size})')
    if cl and int(cl) == size:
        log('>>> 大小一致，落桶确认')
    else:
        log('!! 大小不一致')

    if cred.get('public_url'):
        url = f'{cred["public_url"].rstrip("/")}/{key}'
        log(f'>>> 公开直链: {url}')
        # 公网校验
        try:
            req = urllib.request.Request(url, method='HEAD')
            with urllib.request.urlopen(req, timeout=30) as r:
                log(f'>>> 公网 HEAD: {r.status} len={r.headers.get("Content-Length")} '
                    f'type={r.headers.get("Content-Type")}')
        except Exception as e:
            log('!! 公网校验失败: ' + str(e))
    return 0


def do_list(cred):
    st, resp, _ = r2_request(cred, 'GET', '', content_type='application/xml',
                             extra_query='list-type=2')
    log(f'LIST -> {st}')
    txt = resp.decode('utf-8', 'ignore')
    if st != 200:
        log(txt[:600]); return 1
    import re as _re
    keys = _re.findall(r'<Key>(.*?)</Key>', txt)
    sizes = _re.findall(r'<Size>(\d+)</Size>', txt)
    log(f'共 {len(keys)} 个对象:')
    for k, s in zip(keys, sizes):
        log(f'  {k}  {int(s)/1024/1024:.2f} MB')
    return 0


def do_delete(cred, key):
    st, resp, _ = r2_request(cred, 'DELETE', key, content_type='application/xml')
    log(f'DELETE {key} -> {st}')
    if st not in (200, 204):
        log(resp.decode('utf-8', 'ignore')[:400])
        return 1
    log('已删除')
    return 0


def do_check(cred, key):
    if not cred.get('public_url'):
        log('!! 凭证里没有 public_url'); return 1
    url = f'{cred["public_url"].rstrip("/")}/{key}'
    try:
        req = urllib.request.Request(url, method='HEAD')
        with urllib.request.urlopen(req, timeout=30) as r:
            log(f'{url}\n  -> {r.status} len={r.headers.get("Content-Length")} '
                f'type={r.headers.get("Content-Type")} etag={r.headers.get("etag")}')
            return 0
    except Exception as e:
        log(f'{url}\n  -> 失败: {e}'); return 1


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = [a for a in sys.argv[1:] if a.startswith('--')]

    if '--list' in flags:
        return do_list(load_cred())
    if '--delete' in flags:
        return do_delete(load_cred(), args[0] if args else '')
    if '--check' in flags:
        cred = load_cred()
        return do_check(cred, args[0] if args else 'WordShield_v1.13.6.zip')

    if not args:
        print(__doc__); return 1
    local = args[0]
    if not os.path.isabs(local):
        local = os.path.join(ROOT, local)
    if not os.path.exists(local):
        log('!! 文件不存在: ' + local); return 1
    key = None
    if '--key' in flags:
        key = sys.argv[sys.argv.index('--key') + 1]
    key = key or os.path.basename(local)
    return do_upload(load_cred(), local, key)


if __name__ == '__main__':
    sys.exit(main())
