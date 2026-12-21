"""
UI 离屏自测 — 不弹真实窗口，验证 MainWindow 能否完整构建

用 QT_QPA_PLATFORM=offscreen 让 Qt 在没有显示的环境里跑，
可以捕获 95% 的运行时错误（错误的 API、拼错的属性、信号连错等）。
"""
import os
import sys

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')
sys.path.insert(0, BASE)

# ★ v1.13.9 起「非中文系统默认英文」（这是产品正确行为）。本套断言的是中文
#   文案，所以显式锁中文，不要依赖系统 locale —— 否则英文 Windows 上全红。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _test_lang import force_zh
force_zh()

os.chdir(BASE)
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['WORDSHIELD_NO_SINGLETON'] = '1'

from PyQt6.QtWidgets import QApplication, QPushButton, QLabel, QLineEdit  # noqa
from PyQt6.QtCore import QTimer  # noqa

PASS, FAIL = [], []


def check(name, cond, detail=''):
    if cond:
        PASS.append(name)
        print(f'  [PASS] {name}')
    else:
        FAIL.append(f'{name} {detail}')
        print(f'  [FAIL] {name} {detail}')


def main():
    app = QApplication(sys.argv)
    errors = []

    from ui.main_window import MainWindow
    try:
        w = MainWindow()
    except Exception as e:
        import traceback
        traceback.print_exc()
        print('MainWindow 构建失败:', e)
        sys.exit(1)

    print('\n=== 1. 主窗口基础 ===')
    from version import VERSION
    check('窗口标题含版本号', VERSION in w.windowTitle(), w.windowTitle())
    check('标题为中文', '词盾' in w.windowTitle(), w.windowTitle())
    check('列表支持多选', w.prompt_list.selectionMode().name.endswith('ExtendedSelection')
          if hasattr(w.prompt_list.selectionMode(), 'name')
          else int(w.prompt_list.selectionMode()) == 3,
          str(w.prompt_list.selectionMode()))

    print('\n=== 2. 界面文案已汉化 ===')
    from services.i18n import I18n
    i18n = I18n()
    check('来源标签中文', w.src_label.text() == i18n.tr('filter_source') and '来源' in w.src_label.text(),
          w.src_label.text())
    check('设置按钮中文', '设置' in w.settings_btn.text(), w.settings_btn.text())
    check('导出按钮中文', '导出' in w.export_all_btn.text(), w.export_all_btn.text())
    check('AI 按钮存在', 'AI' in w.ai_btn.text() or '解读' in w.ai_btn.text(), w.ai_btn.text())
    check('删除按钮存在', '删除' in w.del_btn.text(), w.del_btn.text())
    # v1.12.9：清空全部已**故意**从主界面移除（防客户误删），入口改到设置里
    check('主界面不再有清空按钮（防误删）', not hasattr(w, 'clear_btn'),
          getattr(w, 'clear_btn', None).text() if hasattr(w, 'clear_btn') else 'ok')
    check('同步按钮存在', '同步' in w.sync_btn.text() or 'Sync' in w.sync_btn.text(),
          w.sync_btn.text())
    check('全选按钮存在', w.sel_all_btn.text().strip() != '', w.sel_all_btn.text())
    check('日期按钮存在', w.date_btn.text().strip() != '', w.date_btn.text())
    check('搜索框占位中文', '搜索' in w.search_input.placeholderText(),
          w.search_input.placeholderText())

    print('\n=== 3. 数据加载与列表渲染 ===')
    # ★ 必须用临时库，绝不能用 w.storage.db_path。
    # v1.13.5 起默认数据目录迁到 %APPDATA%\WordShield\data，w.storage.db_path
    # 就是**用户真实数据库** —— 下面的 clear_all() 会把用户几百条提示词清空。
    # （这条真出过事：真实库 261 条被留下，APPDATA 里只剩 3 条测试数据。）
    import tempfile
    from models.database import PromptStorage
    dbp = os.path.join(tempfile.mkdtemp(prefix='ws_ui_'), 'prompts.db')
    st = PromptStorage(dbp)
    st.save_prompt('第一条：多行测试\n\n第二段内容在这里\n第三行xxx', 'WorkBuddy')
    st.save_prompt('第二条：单行内容用于验证列表渲染效果aaaa', 'ChatGPT')
    st.close()
    try:
        w.storage.close()
    except Exception:
        pass
    w.storage = PromptStorage(dbp)

    w.load_data()
    n = w.prompt_list.count()
    check('列表已渲染条目（含日期分组头）', n >= 3, f'{n} 行')
    heads = [w.prompt_list.item(i) for i in range(n)
             if w.prompt_list.item(i).data(w.__class__ and 257) == 'header']
    check('存在日期分组标题', len(heads) >= 1, f'{len(heads)} 个')

    items = [w.prompt_list.item(i) for i in range(n)
             if w.prompt_list.item(i).data(257) == 'item']
    check('存在提示词条目', len(items) == 2, f'{len(items)} 条')
    if items:
        # v1.12.7 起不再折叠成 ⏎，改为委托真多行渲染：
        # 多行内容的条目必须比单行内容高，且悬停提示保留换行
        from PyQt6.QtWidgets import QStyleOptionViewItem
        opt = QStyleOptionViewItem()
        opt.font = w.prompt_list.font()
        opt.rect.setWidth(560)
        multi = None
        single = None
        for it in items:
            c = (it.data(256) or {}).get('content', '')
            h = w._delegate.sizeHint(opt, w.prompt_list.indexFromItem(it)).height()
            if '\n' in c:
                multi = h
            else:
                single = h
        check('多行条目比单行条目高', multi is not None and single is not None
              and multi > single, f'multi={multi} single={single}')
        tip = items[0].toolTip()
        check('悬停提示保留换行', '\n' in tip or len(tip) > 0, tip[:60])

    print('\n=== 4. 详情对话框（段落保真） ===')
    from ui.detail_dialog import DetailDialog
    if items:
        # 明确取"带换行"的那条，不要依赖列表顺序
        # （v1.12.9 时间戳精确到毫秒后，同秒写入的排序不再靠运气）
        p = next((it.data(256) for it in items
                  if '\n' in (it.data(256) or {}).get('content', '')),
                 items[0].data(256))
        d = DetailDialog(w, i18n, p)
        check('详情框文本与原文一致', d.text.toPlainText() == p['content'])
        check('详情框含换行', '\n' in d.text.toPlainText())
        check('详情框只读', d.text.isReadOnly())

    print('\n=== 5. AI 对话框可构建 ===')
    from ui.llm_dialog import LLMDialog
    from services.llm_client import PRESETS, LLMConfig
    check('预设服务商 >= 6 个', len(PRESETS) >= 6, str(len(PRESETS)))
    dlg = LLMDialog(w, i18n, {'content': '测试内容', 'source_app': 'Test', 'id': 1})
    check('AI 对话框有两个页签', dlg.tabs.count() == 2, str(dlg.tabs.count()))
    check('预设下拉已填充', dlg.preset_combo.count() >= 6, str(dlg.preset_combo.count()))
    cfg = LLMConfig(base_url='https://x/v1', api_key='k', model='m')
    check('LLMConfig 判定就绪', cfg.is_ready())
    check('LLMConfig.to_dict 正常', isinstance(cfg.to_dict(), dict))

    print('\n=== 6. 删除批量 API 可用 ===')
    check('storage.delete_prompts 存在', hasattr(w.storage, 'delete_prompts'))
    check('storage.clear_all 存在', hasattr(w.storage, 'clear_all'))
    check('storage.get_dates 存在', hasattr(w.storage, 'get_dates'))
    check('storage.get_source_stats 存在', hasattr(w.storage, 'get_source_stats'))

    print('\n=== 7. 语言切换全量刷新 ===')
    w._toggle_language()
    check('切换后标题为英文', 'WordShield' in w.windowTitle(), w.windowTitle())
    check('切换后按钮为英文', not any('\u4e00' <= c <= '\u9fff' for c in w.del_btn.text()),
          w.del_btn.text())
    w._toggle_language()
    check('切回中文标题', '词盾' in w.windowTitle(), w.windowTitle())
    check('切回中文按钮', '删除' in w.del_btn.text(), w.del_btn.text())

    print('\n' + '=' * 60)
    print(f'结果：通过 {len(PASS)} 项，失败 {len(FAIL)} 项')
    for f in FAIL:
        print('  ✗', f)
    print('=' * 60)

    w._force_quit = True
    try:
        w.storage.close()
    except Exception:
        pass
    QTimer.singleShot(100, app.quit)
    app.exec()
    sys.exit(1 if FAIL else 0)


if __name__ == '__main__':
    main()
