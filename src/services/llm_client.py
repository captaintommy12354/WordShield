"""
大模型接口客户端 — v1.12.6 新增

设计原则：
1. 【零第三方依赖】只用标准库 urllib / json，PyInstaller 打包零风险，
   不会因为 requests / openai 包的隐藏依赖导致 exe 跑不起来。
2. 【OpenAI 兼容协议】市面上绝大多数服务都兼容 /chat/completions，
   一份代码通吃 OpenAI、DeepSeek、通义、智谱、SiliconFlow、本地 Ollama 等。
3. 【隐私】配置与 Key 只存本地 llm_config.json，不向除用户指定接口外的任何地方发送。
"""
import json
import os
import ssl
import urllib.request
import urllib.error
from typing import Dict, List, Optional, Tuple

try:
    import version as _vmod
    _BASE = _vmod.BASE_DIR
except Exception:
    _BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CONFIG_PATH = os.path.join(_BASE, 'llm_config.json')

# 预设服务商（全部走 OpenAI 兼容协议）
PRESETS: Dict[str, Dict] = {
    'custom': {'label': '自定义（OpenAI兼容）', 'base_url': '', 'model': ''},
    'deepseek': {
        'label': 'DeepSeek 深度求索',
        'base_url': 'https://api.deepseek.com/v1',
        'model': 'deepseek-chat'
    },
    'openai': {
        'label': 'OpenAI',
        'base_url': 'https://api.openai.com/v1',
        'model': 'gpt-4o-mini'
    },
    'qwen': {
        'label': '通义千问（阿里云）',
        'base_url': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        'model': 'qwen-plus'
    },
    'zhipu': {
        'label': '智谱 GLM',
        'base_url': 'https://open.bigmodel.cn/api/paas/v4',
        'model': 'glm-4-flash'
    },
    'siliconflow': {
        'label': 'SiliconFlow 硅基流动',
        'base_url': 'https://api.siliconflow.cn/v1',
        'model': 'Qwen/Qwen2.5-7B-Instruct'
    },
    'moonshot': {
        'label': 'Moonshot Kimi',
        'base_url': 'https://api.moonshot.cn/v1',
        'model': 'moonshot-v1-8k'
    },
    'ollama': {
        'label': '本地 Ollama',
        'base_url': 'http://localhost:11434/v1',
        'model': 'qwen2.5'
    },
}

DEFAULT_SYSTEM = (
    '你是一位专业的提示词工程专家，擅长分析 AI 提示词的结构、意图与可优化点。'
    '回答请条理清晰，用中文。'
)
DEFAULT_PROMPT = (
    '请对下面这段 AI 提示词做深度解读分析，包含：\n'
    '1. 核心意图（一句话概括用户想干什么）\n'
    '2. 结构拆解（角色设定 / 任务描述 / 约束条件 / 输出格式，缺失哪些）\n'
    '3. 质量评分（0-100 分，并说明扣分点）\n'
    '4. 具体优化建议（给出改写后的更优版本）\n\n'
    '---\n提示词原文：\n'
)


class LLMConfig:
    """大模型连接配置"""

    def __init__(
        self,
        base_url: str = '',
        api_key: str = '',
        model: str = '',
        temperature: float = 0.7,
        max_tokens: int = 2048,
        timeout: int = 120,
        system_prompt: str = None,
        prompt_template: str = None,
        preset: str = 'custom',
    ):
        self.base_url = (base_url or '').rstrip('/')
        self.api_key = api_key or ''
        self.model = model or ''
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.system_prompt = system_prompt or DEFAULT_SYSTEM
        self.prompt_template = prompt_template or DEFAULT_PROMPT
        self.preset = preset

    def is_ready(self) -> bool:
        return bool(self.base_url and self.model)

    def to_dict(self) -> Dict:
        return {
            'base_url': self.base_url,
            'api_key': self.api_key,
            'model': self.model,
            'temperature': self.temperature,
            'max_tokens': self.max_tokens,
            'timeout': self.timeout,
            'system_prompt': self.system_prompt,
            'prompt_template': self.prompt_template,
            'preset': self.preset,
        }

    @staticmethod
    def load() -> 'LLMConfig':
        try:
            if os.path.exists(CONFIG_PATH):
                with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                    d = json.load(f)
                return LLMConfig(**{
                    k: v for k, v in d.items()
                    if k in (
                        'base_url', 'api_key', 'model', 'temperature',
                        'max_tokens', 'timeout', 'system_prompt',
                        'prompt_template', 'preset'
                    )
                })
        except Exception:
            pass
        return LLMConfig()

    def save(self):
        try:
            with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
                json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False


