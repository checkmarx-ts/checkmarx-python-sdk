from dataclasses import dataclass, fields
from typing import Dict, List, Any, Optional
from inflection import camelize, underscore


@dataclass
class AuthenticationExecutionRepresentation:
    authenticator_config: Optional[str] = None
    authenticator: Optional[str] = None
    authenticator_flow: Optional[bool] = None
    requirement: Optional[str] = None
    priority: Optional[int] = None
    autheticator_flow: Optional[bool] = None
    id: Optional[str] = None
    flow_id: Optional[str] = None
    parent_flow: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        if self.authenticator_config is not None:
            value = self.authenticator_config
            result["authenticatorConfig"] = value
        if self.authenticator is not None:
            value = self.authenticator
            result["authenticator"] = value
        if self.authenticator_flow is not None:
            value = self.authenticator_flow
            result["authenticatorFlow"] = value
        if self.requirement is not None:
            value = self.requirement
            result["requirement"] = value
        if self.priority is not None:
            value = self.priority
            result["priority"] = value
        if self.autheticator_flow is not None:
            value = self.autheticator_flow
            result["autheticatorFlow"] = value
        if self.id is not None:
            value = self.id
            result["id"] = value
        if self.flow_id is not None:
            value = self.flow_id
            result["flowId"] = value
        if self.parent_flow is not None:
            value = self.parent_flow
            result["parentFlow"] = value
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AuthenticationExecutionRepresentation":
        snake_data: Dict[str, Any] = {underscore(k): v for k, v in data.items()}

        required_fields = []
        missing = [f for f in required_fields if f not in snake_data]
        if missing:
            raise ValueError(f"missing required field: {missing}")
        # ignore keys newer Keycloak versions add that this DTO does not model yet
        return cls(**{k: v for k, v in snake_data.items() if k in {f.name for f in fields(cls)}})
