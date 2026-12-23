from dataclasses import dataclass


@dataclass
class CreateQueryRequest:
    """Body of ``POST /api/query-editor/sessions/{id}/queries`` (as sent by the CxOne UI).

    The query *source code* is not part of this request; set it afterwards with
    ``update_multiple_query_sources``.

    Args:
        name (str): letters, digits and underscores, starting with a letter (max 100).
        language (str): e.g. "Python".
        group (str): query group, e.g. "Python_Low_Visibility".
        severity (str): e.g. "Info", "Low", "Medium", "High".
        executable (bool):
        cwe (int): CWE id of the query, optional.
    """

    name: str
    language: str
    group: str
    severity: str = "Low"
    executable: bool = True
    cwe: int = None

    def to_dict(self) -> dict:
        body = {
            "name": self.name,
            "language": self.language,
            "group": self.group,
            "severity": self.severity,
            "executable": self.executable,
        }
        if self.cwe is not None:
            body["cwe"] = self.cwe
        return body