class LLMError(Exception):
    pass


class LLMClient:
    """OpenAI 兼容协议客户端（标准库实现）"""

    def __init__(self, cfg: LLMConfig):
        self.cfg = cfg
        self.chat_url = f"{cfg.base_url}/chat/completions"
        self.models_url = f"{cfg.base_url}/models"

    def _headers(self) -> Dict[str, str]:
        h = {'Content-Type': 'application/json'}
        if self.cfg.api_key:
            h['Authorization'] = f'Bearer {self.cfg.api_key}'
        return h

    def _post(self, url: str, payload: Dict, timeout: int = None) -> Dict:
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        req = urllib.request.Request(
            url, data=data, headers=self._headers(), method='POST'
        )
        ctx = ssl.create_default_context()
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.cfg.timeout,
                                        context=ctx) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            body = ''
            try:
                body = e.read().decode('utf-8', errors='replace')
            except Exception:
                pass
            raise LLMError(f'HTTP {e.code}: {body[:300] or e.reason}')
        except urllib.error.URLError as e:
            raise LLMError(f'网络错误: {e.reason}')
        except Exception as e:
            raise LLMError(f'{type(e).__name__}: {e}')

    def _get(self, url: str, timeout: int = 15) -> Dict:
        req = urllib.request.Request(url, headers=self._headers(), method='GET')
        ctx = ssl.create_default_context()
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            body = ''
            try:
                body = e.read().decode('utf-8', errors='replace')
            except Exception:
                pass
            raise LLMError(f'HTTP {e.code}: {body[:300] or e.reason}')
        except urllib.error.URLError as e:
            raise LLMError(f'网络错误: {e.reason}')
        except Exception as e:
            raise LLMError(f'{type(e).__name__}: {e}')

    def chat(self, messages: List[Dict], temperature: float = None,
             max_tokens: int = None) -> str:
        """发送对话请求，返回助手回复文本"""
        payload = {
            'model': self.cfg.model,
            'messages': messages,
            'temperature': self.cfg.temperature if temperature is None else temperature,
            'max_tokens': self.cfg.max_tokens if max_tokens is None else max_tokens,
            'stream': False,
        }
        res = self._post(self.chat_url, payload)
        try:
            choices = res.get('choices') or []
            if not choices:
                raise LLMError('接口未返回 choices，请检查模型名称是否正确')
            msg = choices[0].get('message', {})
            text = msg.get('content') or ''
            # DeepSeek-R1 等推理模型把正文放在 reasoning_content
            if not text and msg.get('reasoning_content'):
                text = msg['reasoning_content']
            return text or ''
        except LLMError:
            raise
        except Exception as e:
            raise LLMError(f'解析响应失败: {e} | 原始: {str(res)[:300]}')

    def analyze_text(self, target_text: str, instruction: str = None,
                     system_prompt: str = None) -> str:
        """对一段提示词原文做解读分析"""
        prompt = instruction if instruction is not None else self.cfg.prompt_template
        messages = [
            {'role': 'system', 'content': system_prompt or self.cfg.system_prompt},
            {'role': 'user', 'content': f"{prompt}{target_text}"},
        ]
        return self.chat(messages)

    def test_connection(self) -> Tuple[bool, str]:
        """测试连接

        先免费试 /models（不消耗 token）；
        若该端点不可用（部分网关屏蔽），退回到一次极短对话验证。
        """
        if not self.cfg.base_url:
            return False, 'Base URL 为空'
        # 1) /models
        try:
            res = self._get(self.models_url, timeout=15)
            data = res.get('data')
            if isinstance(data, list):
                names = [m.get('id') for m in data if isinstance(m, dict)]
                return True, str(len(names))
        except Exception:
            pass
        # 2) 极短对话
        try:
            text = self.chat(
                [{'role': 'user', 'content': 'hi'}],
                temperature=0, max_tokens=8
            )
            if text is not None:
                return True, 'chat_ok'
            return False, '返回为空'
        except Exception as e:
            return False, str(e)

    def list_models(self) -> List[str]:
        try:
            res = self._get(self.models_url, timeout=15)
            data = res.get('data')
            if isinstance(data, list):
                return [m.get('id', '') for m in data
                        if isinstance(m, dict) and m.get('id')]
        except Exception:
            pass
        return []
