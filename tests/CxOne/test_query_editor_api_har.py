"""Query Editor API checked against the requests/responses the CxOne UI sends
(captured from a HAR file). No network: ApiClient.call_api is faked."""
import pytest
from unittest.mock import MagicMock

from CheckmarxPythonSDK.CxOne.queryEditorAPI import QueryEditorAPI
from CheckmarxPythonSDK.CxOne.dto import (
    CreateQueryRequest,
    QueryRequest,
    SessionRequest,
    AuditQuery,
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


def test_run_validate_and_source_bodies_omit_unset_fields(api):
    api.api_client.call_api.return_value = fake_response(
        200, {"id": "e0f3fe44-bbb9-45e5-bfb3-5a69791fbd6f"})
    # the UI runs a query as [{"id": "<key>"}]; "source": null made the run fail (804)
    api.execute_the_queries_on_the_audit_session_scanned_project([AuditQuery(id="K")], "sid")
    kw = last_call(api)
    assert kw["url"].endswith("/sessions/sid/queries/run") and kw["json"] == [{"id": "K"}]
    api.validate_the_queries_provided([AuditQuery(id="K")], "sid")
    assert last_call(api)["json"] == [{"id": "K"}]
    api.update_multiple_query_sources([AuditQuery(id="K", source="result = All.NewCxList();")], "sid")
    assert last_call(api)["json"] == [{"id": "K", "source": "result = All.NewCxList();"}]


def test_update_metadata_can_set_cwe(api):
    api.api_client.call_api.return_value = fake_response(
        200, {"id": "ca775bf5-dd74-4e6c-a94a-f92718b01f91"})
    api.update_specified_query_metadata("Low", "sid", "KEY", cwe=121, executable=True, description=0)
    kw = last_call(api)
    assert kw["method"] == "PUT" and kw["url"].endswith("/sessions/sid/queries/KEY/metadata")
    assert kw["json"] == {"severity": "Low", "cwe": 121, "executable": True, "description": 0}
    api.update_specified_query_metadata("Medium", "sid", "KEY")
    assert last_call(api)["json"] == {"severity": "Medium"}


def test_source_file_is_url_encoded_text(api):
    resp = fake_response(200)
    resp.text = '"""Memory measurement"""\nimport sys\n'
    api.api_client.call_api.return_value = resp
    text = api.get_audit_session_source_file("sid", "/memcpu.py")
    assert last_call(api)["url"] == "https://x/api/query-editor/sessions/sid/sources/%2Fmemcpu.py"
    assert text.startswith('"""Memory')


def test_results_table_layout(api):
    api.api_client.call_api.return_value = fake_response(
        200, {"properties": [{"title": "Source File", "key": "sourceFile"}], "dependencies": []})
    out = api.get_results_table_layout("sid")
    kw = last_call(api)
    assert kw["method"] == "POST" and kw["url"].endswith("/sessions/sid/layout/resultsTable") and kw["json"] == {}
    assert out["properties"][0]["key"] == "sourceFile"


def test_results_summary_tree_run_id_is_optional(api):
    from CheckmarxPythonSDK.CxOne.queryEditorAPI import get_all_results_data_summary_tree_for_all_the_session_runs as f
    import inspect
    assert inspect.signature(f).parameters["run_id"].default is None
    api.api_client.call_api.return_value = fake_response(200, [{
        "isLeaf": False, "title": "Run 1", "key": "r", "children": [{
            "isLeaf": True, "title": "Weak_Post_Quantum_Cryptography (16)", "key": "751077d4",
            "data": {"severity": "low"}, "children": []}]}])
    tree = api.get_all_results_data_summary_tree_for_all_the_session_runs("sid", run_id="r")
    assert tree[0].children[0].data == {"severity": "low"}


def test_empty_query_builder_history_is_an_empty_list(api):
    api.api_client.call_api.side_effect = ValueError("HttpStatusCode: 204", "ErrorMessage: ")
    assert api.get_query_builder_history("sid") == []
    api.api_client.call_api.side_effect = ValueError("HttpStatusCode: 500", "ErrorMessage: boom")
    with pytest.raises(ValueError):
        api.get_query_builder_history("sid")


def test_attack_vector_keeps_nodes(api):
    api.api_client.call_api.return_value = fake_response(200, {
        "vulnerabilityId": "eb4545b8", "state": "", "pathSize": 1,
        "nodes": [{"name": "generate_private_key", "language": "python",
                   "fullName": "rsa.generate_private_key", "typeName": "generate_private_key",
                   "line": 30, "startColumn": 19, "endColumn": 39,
                   "domType": "MethodInvokeExpr", "nodeId": 10764, "fileId": "/pdf_sign.py"}],
        "sourceFile": "/pdf_sign.py", "sourceLine": 30, "sourceId": 10764,
        "sourceName": "generate_private_key", "sourceType": "MethodInvokeExpr",
        "destinationFile": "/pdf_sign.py", "destinationLine": 30, "destinationId": 10764,
        "destinationName": "generate_private_key", "destinationType": "MethodInvokeExpr"})
    r = api.get_specified_vulnerability_data_such_as_attack_vector("sid", "rid", "vid")
    assert len(r.nodes) == 1
    n = r.nodes[0]
    assert (n.name, n.full_name, n.line, n.start_column, n.end_column) == (
        "generate_private_key", "rsa.generate_private_key", 30, 19, 39)
    assert (n.dom_type, n.node_id, n.file_id) == ("MethodInvokeExpr", 10764, "/pdf_sign.py")


def test_vulnerability_list_items_have_no_nodes(api):
    from CheckmarxPythonSDK.CxOne.dto import ResultsResponse
    r = ResultsResponse.from_dict({"data": [{"vulnerabilityId": "v", "sourceFile": "/a.py"}], "totalCount": 1})
    assert r.data[0].nodes is None


def test_override_body_matches_ui(api):
    # as sent by the UI to override Check_HSTS_Configuration at tenant level
    api.api_client.call_api.return_value = fake_response(
        200, {"id": "42bb306e-6669-47fe-b95f-e75cd481dd21"})
    api.create_or_override_query(CreateQueryRequest(
        name="Check_HSTS_Configuration", language="Python", group="General",
        severity="Info", executable=False, cwe=0, id="IN4C2UDZ", level="tenant",
        path="queries/Python/General/Check_HSTS_Configuration/Check_HSTS_Configuration.cs",
        description=0, sast_id=5414, presets=[]), "sid")
    assert last_call(api)["json"] == {
        "cwe": 0, "executable": False, "description": 0, "language": "Python",
        "group": "General", "severity": "Info", "sastId": 5414, "presets": [],
        "id": "IN4C2UDZ", "name": "Check_HSTS_Configuration", "level": "tenant",
        "path": "queries/Python/General/Check_HSTS_Configuration/Check_HSTS_Configuration.cs"}


def test_override_of_builds_body_from_a_read_query(api):
    api.api_client.call_api.return_value = fake_response(200, {
        "id": "IN4C2UDZ", "name": "Check_HSTS_Configuration", "level": "Cx",
        "path": "queries/Python/General/Check_HSTS_Configuration/Check_HSTS_Configuration.cs",
        "source": "", "metadata": {"cwe": 0, "executable": False, "description": 0,
                                   "language": "Python", "group": "General", "severity": "Info",
                                   "sastId": 5414, "presets": []}})
    q = api.get_data_of_a_specified_query("sid", "IN4C2UDZ", True, False)
    body = CreateQueryRequest.override_of(q).to_dict()
    assert body["id"] == "IN4C2UDZ" and body["level"] == "tenant" and body["sastId"] == 5414
    assert body["path"].endswith("Check_HSTS_Configuration.cs") and body["cwe"] == 0
    assert body["presets"] == []


def test_plain_create_body_has_no_override_fields():
    assert set(CreateQueryRequest("q", "Python", "G", cwe=1).to_dict()) == {
        "name", "language", "group", "severity", "executable", "cwe"}
