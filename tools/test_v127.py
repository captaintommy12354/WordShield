"""
v1.12.7 专项自测

覆盖三块新功能：
  A. 列表多行换行（PromptDelegate）
  B. 离线授权系统（签名/篡改/过期/换机/时钟回拨/功能门禁）
  C. 内置引擎 + 配额（混淆还原 / 每日限额 / 界面不泄露）

运行：python test_v127.py
"""
import os
import sys
import json
import time
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, 'src')
sys.path.insert(0, SRC)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

PASS = 0
FAIL = 0


def ok(name, cond, extra=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f'  ✅ {name}')
    else:
        FAIL += 1
        print(f'  ❌ {name}  {extra}')


def section(title):
    print()
    print('=' * 60)
    print(' ', title)
    print('=' * 60)


# ============================================================ A. 多行换行

def test_wrap():
    section('A. 列表多行显示')
    from PyQt6.QtWidgets import QApplication, QListWidget
    from PyQt6.QtGui import QFontMetrics
    from PyQt6.QtCore import Qt

    app = QApplication.instance() or QApplication(sys.argv)

    # 直接测 _wrap（不依赖字体渲染环境）
    from ui.main_window import PromptDelegate
    lw = QListWidget()
    dg = PromptDelegate(lw, max_lines=6)
    fm = QFontMetrics(app.font())

    # 1) 长文本必须断成多行
    long_text = '这是一段很长的中文提示词内容，' * 12
    lines = dg._wrap(fm, long_text, 300, 6)
    ok('长文本被断成多行', len(lines) > 1, f'lines={len(lines)}')
    ok('行数不超过上限', len(lines) <= 6, f'lines={len(lines)}')

    # 2) 原文的换行必须被保留（这是船长的核心诉求）
    para = '第一段内容\n第二段内容\n第三段内容'
    lines2 = dg._wrap(fm, para, 300, 6)
    ok('原文换行被保留为多行', len(lines2) == 3, f'lines={len(lines2)} -> {lines2}')
    ok('第一行是第一段', lines2[0].startswith('第一段'), lines2[0])

    # 3) 单段短文本不应被拆
    ok('短文本只占一行', len(dg._wrap(fm, '简短', 300, 6)) == 1)

    # 4) 超长被截断时末行带省略号
    huge = '啊' * 5000
    lines4 = dg._wrap(fm, huge, 300, 3)
    ok('超长截断为上限行数', len(lines4) == 3)
    ok('末行带省略标记', lines4[-1].endswith('…'), repr(lines4[-1][-10:]))

    # 5) sizeHint：多行内容必须比单行高
    idx_h = None
    from PyQt6.QtWidgets import QStyleOptionViewItem
    lw2 = QListWidget()
    dg2 = PromptDelegate(lw2, max_lines=6)
    lw2.show()
    lw2.resize(600, 400)
    from PyQt6.QtGui import QFont
    opt = QStyleOptionViewItem()
    opt.font = app.font()
    opt.rect.setWidth(560)

    class FakeIndex:
        def data(self, role):
            return None
    # 用真实 item 走一遍委托
    lw2.addItem('x')
    idx = lw2.model().index(0, 0)
    from ui.main_window import ROLE_PROMPT, ROLE_KIND, KIND_ITEM
    lw2.model().setData(idx, {'content': '短'}, ROLE_PROMPT)
    lw2.model().setData(idx, KIND_ITEM, ROLE_KIND)
    h1 = dg2.sizeHint(opt, idx).height()

    p = {'content': '第一行\n第二行\n第三行\n第四行', 'source_app': 'WorkBuddy',
         'created_at': '2026-09-18 10:00:00'}
    lw2.model().setData(idx, p, ROLE_PROMPT)
    h4 = dg2.sizeHint(opt, idx).height()
    ok('4 行内容比 1 行高', h4 > h1, f'{h1} -> {h4}')

    # 6) 缓存生效
    a = dg2._lines_for(fm, '缓存测试内容', 300)
    b = dg2._lines_for(fm, '缓存测试内容', 300)
    ok('换行结果走缓存一致', a == b)


# ============================================================ B. 授权

