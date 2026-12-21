# -*- coding: utf-8 -*-
"""v1.13.2 翻译补丁：新增键 + 英文支付相关文案对齐 PayPal"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

zh_new = {
    # 危险操作确认词：语言相关（英文输入 CLEAR）
    'clear_word': '清空',
    'clear_need_word': '请在输入框里输入「{word}」',
    'clear_type_hint': '请输入「清空」两个字：',
    # 授权申请文件
    'lic_req_note': '把这个文件发给作者，即可换回授权码',
    # AI 配置保存失败
    'ai_save_failed': 'llm_config.json 写入失败，请检查目录权限',
    # 购买（中文 = 微信/支付宝）
    'upgrade_btn_buy': '去付款',
    'upgrade_pay_channel': '付款方式：微信 / 支付宝',
}

en_new = {
    'clear_word': 'CLEAR',
    'clear_need_word': 'Please type "{word}" in the box',
    'clear_type_hint': 'Type CLEAR to confirm:',
    'lic_req_note': 'Send this file to the author to receive your license key',
    'ai_save_failed': 'Failed to write llm_config.json - check folder permissions',
    'upgrade_btn_buy': 'Buy via PayPal',
    'upgrade_pay_channel': 'Payment: PayPal',
}

for fn, new in (('zh', zh_new), ('en', en_new)):
    p = os.path.join(ROOT, 'src', 'translations', f'{fn}.json')
    with open(p, 'r', encoding='utf-8') as f:
        d = json.load(f)
    before = len(d)
    d.update(new)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    print(fn, before, '->', len(d))
