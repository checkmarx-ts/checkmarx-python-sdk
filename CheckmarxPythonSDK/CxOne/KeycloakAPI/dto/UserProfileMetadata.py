from dataclasses import dataclass, fields
from typing import Dict, List, Any, Optional
from inflection import camelize, underscore
from .UserProfileAttributeGroupMetadata import UserProfileAttributeGroupMetadata
from .UserProfileAttributeMetadata import UserProfileAttributeMetadata


@dataclass
class UserProfileMetadata:
    attributes: Optional[List[UserProfileAttributeMetadata]] = None
    groups: Optional[List[UserProfileAttributeGroupMetadata]] = None

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        if self.attributes is not None:
            value = [item.to_dict() for item in self.attributes]
            result["attributes"] = value
        if self.groups is not None:
            value = [item.to_dict() for item in self.groups]
            result["groups"] = value
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UserProfileMetadata":
        snake_data: Dict[str, Any] = {underscore(k): v for k, v in data.items()}

        if "attributes" in snake_data and snake_data["attributes"] is not None:
            snake_data["attributes"] = [
                UserProfileAttributeMetadata.from_dict(item)
                for item in snake_data["attributes"]
            ]
        if "groups" in snake_data and snake_data["groups"] is not None:
            snake_data["groups"] = [
                UserProfileAttributeGroupMetadata.from_dict(item)
                for item in snake_data["groups"]
            ]
        required_fields = []
        missing = [f for f in required_fields if f not in snake_data]
        if missing:
            raise ValueError(f"missing required field: {missing}")
        # ignore keys newer Keycloak versions add that this DTO does not model yet
        return cls(**{k: v for k, v in snake_data.items() if k in {f.name for f in fields(cls)}})
