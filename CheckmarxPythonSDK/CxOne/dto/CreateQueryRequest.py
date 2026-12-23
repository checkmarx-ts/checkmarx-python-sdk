from dataclasses import dataclass
from typing import Any, List


@dataclass
class CreateQueryRequest:
    """Body of ``POST /api/query-editor/sessions/{id}/queries`` (as sent by the CxOne UI).

    Two uses:

    * **Create** a new custom query: give ``name``, ``language``, ``group`` and
      optionally ``severity``, ``executable`` and ``cwe``.
    * **Override** an existing query at tenant/project level: also give the
      existing query's ``id`` (its base32 key from the queries tree), ``level``
      and ``path``, and its ``description``, ``sast_id`` and ``presets``. Use
      :meth:`override_of` to build this from a ``QueryResponse``.

    The query *source code* is not part of this request; set it afterwards with
    ``update_multiple_query_sources``.

    Args:
        name (str): letters, digits and underscores, starting with a letter (max 100).
        language (str): e.g. "Python".
        group (str): query group, e.g. "Python_Low_Visibility".
        severity (str): e.g. "Info", "Low", "Medium", "High".
        executable (bool):
        cwe (int): CWE id of the query, optional.
        id (str): override only: key of the query being overridden.
        level (str): override only: target level, e.g. "tenant".
        path (str): override only: ``queries/<language>/<group>/<name>/<name>.cs``.
        description (int): override only.
        sast_id (int): override only.
        presets (list): override only.
    """

    name: str
    language: str
    group: str
    severity: str = "Low"
    executable: bool = True
    cwe: int = None
    id: str = None
    level: str = None
    path: str = None
    description: int = None
    sast_id: int = None
    presets: List[Any] = None

    @classmethod
    def override_of(cls, query, level: str = "tenant") -> "CreateQueryRequest":
        """Build the body that overrides ``query`` (a ``QueryResponse`` read with
        ``include_metadata=True``) at ``level`` ("tenant", ...).
        """
        m = query.metadata
        return cls(
            name=query.name,
            language=m.language,
            group=m.group,
            severity=m.severity,
            executable=m.executable,
            cwe=m.cwe,
            id=query.id,
            level=level,
            path=query.path,
            description=m.description,
            sast_id=m.sast_id,
            presets=m.presets if m.presets is not None else [],
        )

    def to_dict(self) -> dict:
        body = {
            "name": self.name,
            "language": self.language,
            "group": self.group,
            "severity": self.severity,
            "executable": self.executable,
        }
        optional = {
            "cwe": self.cwe,
            "id": self.id,
            "level": self.level,
            "path": self.path,
            "description": self.description,
            "sastId": self.sast_id,
            "presets": self.presets,
        }
        body.update({k: v for k, v in optional.items() if v is not None})
        return body
