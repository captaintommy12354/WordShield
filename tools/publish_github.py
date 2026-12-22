# -*- coding: utf-8 -*-
"""词盾 —— GitHub 一键发版（建仓库 / 推文档 / 发 Release / 传安装包）

用法：
    set GITHUB_TOKEN=github_pat_xxx
    python tools/publish_github.py                    # 发当前版本
    python tools/publish_github.py --repo wordshield  # 指定仓库（默认 wordshield）
    python tools/publish_github.py --dry-run          # 只打印要做什么，不联网

★ 安全：token 只从环境变量 GITHUB_TOKEN 读，**绝不写进任何文件、日志或记忆**。
  脚本输出里也不会回显 token。

★ 需要的 token 权限（缺一项就会 403）：
  - 建仓库：fine-grained 需要 **Administration: Read and write**（且 Repository
    access 不能只限定单个仓库）；或者直接用 classic token（ghp_）勾 **repo** 最简单。
  - 推文档 / 发 Release / 传附件：**Contents: Read and write**
"""
import argparse
import base64
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
from version import VERSION  # noqa: E402  版本号唯一来源

API = 'https://api.github.com'
UPLOAD = 'https://uploads.github.com'
UA = 'wordshield-publish'


def _token():
    t = os.environ.get('GITHUB_TOKEN', '').strip()
    if not t:
        raise SystemExit('!! 未设置环境变量 GITHUB_TOKEN')
    return t