def test_license():
    section('B. 离线授权系统')
    from services.license import (
        parse_license, LicenseManager, LicenseError, machine_id,
        export_request, FEAT_AI, _fingerprints, collect_hardware
    )
    from services import license as L

    # 用工具签发的真实授权码
    code_file = os.path.join(BASE, 'tools', 'licenses')
    codes = []
    if os.path.isdir(code_file):
        for f in sorted(os.listdir(code_file)):
            if f.endswith('.txt'):
                codes.append(open(os.path.join(code_file, f),
                                  encoding='utf-8').read().strip())
    if not codes:
        print('  ⚠️  未找到已签发授权码，跳过签名相关用例')
        return
    code = codes[-1]

    # 1) 合法授权码能通过
    try:
        d = parse_license(code)
        ok('合法授权码验签通过', bool(d.get('name')), str(d)[:80])
    except LicenseError as e:
        ok('合法授权码验签通过', False, str(e))
        return

    # 2) 篡改 payload
    parts = code.split('.')
    try:
        parse_license(f'{parts[0]}.{parts[1][:-4]}AAAA.{parts[2]}')
        ok('篡改内容被拒绝', False)
    except LicenseError as e:
        ok('篡改内容被拒绝', e.code == 'bad_sign', e.code)

    # 3) 伪造签名
    try:
        parse_license(f'{parts[0]}.{parts[1]}.{parts[2][:-6]}xxxxxx')
        ok('伪造签名被拒绝', False)
    except LicenseError as e:
        ok('伪造签名被拒绝', e.code == 'bad_sign', e.code)

    # 4) 格式错误
    try:
        parse_license('HELLO')
        ok('格式错误被拒绝', False)
    except LicenseError as e:
        ok('格式错误被拒绝', e.code == 'bad_format', e.code)

    # 5) 换机（指纹不符）
    hw = collect_hardware()
    main, alt = _fingerprints(hw)
    ok('本机指纹可采集', bool(main))
    ok('备选指纹 3 项', len(alt) == 3, str(len(alt)))

    fake_payload = dict(d, fp='0' * 32, alt=[], loose=False)
    import base64
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    priv_p = os.path.join(BASE, 'tools', '_private_key.pem')
    if os.path.exists(priv_p):
        key = serialization.load_pem_private_key(
            open(priv_p, 'rb').read(), password=None)
        body = json.dumps(fake_payload, ensure_ascii=False, sort_keys=True,
                          separators=(',', ':')).encode('utf-8')
        sig = key.sign(body, padding.PKCS1v15(), hashes.SHA256())
        b64 = lambda b: base64.b64encode(b).decode().replace('+', '-').replace('/', '_').rstrip('=')
        other = f'WSLIC1.{b64(body)}.{b64(sig)}'
        try:
            parse_license(other)
            ok('换机（指纹不符）被拒绝', False)
        except LicenseError as e:
            ok('换机（指纹不符）被拒绝', e.code == 'bad_machine', e.code)

        # 6) 过期授权
        exp_payload = dict(d, exp='2020-01-01', loose=False)
        # 用本机真实指纹
        exp_payload['fp'] = main
        body = json.dumps(exp_payload, ensure_ascii=False, sort_keys=True,
                          separators=(',', ':')).encode('utf-8')
        sig = key.sign(body, padding.PKCS1v15(), hashes.SHA256())
        expired = f'WSLIC1.{b64(body)}.{b64(sig)}'
        try:
            parse_license(expired)
            ok('过期授权被拒绝', False)
        except LicenseError as e:
            ok('过期授权被拒绝', e.code == 'expired', e.code)

    # 7) 激活 / 门禁 / 剩余天数（用临时 APPDATA，不污染真实环境）
    tmp = tempfile.mkdtemp()
    old = os.environ.get('APPDATA')
    os.environ['APPDATA'] = tmp
    try:
        m = LicenseManager()
        ok('未激活时 active=False', not m.active)
        ok('未激活时无 AI 权限', not m.has_feature(FEAT_AI))
        m.activate(code)
        ok('激活后 active=True', m.active)
        ok('激活后有 AI 权限', m.has_feature(FEAT_AI))
        dl = m.days_left()
        # 注意：days_left() 对"永久授权"返回 None 是正确行为，
        # 不能硬断言 int —— 否则一旦最新签发的授权码是永久版，测试就误报失败。
        ok('剩余天数合法（有期限=int，永久=None）',
           dl is None or isinstance(dl, int), repr(dl))
        s = m.summary()
        ok('摘要与授权期限语义一致',
           ('永久' in s) if dl is None else ('天' in s), s)
        ok('摘要非空', bool(m.summary()), m.summary())

        # 8) 时钟回拨
        st_p = os.path.join(tmp, 'WordShield', 'license_state.json')
        if os.path.exists(st_p):
            st = json.load(open(st_p, encoding='utf-8'))
            st['last_ok'] = int(time.time()) + 86400 * 30   # 假装上次成功在 30 天后
            json.dump(st, open(st_p, 'w', encoding='utf-8'))
            m2 = LicenseManager()
            m2._data = m._data
            m2.check_clock()
            ok('时钟回拨检测生效', not m2.active)

        # 9) 注销
        m3 = LicenseManager()
        m3.deactivate()
        ok('注销后失效', not m3.active)
    finally:
        if old:
            os.environ['APPDATA'] = old
        else:
            os.environ.pop('APPDATA', None)

    # 10) 机器码格式
    mid = machine_id()
    ok('机器码格式正确', len(mid.replace('-', '')) == 32 and '-' in mid, mid)
    req = export_request()
    ok('申请文件含 mid 与 alt', 'mid' in req and len(req.get('alt', [])) >= 1)
    ok('申请文件不含原始序列号',
       not any(v for k, v in req.items() if k not in ('mid', 'alt', 'ver')))


