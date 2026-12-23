from dataclasses import dataclass
from typing import Any, List


def _pick(item: dict, *keys):
    for key in keys:
        if key in item:
            return item[key]
    return None


@dataclass
class QueryMetadata:
    """Metadata of a query as returned by the Query Editor API (lowercase keys)."""

    cwe: int = None
    executable: bool = None
    description: int = None
    language: str = None
    group: str = None
    severity: str = None
    sast_id: int = None
    presets: List[Any] = None

    @classmethod
    def from_dict(cls, item: dict) -> "QueryMetadata":
        # also accept the legacy PascalCase keys of the older Metadata DTO
        return cls(
            cwe=_pick(item, "cwe", "Cwe"),
            executable=_pick(item, "executable", "IsExecutable"),
            description=_pick(item, "description", "CxDescriptionID"),
            language=item.get("language"),
            group=item.get("group"),
            severity=_pick(item, "severity", "Severity"),
            sast_id=item.get("sastId"),
            presets=item.get("presets"),
        )
