"""调试 R2 SigV4：打印规范请求，并试几种变体。"""
import hashlib, hmac, sys, os, datetime, urllib.parse, urllib.request, urllib.error, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2_upload as R

cred = R.load_cred()
print('AK:', cred['access_key_id'])
print('endpoint:', cred['endpoint'])
print('bucket:', cred['bucket'])
print('public:', cred.get('public_url'))
print('perms hint: (见创建页)')
print()

host = urllib.parse.urlparse(cred['endpoint']).netloc
print('host:', host)


def try_req(method, path, query, ct=True, unsigned=False, label=''):
    body = None
    ph = 'UNSIGNED-PAYLOAD' if unsigned else hashlib.sha256(b'').hexdigest()
    headers = {}
    if ct:
        headers['content-type'] = 'application/xml'
    now = datetime.datetime.now(datetime.timezone.utc)
    amz_date = now.strftime('%Y%m%dT%H%M%SZ')
    date_stamp = now.strftime('%Y%m%d')
    h = dict(headers)
    h['host'] = host
    h['x-amz-date'] = amz_date
    h['x-amz-content-sha256'] = ph
    ch_items = sorted((k.lower(), str(v).strip()) for k, v in h.items())
    canonical_headers = ''.join(f'{k}:{v}\n' for k, v in ch_items)
    signed_headers = ';'.join(k for k, _ in ch_items)
    canonical_request = '\n'.join([method, path, query, canonical_headers,
                                   signed_headers, ph])
    scope = f'{date_stamp}/auto/s3/aws4_request'
    sts = '\n'.join(['AWS4-HMAC-SHA256', amz_date, scope,
                     hashlib.sha256(canonical_request.encode()).hexdigest()])
    k = R._hmac(('AWS4' + cred['secret_access_key']).encode(), date_stamp)
    for p in ('auto', 's3', 'aws4_request'):
        k = R._hmac(k, p)
    sig = hmac.new(k, sts.encode(), hashlib.sha256).hexdigest()
    h['Authorization'] = ('AWS4-HMAC-SHA256 Credential=%s/%s, SignedHeaders=%s, Signature=%s'
                          % (cred['access_key_id'], scope, signed_headers, sig))
    url = cred['endpoint'] + path + (('?' + query) if query else '')
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    print(f'--- {label} ---')
    print('canonical_request:')
    print(canonical_request)
    print('string_to_sign:')
    print(sts)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            print('RESULT', r.status, r.read()[:300])
            return r.status
    except urllib.error.HTTPError as e:
        print('RESULT', e.code, e.read()[:300])
        try:
            print('hdrs:', dict(e.headers))
        except Exception:
            pass
        return e.code
    except Exception as e:
        print('ERR', e)
        return -1
    finally:
        print()


try_req('GET', '/wordshield', 'list-type=2', label='A: list, ct=yes, sha256(empty)')
try_req('GET', '/wordshield', 'list-type=2', unsigned=True, label='B: list, ct=yes, UNSIGNED')
try_req('GET', '/wordshield', 'list-type=2', ct=False, label='C: list, 无 content-type')
try_req('GET', '/wordshield', 'list-type=2&max-keys=10', label='D: list + max-keys')
