from dataclasses import dataclass, fields
from typing import Dict, List, Any, Optional
from inflection import camelize, underscore


@dataclass
class ClientInitialAccessPresentation:
    id: Optional[str] = None
    token: Optional[str] = None
    timestamp: Optional[int] = None
    expiration: Optional[int] = None
    count: Optional[int] = None
    remaining_count: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        if self.id is not None:
            value = self.id
            result["id"] = value
        if self.token is not None:
            value = self.token
            result["token"] = value
        if self.timestamp is not None:
            value = self.timestamp
            result["timestamp"] = value
        if self.expiration is not None:
            value = self.expiration
            result["expiration"] = value
        if self.count is not None:
            value = self.count
            result["count"] = value
        if self.remaining_count is not None:
            value = self.remaining_count
            result["remainingCount"] = value
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ClientInitialAccessPresentation":
        snake_data: Dict[str, Any] = {underscore(k): v for k, v in data.items()}

        required_fields = []
        missing = [f for f in required_fields if f not in snake_data]
        if missing:
            raise ValueError(f"missing required field: {missing}")
        # ignore keys newer Keycloak versions add that this DTO does not model yet
        return cls(**{k: v for k, v in snake_data.items() if k in {f.name for f in fields(cls)}})
