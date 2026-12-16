from dataclasses import dataclass, fields
from typing import Dict, List, Any, Optional
from inflection import camelize, underscore


@dataclass
class ScopeMappingRepresentation:
    self: Optional[str] = None
    client: Optional[str] = None
    client_template: Optional[str] = None
    client_scope: Optional[str] = None
    roles: Optional[List[str]] = None

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        if self.self is not None:
            value = self.self
            result["self"] = value
        if self.client is not None:
            value = self.client
            result["client"] = value
        if self.client_template is not None:
            value = self.client_template
            result["clientTemplate"] = value
        if self.client_scope is not None:
            value = self.client_scope
            result["clientScope"] = value
        if self.roles is not None:
            value = self.roles
            result["roles"] = value
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScopeMappingRepresentation":
        snake_data: Dict[str, Any] = {underscore(k): v for k, v in data.items()}

        required_fields = []
        missing = [f for f in required_fields if f not in snake_data]
        if missing:
            raise ValueError(f"missing required field: {missing}")
        # ignore keys newer Keycloak versions add that this DTO does not model yet
        return cls(**{k: v for k, v in snake_data.items() if k in {f.name for f in fields(cls)}})
