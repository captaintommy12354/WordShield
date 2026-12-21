"""用 boto3（权威实现）对照测试 R2，判断是我的 SigV4 有 bug 还是权限/凭证问题。

凭证从 tools/_r2_credentials.json 读，不出现在命令行。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2_upload as R

import boto3
from botocore.config import Config

cred = R.load_cred()
print('endpoint:', cred['endpoint'])
print('bucket  :', cred['bucket'])
print('ak      :', cred['access_key_id'][:8] + '...')
print()

s3 = boto3.client(
    's3',
    endpoint_url=cred['endpoint'],
    aws_access_key_id=cred['access_key_id'],
    aws_secret_access_key=cred['secret_access_key'],
    region_name='auto',
    config=Config(signature_version='s3v4', retries={'max_attempts': 1}),
)

print('=== 1) list_objects_v2 ===')
try:
    r = s3.list_objects_v2(Bucket=cred['bucket'], MaxKeys=10)
    print('OK, count =', r.get('KeyCount'))
    for o in r.get('Contents', []):
        print('   ', o['Key'], o['Size'])
except Exception as e:
    print('FAIL:', type(e).__name__, e)

print()
print('=== 2) put_object 小测试 ===')
try:
    r = s3.put_object(Bucket=cred['bucket'], Key='_sigv4_probe.txt',
                      Body=b'probe-ok', ContentType='text/plain')
    print('OK, etag =', r.get('ETag'))
except Exception as e:
    print('FAIL:', type(e).__name__, e)

print()
print('=== 3) head_object 复核 ===')
try:
    r = s3.head_object(Bucket=cred['bucket'], Key='_sigv4_probe.txt')
    print('OK, size =', r['ContentLength'], 'type =', r['ContentType'])
except Exception as e:
    print('FAIL:', type(e).__name__, e)