# ============================================================ C. 内置引擎

def test_builtin():
    section('C. 内置引擎与配额')
    from services import builtin_engine as BE

    # 1) 混淆还原自洽
    samples = ['https://api.example.com/v1', 'sk-test-key-123456',
               'some-model-name', '中文也能混淆']
    ok('混淆/还原自洽', all(BE._dec(BE._enc(s)) == s for s in samples))
    ok('混淆后不含原文', BE._enc('sk-test-key-123456') != 'sk-test-key-123456')

    # 2) 未配置时不返回配置
    ok('未配置时 configured() 为布尔值', isinstance(BE.configured(), bool))
    cfg = BE.get_config()
    ok('未配置时 get_config 返回空', isinstance(cfg, dict))
    if not BE.configured():
        ok('未配置时 get_config 为空 dict', cfg == {})

    # 3) 配额统计
    tmp = tempfile.mkdtemp()
    old = os.environ.get('APPDATA')
    os.environ['APPDATA'] = tmp
    try:
        BE.reset_usage()
        ok('初始用量为 0', BE.usage_today() == 0)
        BE.consume()
        BE.consume()
        ok('调用后计数为 2', BE.usage_today() == 2, str(BE.usage_today()))
        ok('剩余额度 = 上限 - 已用', BE.quota_left() == max(0, BE.DAILY_LIMIT - 2)
           if BE.DAILY_LIMIT > 0 else True)
        BE.reset_usage()
        ok('重置后归零', BE.usage_today() == 0)
    finally:
        if old:
            os.environ['APPDATA'] = old
        else:
            os.environ.pop('APPDATA', None)

    # 4) 界面不泄露模型名
    src = open(os.path.join(SRC, 'ui', 'llm_dialog.py'), encoding='utf-8').read()
    ok('内置配置不写入界面输入框',
       'self.url_edit.setText' not in src.replace('self.url_edit.setText(p[\'base_url\'])', ''))
    ok('内置分支独立取配置', '_builtin_cfg' in src)

    # 5) 【回归守卫】内置引擎必须真的已配置
    #    v1.12.7 的事故：三项配置全是空串，通道形同虚设，但上面 4 项测试全绿。
    #    根因是只验了"管道"没验"有没有水"。这条守卫专防复发。
    ok('内置引擎已嵌入配置（configured）', BE.configured(),
       '未配置！先跑 tools/obfuscate.py --apply 嵌入密钥，再编译')
    if BE.configured():
        c = BE.get_config()
        ok('还原出接口地址', str(c.get('base_url', '')).startswith('http'),
           str(c.get('base_url'))[:30])
        ok('还原出模型名', bool(c.get('model')))
        ok('还原出密钥（长度合理）', len(str(c.get('api_key', ''))) > 20,
           str(len(str(c.get('api_key', '')))))
        ok('界面展示名不含真实模型名',
           c.get('model') not in BE.DISPLAY_NAME)
        src_be = open(os.path.join(SRC, 'services', 'builtin_engine.py'),
                      encoding='utf-8').read()
        ok('源码中不含明文密钥', c['api_key'] not in src_be)

    # 6) 可选：真实联网冒烟（设 WB_LIVE_AI=1 才跑，避免日常自测消耗额度）
    if os.environ.get('WB_LIVE_AI') == '1' and BE.configured():
        try:
            from services.llm_client import LLMConfig, LLMClient
            c = BE.get_config()
            cl = LLMClient(LLMConfig(base_url=c['base_url'], api_key=c['api_key'],
                                     model=c['model'], max_tokens=60))
            t = cl.analyze_text('写一个新年祝福，20 字以内')
            ok('内置引擎真实调用返回内容', bool(t and t.strip()), repr(t)[:80])
        except Exception as e:
            ok('内置引擎真实调用返回内容', False, f'{type(e).__name__}: {e}')
    else:
        print('  ⏭  跳过真实联网冒烟（设 WB_LIVE_AI=1 可启用）')


