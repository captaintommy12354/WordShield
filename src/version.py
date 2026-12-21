"""版本号单一来源

版本号规则（用户明确要求）：
    PATCH 位递增，满 10 进位到 MINOR。
    1.12.0 → 1.12.1 → 1.12.2 … 严禁跨 MINOR 位跳跃。

改版本号只改这里一处，界面标题、exe 文件名、托盘提示全部自动同步。
"""
import os
import sys

VERSION = '1.14.0'

APP_NAME_ZH = '词盾'
APP_NAME_EN = 'WordShield'


def _base_dir() -> str:
    """资源基准目录（兼容 PyInstaller 打包后的 _internal）"""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = _base_dir()


def resource_path(rel: str) -> str:
    """打包后 exe 在根目录、数据在 _internal，这里统一处理"""
    if getattr(sys, 'frozen', False):
        # PyInstaller onedir: exe 在根， bundled data 在 _internal
        cand = os.path.join(BASE_DIR, '_internal', rel)
        if os.path.exists(cand):
            return cand
        return os.path.join(BASE_DIR, rel)
    return os.path.join(BASE_DIR, rel)
