from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class QueriesTree:
    """Node of the queries tree (and of the session sources tree).

    For a query leaf, ``data`` holds ``{"isOverride": "false", "level": "Cx", "severity": "info"}``.
    """

    is_leaf: bool = None
    title: str = None
    key: str = None
    children: List[QueriesTree] = None
    language: str = None
    data: Dict[str, Any] = None

    @classmethod
    def from_dict(cls, item: dict) -> "QueriesTree":
        return cls(
            is_leaf=item.get("isLeaf"),
            title=item.get("title"),
            key=item.get("key"),
            children=[cls.from_dict(child) for child in (item.get("children") or [])],
            language=item.get("language"),
            data=item.get("data"),
        )