# ============================================================ D. 界面实例化

def test_ui():
    section('D. 界面离屏实例化')
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)

    from services.i18n import I18n
    i18n = I18n()
    i18n.load_language('zh')

    from ui.license_dialog import LicenseDialog
    try:
        d = LicenseDialog(None, i18n, vip_required=True)
        ok('授权对话框可实例化', d is not None)
        ok('机器码已显示', len(d.mid_edit.text()) == 39, d.mid_edit.text())
        txt = d.state_label.text()
        ok('状态文案已本地化', ('未授权' in txt or '已授权' in txt), txt[:40])
        d.close()
    except Exception as e:
        ok('授权对话框可实例化', False, f'{type(e).__name__}: {e}')

    # 翻译完整性：新增 key 中英对齐
    import json as _j
    zh = _j.load(open(os.path.join(SRC, 'translations', 'zh.json'), encoding='utf-8'))
    en = _j.load(open(os.path.join(SRC, 'translations', 'en.json'), encoding='utf-8'))
    ok('中英 key 数量一致', len(zh) == len(en), f'{len(zh)} vs {len(en)}')
    missing = [k for k in zh if k not in en]
    ok('无缺失英文翻译', not missing, str(missing[:5]))
    need = ['lic_title', 'btn_activate', 'ai_engine_builtin', 'ai_quota_out',
            'lic_need_vip_msg', 'ai_builtin_unset']
    ok('关键新 key 已就位', all(k in zh for k in need),
       str([k for k in need if k not in zh]))


def test_dedup_revive():
    section('E. 去重与软删除复活（v1.12.7 修复）')
    import tempfile, shutil
    from models.database import PromptStorage
    tmp = tempfile.mkdtemp()
    dbp = os.path.join(tmp, 't.db')
    st = PromptStorage(dbp)
    try:
        pid = st.save_prompt('同一段内容\n带换行', 'WorkBuddy')
        ok('首次保存成功', pid > 0)
        st.delete_prompts([pid])
        alive = st.get_all_prompts(limit=100)
        ok('删除后列表为空', len(alive) == 0, str(len(alive)))
        # 关键：删除后再捕获同样内容，不能撞 UNIQUE 报错
        try:
            pid2 = st.save_prompt('同一段内容\n带换行', 'WorkBuddy')
            ok('删除后重新保存不报错', pid2 > 0)
            got = st.get_all_prompts(limit=100)
            ok('重新保存后可见', len(got) == 1, str(len(got)))
        except Exception as e:
            ok('删除后重新保存不报错', False, f'{type(e).__name__}: {e}')
    finally:
        st.close()
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    print('词盾 v1.12.7 专项自测')
    test_wrap()
    test_license()
    test_builtin()
    test_ui()
    test_dedup_revive()
    print()
    print('=' * 60)
    print(f'  通过 {PASS} 项，失败 {FAIL} 项')
    print('=' * 60)
    return 0 if FAIL == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
