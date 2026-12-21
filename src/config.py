"""
配置文件
"""
import os
import json
from pathlib import Path
from typing import Optional


class Config:
    """应用配置"""

    # 默认配置
    DEFAULT_CONFIG = {
        'min_char_count': 30,
        'max_char_count': 2000,
        'auto_start': True,
        'excluded_apps': [
            'winword.exe', 'excel.exe', 'powerpnt.exe',
            'notepad.exe', 'notepad3.exe'
        ],
        'ai_apps': {
            'cursor.exe': 'Cursor',
            'claw.exe': 'Claude Desktop',
            'trae.exe': 'Trae',
        },
        'browser_ai_patterns': [
            'chat.openai.com',
            'claude.ai',
            'chatgpt.com',
            'gemini.google.com',
            'perplexity.ai',
            'deepseek.com',
        ]
    }

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or self._get_default_config_path()
        self.config = self.DEFAULT_CONFIG.copy()
        self._load()

    def _get_default_config_path(self) -> str:
        """获取默认配置路径"""
        app_data = os.environ.get('APPDATA', '.')
        return os.path.join(app_data, 'WordShield', 'config.json')

    def _load(self):
        """加载配置"""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    saved_config = json.load(f)
                    self.config.update(saved_config)
            except Exception as e:
                print(f"[Config] 加载配置失败: {e}")

    def save(self):
        """保存配置"""
        # 确保目录存在
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)

        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[Config] 保存配置失败: {e}")

    def get(self, key: str, default=None):
        """获取配置项"""
        return self.config.get(key, default)

    def set(self, key: str, value):
        """设置配置项"""
        self.config[key] = value
        self.save()

    @property
    def min_char_count(self) -> int:
        return self.config.get('min_char_count', 30)

    @property
    def max_char_count(self) -> int:
        return self.config.get('max_char_count', 2000)

    @property
    def auto_start(self) -> bool:
        return self.config.get('auto_start', True)


# 全局配置实例
config = Config()
