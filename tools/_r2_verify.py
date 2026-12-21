"""不下载 48MB，用 HEAD 拿 ETag(S3 简单上传 = MD5) + Content-Length 与本地比对，
确认桶里的 zip 就是本地那个完整文件。
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2_upload as R

cred = R.load_cred()
LOCAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     'release', 'WordShield_v1.13.6.zip')
KEY = os.path.basename(LOCAL)

size = os.path.getsize(LOCAL)
md5 = hashlib.md5()
sha = hashlib.sha256()
with open(LOCAL, 'rb') as f:
    for c in iter(lambda: f.read(1 << 20), b''):
        md5.update(c); sha.update(c)

print('本地:')
print('  size   :', size)
print('  md5    :', md5.hexdigest())
print('  sha256 :', sha.hexdigest())

st, resp, hd = R.r2_request(cred, 'HEAD', KEY)
print()
print('HEAD ->', st)
cl = hd.get('Content-Length') or hd.get('content-length')
etag = (hd.get('ETag') or hd.get('etag') or '').strip('"')
ct = hd.get('Content-Type') or hd.get('content-type')
lm = hd.get('Last-Modified') or hd.get('last-modified')
print('  Content-Length:', cl)
print('  ETag          :', etag)
print('  Content-Type  :', ct)
print('  Last-Modified :', lm)

print()
ok_size = cl and int(cl) == size
ok_md5 = etag.lower() == md5.hexdigest().lower()
print('大小一致 :', ok_size)
print('MD5 一致 :', ok_md5, '(ETag == 本地 MD5)' if ok_md5 else '')
print()
print('>>> 结论:', '桶内文件与本地完全一致，无需重传' if (ok_size and ok_md5)
      else '不一致，需要重传')

# 顺便校验公开直链
if cred.get('public_url'):
    import urllib.request
    url = f'{cred["public_url"].rstrip("/")}/{KEY}'
    print()
    print('公开直链:', url)
    try:
        req = urllib.request.Request(url, method='HEAD')
        with urllib.request.urlopen(req, timeout=40) as r:
            print('  ->', r.status, 'len=', r.headers.get('Content-Length'),
                  'type=', r.headers.get('Content-Type'))
    except Exception as e:
        print('  -> 失败:', e)
