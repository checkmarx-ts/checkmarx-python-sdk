from dataclasses import dataclass, fields
from typing import Dict, List, Any, Optional
from inflection import camelize, underscore


@dataclass
class FederatedIdentityRepresentation:
    identity_provider: Optional[str] = None
    user_id: Optional[str] = None
    user_name: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        if self.identity_provider is not None:
            value = self.identity_provider
            result["identityProvider"] = value
        if self.user_id is not None:
            value = self.user_id
            result["userId"] = value
        if self.user_name is not None:
            value = self.user_name
            result["userName"] = value
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FederatedIdentityRepresentation":
        snake_data: Dict[str, Any] = {underscore(k): v for k, v in data.items()}

        required_fields = []
        missing = [f for f in required_fields if f not in snake_data]
        if missing:
            raise ValueError(f"missing required field: {missing}")
        # ignore keys newer Keycloak versions add that this DTO does not model yet
        return cls(**{k: v for k, v in snake_data.items() if k in {f.name for f in fields(cls)}})
