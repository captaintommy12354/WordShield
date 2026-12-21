"""
LLM 客户端自测 — 用本地假服务器验证 OpenAI 兼容协议实现

为什么不用真实 API 测：
1. 不消耗用户额度
2. 不依赖外网可达性
3. 可以精确验证请求体格式、鉴权头、响应解析是否正确

本地起一个 http.server 模拟 /v1/chat/completions 与 /v1/models，
然后用 LLMClient 打过去，检查请求与解析两端都对。
"""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')
sys.path.insert(0, BASE)

PASS, FAIL = [], []
received = {'auth': None, 'body': None, 'path': None}


def check(name, cond, detail=''):
    if cond:
        PASS.append(name)
        print(f'  [PASS] {name}')
    else:
        FAIL.append(f'{name} {detail}')
        print(f'  [FAIL] {name} {detail}')


class FakeOpenAI(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200):
        body = json.dumps(obj).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        received['path'] = self.path
        received['auth'] = self.headers.get('Authorization')
        if self.path.endswith('/models'):
            self._send({
                'object': 'list',
                'data': [
                    {'id': 'fake-model-a', 'object': 'model'},
                    {'id': 'fake-model-b', 'object': 'model'},
                ]
            })
        else:
            self._send({'error': 'not found'}, 404)

    def do_POST(self):
        received['path'] = self.path
        received['auth'] = self.headers.get('Authorization')
        length = int(self.headers.get('Content-Length') or 0)
        raw = self.rfile.read(length).decode('utf-8') if length else '{}'
        received['body'] = json.loads(raw)

        if self.path.endswith('/chat/completions'):
            # 回显收到的 user 消息长度，用于验证原文是否被完整送达（含换行）
            user_msg = ''
            for m in received['body'].get('messages', []):
                if m.get('role') == 'user':
                    user_msg = m.get('content', '')
            has_newline = '\n' in user_msg
            self._send({
                'id': 'chatcmpl-test',
                'object': 'chat.completion',
                'choices': [{
                    'index': 0,
                    'message': {
                        'role': 'assistant',
                        'content': f'收到 {len(user_msg)} 字，含换行: {has_newline}'
                    },
                    'finish_reason': 'stop'
                }],
                'usage': {'total_tokens': 42}
            })
        else:
            self._send({'error': 'not found'}, 404)


def main():
    from services.llm_client import LLMConfig, LLMClient, PRESETS

    srv = HTTPServer(('127.0.0.1', 0), FakeOpenAI)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{port}/v1'
    print(f'本地假 OpenAI 服务已启动: {base}\n')

    print('=== 1. 预设服务商配置 ===')
    check('预设数量 >= 7', len(PRESETS) >= 7, str(len(PRESETS)))
    for k, v in PRESETS.items():
        if k != 'custom':
            check(f'{v["label"]} 有 base_url/model',
                  bool(v.get('base_url') and v.get('model')), k)

    cfg = LLMConfig(base_url=base, api_key='sk-test-123', model='fake-model-a',
                    timeout=20)
    client = LLMClient(cfg)

    print('\n=== 2. 测试连接（/models 路径） ===')
    ok, msg = client.test_connection()
    check('连接成功', ok, msg)
    check('返回模型数量 2', msg == '2', msg)
    check('请求路径正确 (/v1/models)', received['path'] == '/v1/models',
          str(received['path']))
    check('Bearer 鉴权头正确', received['auth'] == 'Bearer sk-test-123',
          str(received['auth']))

    print('\n=== 3. 列出模型 ===')
    models = client.list_models()
    check('返回 2 个模型名', len(models) == 2, str(models))
    check('模型名正确', 'fake-model-a' in models, str(models))

    print('\n=== 4. 普通对话 ===')
    out = client.chat([{'role': 'user', 'content': '你好'}])
    check('收到回复', bool(out), repr(out))
    check('请求体含 model', received['body'].get('model') == 'fake-model-a')
    check('请求体含 messages', len(received['body'].get('messages', [])) == 1)
    check('temperature 随配置', received['body'].get('temperature') == 0.7,
          str(received['body'].get('temperature')))

    print('\n=== 5. 提示词解读（多行原文是否完整送达） ===')
    target = '请写一份周报。\n\n第一部分：进展\n1. AAA\n\n第二部分：计划\n2. BBB'
    res = client.analyze_text(target)
    check('解读返回非空', bool(res), repr(res))
    check('原文含换行被识别', '含换行: True' in res, res)
    check('system 角色已送达',
          any(m.get('role') == 'system'
              for m in received['body'].get('messages', [])),
          str(received['body'].get('messages')))
    sent_user = ''
    for m in received['body'].get('messages', []):
        if m.get('role') == 'user':
            sent_user = m.get('content', '')
    check('system+指令+原文拼装正确', '请在' not in sent_user[:4] and target in sent_user,
          sent_user[:60])

    print('\n=== 6. 配置持久化 ===')
    cfg2 = LLMConfig(base_url=base, api_key='sk-save-test', model='m1',
                     temperature=0.3, max_tokens=512, timeout=33)
    from services.llm_client import CONFIG_PATH
    existed = os.path.exists(CONFIG_PATH)
    saved = cfg2.save()
    check('配置写入成功', saved)
    if saved:
        loaded = LLMConfig.load()
        check('读回 api_key 一致', loaded.api_key == 'sk-save-test', loaded.api_key)
        check('读回 temperature 一致', loaded.temperature == 0.3, str(loaded.temperature))
        check('读回 timeout 一致', loaded.timeout == 33, str(loaded.timeout))
        # 清理测试产物，避免影响用户真实配置
        try:
            if not existed:
                os.remove(CONFIG_PATH)
        except Exception:
            pass

    print('\n=== 7. 错误处理 ===')
    bad = LLMConfig(base_url='http://127.0.0.1:1/v1', api_key='k', model='m',
                    timeout=5)
    ok2, msg2 = LLMClient(bad).test_connection()
    check('不可达地址优雅失败（不抛异常）', not ok2 and bool(msg2), str(msg2))

    empty_cfg = LLMConfig()
    check('空配置 is_ready=False', not empty_cfg.is_ready())

    srv.shutdown()

    print('\n' + '=' * 60)
    print(f'结果：通过 {len(PASS)} 项，失败 {len(FAIL)} 项')
    for f in FAIL:
        print('  ✗', f)
    print('=' * 60)
    sys.exit(1 if FAIL else 0)


if __name__ == '__main__':
    main()
