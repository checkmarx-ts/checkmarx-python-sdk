from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class SessionResponse:
    """Response of ``POST /api/query-editor/sessions``.

    The server answers ``{"id": ..., "data": {"status": "ALLOCATED", "requestID": ...,
    "permissions": {...}}}``. Poll ``check_the_status_of_a_specified_request(id, request_id)``
    until it reports ``completed`` before using the session.
    """

    id: str = None
    status: str = None
    scan_id: str = None
    request_id: str = None
    permissions: Dict[str, Any] = None

    @classmethod
    def from_dict(cls, item: dict) -> "SessionResponse":
        data = item.get("data") or {}
        return cls(
            id=item.get("id"),
            status=data.get("status", item.get("status")),
            scan_id=item.get("scanId"),
            request_id=data.get("requestID"),
            permissions=data.get("permissions"),
        )
