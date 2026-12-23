from dataclasses import dataclass


@dataclass
class ResultNode:
    """One node of a result's path (attack vector) in the Query Editor."""

    name: str = None
    language: str = None
    full_name: str = None
    type_name: str = None
    line: int = None
    start_column: int = None
    end_column: int = None
    dom_type: str = None
    node_id: int = None
    file_id: str = None

    @classmethod
    def from_dict(cls, item: dict) -> "ResultNode":
        return cls(
            name=item.get("name"),
            language=item.get("language"),
            full_name=item.get("fullName"),
            type_name=item.get("typeName"),
            line=item.get("line"),
            start_column=item.get("startColumn"),
            end_column=item.get("endColumn"),
            dom_type=item.get("domType"),
            node_id=item.get("nodeId"),
            file_id=item.get("fileId"),
        )
