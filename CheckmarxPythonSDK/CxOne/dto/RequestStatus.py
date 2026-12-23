from dataclasses import dataclass
from typing import Any


@dataclass
class RequestStatus:
    completed: bool = None
    status: str = None
    value: Any = None  # dict ({"message": ...}) while running, e.g. a list when finished

    @classmethod
    def from_dict(cls, item: dict) -> "RequestStatus":
        return cls(
            completed=item.get("completed"),
            status=item.get("status"),
            value=item.get("value"),
        )
