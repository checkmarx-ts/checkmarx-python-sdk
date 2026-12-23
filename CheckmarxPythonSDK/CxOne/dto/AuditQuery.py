from dataclasses import dataclass


@dataclass
class AuditQuery:
    id: str = None
    source: str = None

    def to_dict(self) -> dict:
        """Request body item without unset fields.

        The Query Editor run call is sent by the UI as ``[{"id": "<key>"}]``;
        sending ``"source": null`` as well made the run fail (code 804).
        """
        return {k: v for k, v in (("id", self.id), ("source", self.source)) if v is not None}
