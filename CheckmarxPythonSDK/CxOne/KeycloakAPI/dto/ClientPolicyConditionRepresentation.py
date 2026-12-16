from dataclasses import dataclass, fields
from typing import Dict, List, Any, Optional
from inflection import camelize, underscore


@dataclass
class ClientPolicyConditionRepresentation:
    condition: Optional[str] = None
    configuration: Optional[List[Dict[str, Any]]] = None

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        if self.condition is not None:
            value = self.condition
            result["condition"] = value
        if self.configuration is not None:
            value = self.configuration
            result["configuration"] = value
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ClientPolicyConditionRepresentation":
        snake_data: Dict[str, Any] = {underscore(k): v for k, v in data.items()}

        required_fields = []
        missing = [f for f in required_fields if f not in snake_data]
        if missing:
            raise ValueError(f"missing required field: {missing}")
        # ignore keys newer Keycloak versions add that this DTO does not model yet
        return cls(**{k: v for k, v in snake_data.items() if k in {f.name for f in fields(cls)}})
