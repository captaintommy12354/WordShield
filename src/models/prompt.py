"""
Prompt模型定义
"""
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional
import json


@dataclass
class Prompt:
    """提示词数据模型"""
    id: Optional[int] = None
    content: str = ""
    source_app: str = ""
    window_title: Optional[str] = None
    process_name: str = ""
    char_count: int = 0
    content_hash: str = ""
    created_at: Optional[str] = None
    tags: List[str] = None
    starred: bool = False
    is_deleted: bool = False

    def __post_init__(self):
        if self.tags is None:
            self.tags = []
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if self.content and not self.char_count:
            self.char_count = len(self.content)
        if self.content and not self.content_hash:
            self.content_hash = self._compute_hash()

    def _compute_hash(self) -> str:
        """计算内容哈希（用于去重）"""
        import hashlib
        text = f"{self.content}|{self.source_app}"
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'id': self.id,
            'content': self.content,
            'source_app': self.source_app,
            'window_title': self.window_title,
            'process_name': self.process_name,
            'char_count': self.char_count,
            'content_hash': self.content_hash,
            'created_at': self.created_at,
            'tags': self.tags,
            'starred': self.starred,
            'is_deleted': self.is_deleted
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Prompt':
        """从字典创建实例"""
        return cls(
            id=data.get('id'),
            content=data.get('content', ''),
            source_app=data.get('source_app', ''),
            window_title=data.get('window_title'),
            process_name=data.get('process_name', ''),
            char_count=data.get('char_count', 0),
            content_hash=data.get('content_hash', ''),
            created_at=data.get('created_at'),
            tags=data.get('tags', []),
            starred=data.get('starred', False),
            is_deleted=data.get('is_deleted', False)
        )

    @classmethod
    def from_db_row(cls, row: dict) -> 'Prompt':
        """从数据库行创建实例"""
        tags_str = row.get('tags') or row.get('tag_list')
        tags = json.loads(tags_str) if tags_str else []

        return cls(
            id=row.get('id'),
            content=row.get('content', ''),
            source_app=row.get('source_app', ''),
            window_title=row.get('window_title'),
            process_name=row.get('process_name', ''),
            char_count=row.get('char_count', 0),
            content_hash=row.get('content_hash', ''),
            created_at=row.get('created_at'),
            tags=tags,
            starred=bool(row.get('starred', 0)),
            is_deleted=bool(row.get('is_deleted', 0))
        )