def req(method, path, data=None, raw=None, ctype=None, host=API, timeout=180):
    """返回 (status, bytes)。不做任何 token 回显。"""
    h = {'Authorization': 'Bearer ' + _token(),
         'Accept': 'application/vnd.github+json',
         'X-GitHub-Api-Version': '2022-11-28',
         'User-Agent': UA}
    body = None
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        h['Content-Type'] = 'application/json'
    if raw is not None:
        body = raw
        h['Content-Type'] = ctype or 'application/octet-stream'
    r = urllib.request.Request(host + path, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--owner', default='captaintommy12354')
    ap.add_argument('--repo', default='WordShield')
    # ★附件名必须用英文：GitHub asset 上传接口会把中文名吃掉
    #   （实测「词盾_v1.13.6.zip」传上去变成「_v1.13.6.zip」）
    ap.add_argument('--asset-name', default=None,
                    help='Release 附件名，默认 WordShield_v<版本>.zip')
    ap.add_argument('--zip', default=None, help='本地压缩包路径')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    tag = 'v' + VERSION
    rel = os.path.join(ROOT, 'release')
    asset_name = a.asset_name or f'WordShield_v{VERSION}.zip'
    zip_path = a.zip or os.path.join(rel, asset_name)
    docs = ['README.md', 'SMARTSCREEN.md', f'RELEASE_NOTES_v{VERSION}.md']

    print(f'版本 {VERSION}  仓库 {a.owner}/{a.repo}  tag {tag}')
    if a.dry_run:
        print('[dry-run] 将推送文档:', docs)
        print('[dry-run] 将上传附件:', zip_path,
              os.path.exists(zip_path) and '(存在)' or '(缺失!)')
        return 0

    base = f'/repos/{a.owner}/{a.repo}'

    # ---------- 1. 仓库（不存在就建） ----------
    st, b = req('GET', base)
    if st == 404:
        st, b = req('POST', '/user/repos', {
            'name': a.repo,
            'description': ('词盾 WordShield - Never lose an AI prompt again. '
                            'Auto-captures everything you type into ChatGPT / '
                            'Claude / Copilot / any Windows app, and stores it '
                            '100% locally.'),
            'homepage': 'https://wordshield.app.workbuddy.host/',
            'private': False, 'has_issues': True, 'has_wiki': False,
        })
        if st in (200, 201):
            print('[1] 仓库已创建 ->', json.loads(b).get('html_url'))
        else:
            print(f'[1] 建仓库失败 {st}:', b[:400].decode('utf-8', 'replace'))
            print('    多半是 token 缺少 Administration 权限，换 classic token 勾 repo 即可')
            return 1
    elif st == 200:
        d = json.loads(b)
        print('[1] 仓库已存在 ->', d.get('html_url'), '| private:', d.get('private'))
    else:
        print(f'[1] 查询仓库失败 {st}:', b[:300].decode('utf-8', 'replace'))
        return 1

    # ---------- 2. 推文档 ----------
    for name in docs:
        p = os.path.join(rel, name)
        if not os.path.exists(p):
            print(f'[2] 跳过（不存在）: {name}')
            continue
        content = base64.b64encode(open(p, 'rb').read()).decode()
        # 已存在则带上 sha 覆盖
        st0, b0 = req('GET', f'{base}/contents/{name}')
        sha = json.loads(b0).get('sha') if st0 == 200 else None
        payload = {'message': f'docs: {name} for {tag}',
                   'content': content, 'branch': 'main'}
        if sha:
            payload['sha'] = sha
        st, b = req('PUT', f'{base}/contents/{name}', payload)
        print(f'[2] {name}: {st}',
              'OK' if st in (200, 201) else b[:200].decode('utf-8', 'replace'))

    # ---------- 3. 建 Release ----------
    # ★ GitHub 面向海外，正文用英文优先的 RELEASE_BODY.md；
    #   没有它才回退到中文的 RELEASE_NOTES。
    body_p = os.path.join(rel, 'RELEASE_BODY.md')
    notes_p = os.path.join(rel, f'RELEASE_NOTES_v{VERSION}.md')
    if os.path.exists(body_p):
        body = open(body_p, encoding='utf-8').read()
        print('[3] 正文来源: RELEASE_BODY.md（英文优先）')
    elif os.path.exists(notes_p):
        body = open(notes_p, encoding='utf-8').read()
        print('[3] 正文来源: RELEASE_NOTES（回退）')
    else:
        body = tag
    st, b = req('POST', f'{base}/releases', {
        'tag_name': tag, 'name': f'词盾 v{VERSION}',
        'body': body, 'draft': False, 'prerelease': False,
    })
    if st not in (200, 201):
        if st == 422 and 'already_exists' in b.decode('utf-8', 'replace'):
            st, b = req('GET', f'{base}/releases/tags/{tag}')
            print('[3] Release 已存在，复用')
        else:
            print(f'[3] 建 Release 失败 {st}:', b[:400].decode('utf-8', 'replace'))
            return 1
    rel_id = json.loads(b).get('id')
    print(f'[3] Release 就绪 id={rel_id}')

    # ---------- 4. 传安装包 ----------
    if not os.path.exists(zip_path):
        print('[4] !! 找不到压缩包:', zip_path)
        return 1
    # ★附件名用传入的英文名，不取本地文件名（中文名会被 GitHub 吃掉）
    name = asset_name
    ctype = mimetypes.guess_type(name)[0] or 'application/zip'
    raw = open(zip_path, 'rb').read()
    # ★ 幂等：先把这个 Release 下的旧附件全清掉，再传。
    #   只删"同名"是不够的——上次中文名被吃掉变成 "_v1.13.6.zip"，
    #   名字对不上就永远删不掉，还留个半截文件在发布页上。
    st_a, b_a = req('GET', f'{base}/releases/{rel_id}/assets?per_page=100')
    if st_a == 200:
        for ast in json.loads(b_a):
            st_d, _ = req('DELETE', f"{base}/releases/assets/{ast['id']}")
            print(f"[4] 清理旧附件 {ast.get('name')}: {st_d}")
            sys.stdout.flush()
    print(f'[4] 上传 {name}  {len(raw)/1024/1024:.1f} MB ...')
    sys.stdout.flush()
    st, b = req('POST',
                f'{base}/releases/{rel_id}/assets?name={urllib.parse.quote(name)}',
                raw=raw, ctype=ctype, host=UPLOAD, timeout=1800)
    if st not in (200, 201):
        print(f'[4] 上传失败 {st}:', b[:400].decode('utf-8', 'replace'))
        return 1
    d = json.loads(b)
    print('[4] 上传完成  下载量字段:', d.get('download_count'))
    print()
    print('下载直链:',
          f'https://github.com/{a.owner}/{a.repo}/releases/download/{tag}/'
          f'{urllib.parse.quote(name)}')
    print('发布页  :', f'https://github.com/{a.owner}/{a.repo}/releases/tag/{tag}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
