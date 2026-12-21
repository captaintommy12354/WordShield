"""试 R2 端点 / 寻址风格变体，定位 AccessDenied 根因。"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2_upload as R

import boto3
from botocore.config import Config

cred = R.load_cred()
ACC = cred['account_id']
BUCKET = cred['bucket']

variants = [
    ('默认端点 / path-style', f'https://{ACC}.r2.cloudflarestorage.com', 'path'),
    ('us 管辖端点 / path', f'https://{ACC}.us.r2.cloudflarestorage.com', 'path'),
    ('默认端点 / virtual-hosted', f'https://{ACC}.r2.cloudflarestorage.com', 'virtual'),
    ('无 region(us-east-1)', f'https://{ACC}.r2.cloudflarestorage.com', 'path'),
]

for i, (tag, ep, style) in enumerate(variants):
    region = 'us-east-1' if '无 region' in tag else 'auto'
    kw = dict(endpoint_url=ep,
              aws_access_key_id=cred['access_key_id'],
              aws_secret_access_key=cred['secret_access_key'],
              region_name=region,
              config=Config(signature_version='s3v4', retries={'max_attempts': 1}))
    if style == 'virtual':
        kw['config'] = Config(signature_version='s3v4', retries={'max_attempts': 1},
                              s3={'addressing_style': 'virtual'})
    s3 = boto3.client('s3', **kw)
    print(f'--- {tag}  region={region} ---')
    try:
        r = s3.list_objects_v2(Bucket=BUCKET, MaxKeys=5)
        print('   LIST OK, KeyCount =', r.get('KeyCount'))
        for o in r.get('Contents', []):
            print('      ', o['Key'], o['Size'])
    except Exception as e:
        print('   LIST FAIL:', type(e).__name__, str(e)[:160])
    try:
        r = s3.put_object(Bucket=BUCKET, Key='_probe.txt', Body=b'ok')
        print('   PUT  OK, etag =', r.get('ETag'))
    except Exception as e:
        print('   PUT  FAIL:', type(e).__name__, str(e)[:160])
    print()
