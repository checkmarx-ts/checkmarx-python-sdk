from dataclasses import dataclass, fields
from typing import Dict, List, Any, Optional
from inflection import camelize, underscore


@dataclass
class GlobalRequestResult:
    success_requests: Optional[List[str]] = None
    failed_requests: Optional[List[str]] = None

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        if self.success_requests is not None:
            value = self.success_requests
            result["successRequests"] = value
        if self.failed_requests is not None:
            value = self.failed_requests
            result["failedRequests"] = value
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GlobalRequestResult":
        snake_data: Dict[str, Any] = {underscore(k): v for k, v in data.items()}

        required_fields = []
        missing = [f for f in required_fields if f not in snake_data]
        if missing:
            raise ValueError(f"missing required field: {missing}")
        # ignore keys newer Keycloak versions add that this DTO does not model yet
        return cls(**{k: v for k, v in snake_data.items() if k in {f.name for f in fields(cls)}})
