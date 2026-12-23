"""Query Editor API checked against the requests/responses the CxOne UI sends
(captured from a HAR file). No network: ApiClient.call_api is faked."""
import pytest
from unittest.mock import MagicMock

from CheckmarxPythonSDK.CxOne.queryEditorAPI import QueryEditorAPI
from CheckmarxPythonSDK.CxOne.dto import (
    CreateQueryRequest,
    QueryRequest,
    SessionRequest,
)


def fake_response(status=200, body=None):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = body
    return r


@pytest.fixture
def api():
    client = MagicMock()
    client.configuration.server_base_url = "https://x"
    return QueryEditorAPI(api_client=client)


def last_call(api):
    return api.api_client.call_api.call_args.kwargs


def test_create_session_parses_nested_data(api):
    api.api_client.call_api.return_value = fake_response(200, {
        "id": "ee76e6fd-5b3d-4357-9a95-bc2ebbe9914b",
        "data": {"status": "ALLOCATED", "requestID": "3027b099",
                 "permissions": {"tenant": {"view": True}}},
    })
    s = api.create_new_audit_session(SessionRequest(projectId="p", scanId="s"))
    assert last_call(api)["json"] == {"projectId": "p", "scanId": "s", "scanner": "sast"}
    assert s.id == "ee76e6fd-5b3d-4357-9a95-bc2ebbe9914b"
    assert s.status == "ALLOCATED"
    assert s.request_id == "3027b099"
    assert s.permissions["tenant"]["view"] is True


def test_health_check_accepts_200_and_204(api):
    for status in (200, 204):
        api.api_client.call_api.return_value = fake_response(status)
        assert api.heath_check_to_ensure_audit_session_is_kept_alive("sid") is True
    api.api_client.call_api.return_value = fake_response(404)
    assert api.heath_check_to_ensure_audit_session_is_kept_alive("sid") is False


def test_create_query_sends_ui_body_with_cwe(api):
    api.api_client.call_api.return_value = fake_response(
        200, {"id": "d29d622c-5e1e-4304-a92a-c52b19c65a3d"})
    r = api.create_or_override_query(
        CreateQueryRequest(name="test", language="Python",
                           group="Python_Low_Visibility", severity="Low",
                           executable=True, cwe=123), "sid")
    kw = last_call(api)
    assert kw["method"] == "POST"
    assert kw["url"] == "https://x/api/query-editor/sessions/sid/queries"
    assert kw["json"] == {"name": "test", "language": "Python",
                          "group": "Python_Low_Visibility", "severity": "Low",
                          "executable": True, "cwe": 123}
    assert r.id == "d29d622c-5e1e-4304-a92a-c52b19c65a3d"


def test_create_query_omits_cwe_when_not_given(api):
    api.api_client.call_api.return_value = fake_response(200, {"id": "x"})
    api.create_or_override_query(CreateQueryRequest("q", "Python", "G"), "sid")
    assert "cwe" not in last_call(api)["json"]


def test_create_query_rejects_legacy_request(api):
    with pytest.raises(TypeError):
        api.create_or_override_query(QueryRequest(path="a", name="b", source="c"), "sid")
    api.api_client.call_api.assert_not_called()


def test_get_query_reads_lowercase_metadata(api):
    api.api_client.call_api.return_value = fake_response(200, {
        "id": "KRSW4", "name": "test", "level": "Tenant",
        "path": "queries/Python/Python_Low_Visibility/test/test.cs", "source": "",
        "metadata": {"cwe": 327, "executable": True, "description": 0,
                     "language": "Python", "group": "Python_Low_Visibility",
                     "severity": "Low", "sastId": 2135686699643047936, "presets": []},
    })
    q = api.get_data_of_a_specified_query("sid", "KRSW4", True, True)
    assert q.metadata.cwe == 327
    assert q.metadata.severity == "Low"
    assert q.metadata.executable is True
    assert q.metadata.language == "Python"
    assert q.metadata.group == "Python_Low_Visibility"
    assert q.metadata.sast_id == 2135686699643047936
    assert q.metadata.presets == []


def test_queries_tree_keeps_leaf_data(api):
    api.api_client.call_api.return_value = fake_response(200, [{
        "isLeaf": False, "title": "ASP", "key": "ASP", "children": [{
            "isLeaf": True, "title": "FindByMemberAccess_ASP", "key": "IN4C2",
            "data": {"isOverride": "false", "level": "Cx", "severity": "info"}}]}])
    tree = api.get_query_editor_queries("sid", filters=["ASP"])
    leaf = tree[0].children[0]
    assert leaf.data == {"isOverride": "false", "level": "Cx", "severity": "info"}


def test_request_status_value_can_be_dict_or_list(api):
    api.api_client.call_api.return_value = fake_response(200, {
        "completed": False, "value": {"message": "Starting Audit Session:\nPreparing prerequisites"}})
    assert api.check_the_status_of_a_specified_request("sid", "rid").value["message"].startswith("Starting")
    api.api_client.call_api.return_value = fake_response(200, {
        "completed": True, "status": "Finished", "value": ["Java", "Python"]})
    st = api.check_the_status_of_a_specified_request("sid", "rid")
    assert st.completed is True and st.status == "Finished" and st.value == ["Java", "Python"]


def test_session_sources_tree(api):
    api.api_client.call_api.return_value = fake_response(200, [{
        "isLeaf": False, "title": ".checkmarx", "key": "/.checkmarx", "language": "",
        "children": [{"isLeaf": True, "title": "contributors.csv",
                      "key": "/.checkmarx/contributors.csv", "language": "text", "children": None}]}])
    tree = api.get_audit_session_sources("sid")
    assert last_call(api)["url"] == "https://x/api/query-editor/sessions/sid/sources"
    assert tree[0].children[0].language == "text"


def test_layouts_post_expected_bodies(api):
    api.api_client.call_api.return_value = fake_response(200, {"properties": []})
    assert api.get_create_query_layout("sid") == {"properties": []}
    kw = last_call(api)
    assert kw["url"].endswith("/sessions/sid/layout/createQuery") and kw["json"] == {}
    query = {"cwe": 123, "language": "Python", "name": "test"}
    api.get_edit_query_layout("sid", query)
    kw = last_call(api)
    assert kw["url"].endswith("/sessions/sid/layout/editQuery") and kw["json"] == query
