"""修正凭证里的 endpoint 为 US 管辖专用端点。不打印任何密钥。"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CRED = os.path.join(ROOT, 'tools', '_r2_credentials.json')

with open(CRED, encoding='utf-8') as f:
    c = json.load(f)

old = c['endpoint']
acc = c['account_id']
new = f'https://{acc}.us.r2.cloudflarestorage.com'
c['endpoint'] = new
c['jurisdiction'] = 'us'
c['note'] = ('★桶建在 US 管辖下，必须用 .us.r2.cloudflarestorage.com，'
             '默认端点 https://<acc>.r2.cloudflarestorage.com 一律 AccessDenied')

with open(CRED, 'w', encoding='utf-8') as f:
    json.dump(c, f, ensure_ascii=False, indent=2)

print('endpoint 已修正:')
print('  old:', old)
print('  new:', new)
print('  ak  :', c['access_key_id'][:8] + '...')
