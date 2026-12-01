"""Mock-based tests for the async SCA scan report export (standalone SCA, no tenant needed)."""
import json
from unittest.mock import patch

import httpx
import pytest

from CheckmarxPythonSDK.api_client import ApiClient
from CheckmarxPythonSDK.configuration import Configuration
from CheckmarxPythonSDK.CxScaApiSDK.api import Sca

BASE = "https://api-sca.example.com"


def make_sca(handler):
    cfg = Configuration(
        server_base_url=BASE, token_url="https://platform.example.com/identity/connect/token",
        username="u", password="p", tenant_name="t", timeout=10, max_retries=1,
        rate_limit_capacity=1000, rate_limit_period=60,
    )
    session = httpx.Client(transport=httpx.MockTransport(handler))
    with patch("CheckmarxPythonSDK.api_client.create_session", return_value=session):
        client = ApiClient(configuration=cfg)
    client.token_manager.current_token = "tok"
    client.token_manager.token_refresh_func = lambda: "tok"
    return Sca(api_client=client)


@pytest.fixture(autouse=True)
def no_sleep():
    with patch("time.sleep"):
        yield


def test_create_sends_pdf_request_with_default_parameters():
    seen = {}

    def handler(req):
        seen["url"], seen["body"] = str(req.url), json.loads(req.content)
        return httpx.Response(202, json={"exportId": "e1"})

    assert make_sca(handler).create_scan_report_export("scan-1") == "e1"
    assert seen["url"] == f"{BASE}/export/requests"
    assert seen["body"]["ScanId"] == "scan-1"
    assert seen["body"]["FileFormat"] == "ScanReportPdf"
    assert seen["body"]["ExportParameters"]["excludePackages"] is False


def test_create_rejects_unknown_format():
    with pytest.raises(ValueError, match="file_format"):
        make_sca(lambda r: httpx.Response(500)).create_scan_report_export("s", "Docx")


def test_wait_polls_until_completed():
    states = iter(["Pending", "Exporting", "Completed"])

    def handler(req):
        return httpx.Response(200, json={"exportId": "e1", "exportStatus": next(states)})

    assert make_sca(handler).wait_for_scan_report_export("e1")["exportStatus"] == "Completed"


def test_wait_raises_on_failed_and_on_timeout():
    sca = make_sca(lambda r: httpx.Response(200, json={"exportStatus": "Failed", "errorMessage": "boom"}))
    with pytest.raises(RuntimeError, match="failed"):
        sca.wait_for_scan_report_export("e1")
    sca = make_sca(lambda r: httpx.Response(200, json={"exportStatus": "Exporting"}))
    with pytest.raises(TimeoutError):
        sca.wait_for_scan_report_export("e1", max_wait=0)


def test_download_returns_bytes_for_pdf_and_dict_for_json(tmp_path):
    def handler(req):
        assert str(req.url) == f"{BASE}/export/requests/e1/download"
        return httpx.Response(200, content=b"%PDF-1.7 data", headers={"content-type": "application/pdf"})

    sca = make_sca(handler)
    assert sca.download_scan_report_export("e1") == b"%PDF-1.7 data"
    dest = tmp_path / "r.pdf"
    assert sca.download_scan_report_export("e1", path=str(dest)) == str(dest)
    assert dest.read_bytes() == b"%PDF-1.7 data"

    sca = make_sca(lambda r: httpx.Response(200, json={"a": 1}))
    assert sca.download_scan_report_export("e1") == {"a": 1}


def test_export_scan_report_end_to_end_survives_what_the_sync_endpoint_cannot():
    """The sync GET .../risk-reports/{id}/export 504s at ~29s; the async flow never makes that call."""
    calls = []
    polls = iter(["Pending", "Completed"])

    def handler(req):
        calls.append((req.method, req.url.path))
        if req.method == "POST":
            return httpx.Response(202, json={"exportId": "e9"})
        if req.url.path.endswith("/download"):
            return httpx.Response(200, content=b"PDFBYTES", headers={"content-type": "application/pdf"})
        return httpx.Response(200, json={"exportId": "e9", "exportStatus": next(polls)})

    assert make_sca(handler).export_scan_report("scan-1") == b"PDFBYTES"
    assert calls[0] == ("POST", "/export/requests")
    assert not any("risk-reports" in path for _, path in calls)


def test_get_sbom_supported_file_formats_uses_absolute_url():
    seen = {}

    def handler(req):
        seen["url"] = str(req.url)
        return httpx.Response(200, json=[{"route": "/requests", "fileFormats": ["CycloneDxJson"]}])

    assert make_sca(handler).get_sbom_supported_file_formats()[0]["fileFormats"] == ["CycloneDxJson"]
    assert seen["url"] == f"{BASE}/export/file-formats"
