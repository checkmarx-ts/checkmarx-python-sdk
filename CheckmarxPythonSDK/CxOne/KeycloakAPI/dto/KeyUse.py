from dataclasses import dataclass, fields
from typing import Dict, List, Any, Optional, Union
from inflection import camelize, underscore


@dataclass
class KeyUse:
    value: str

    def to_dict(self) -> str:
        return self.value

    @classmethod
    def from_dict(cls, data: Union[str, Dict[str, Any]]) -> "KeyUse":
        if isinstance(data, str):
            return cls(value=data)
        elif isinstance(data, dict):
            snake_data: Dict[str, Any] = {underscore(k): v for k, v in data.items()}
            # ignore keys newer Keycloak versions add that this DTO does not model yet
            return cls(**{k: v for k, v in snake_data.items() if k in {f.name for f in fields(cls)}})
        else:
            raise ValueError(f"Invalid data type for KeyUse: {type(data)}")
