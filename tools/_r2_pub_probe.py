"""探测 r2.dev 公开直链为什么 403。"""
import sys
import os
import urllib.request
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2_upload as R

cred = R.load_cred()
PUB = cred['public_url']
KEY = 'WordShield_v1.13.6.zip'

tests = [
    ('HEAD 对象', f'{PUB}/{KEY}', 'HEAD'),
    ('GET 对象(前 1KB, Range)', f'{PUB}/{KEY}', 'GET_RANGE'),
    ('GET 根', f'{PUB}/', 'GET'),
    ('GET _probe.txt', f'{PUB}/_probe.txt', 'GET'),
]

for tag, url, how in tests:
    print(f'--- {tag}: {url} ---')
    try:
        if how == 'HEAD':
            req = urllib.request.Request(url, method='HEAD')
        elif how == 'GET_RANGE':
            req = urllib.request.Request(url, method='GET')
            req.add_header('Range', 'bytes=0-1023')
        else:
            req = urllib.request.Request(url, method='GET')
        with urllib.request.urlopen(req, timeout=40) as r:
            body = r.read(200)
            print('  STATUS', r.status)
            print('  LEN   ', r.headers.get('Content-Length'))
            print('  TYPE  ', r.headers.get('Content-Type'))
            print('  CF-RAY', r.headers.get('CF-RAY'))
            print('  SERVER', r.headers.get('Server'))
            print('  BODY  ', body[:200])
    except urllib.error.HTTPError as e:
        print('  HTTP', e.code)
        print('  hdrs:', dict(e.headers))
        try:
            print('  body:', e.read()[:300])
        except Exception:
            pass
    except Exception as e:
        print('  ERR', type(e).__name__, e)
    print()
