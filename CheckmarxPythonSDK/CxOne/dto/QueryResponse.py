from dataclasses import dataclass
from .QueryMetadata import QueryMetadata


@dataclass
class QueryResponse:
    id: str = None
    name: str = None
    level: str = None
    path: str = None
    source: str = None
    metadata: QueryMetadata = None

    @classmethod
    def from_dict(cls, item: dict) -> "QueryResponse":
        return cls(
            id=item.get("id"),
            name=item.get("name"),
            level=item.get("level"),
            path=item.get("path"),
            source=item.get("source"),
            metadata=QueryMetadata.from_dict(item["metadata"]) if item.get("metadata") else None,
        )
