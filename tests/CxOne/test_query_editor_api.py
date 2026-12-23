"""Live tests for the Query Editor API (/api/query-editor).

They need a CxOne tenant (credentials as for every other SDK call) and a
project with a finished SAST scan that contains Python sources. Set:

    CX_QE_PROJECT_ID        project id
    CX_QE_SCAN_ID           id of a finished SAST scan of that project

Optional:

    CX_QE_RESULT_QUERY      product query to run for the results tests; it must
                            return results on that scan (default
                            Weak_Post_Quantum_Cryptography)
    CX_QE_OVERRIDE_QUERY    product query to override at tenant level (default
                            Find_AWSLambda_Boto3_Session); the override test is
                            skipped if the query is already overridden

Without the two required variables every test here is skipped. What the tests
write to the tenant: one audit session, uniquely named throwaway queries
(ZZ_Test_<hex>) and, in the override test, a short-lived tenant-level override
of a product query. All of it is deleted again, also when a test fails.
"""
import os
import time
import uuid

import pytest

from CheckmarxPythonSDK.CxOne import (
    create_new_audit_session,
    heath_check_to_ensure_audit_session_is_kept_alive,
    delete_audit_session_with_specific_id,
    get_query_editor_session_logs,
    scan_the_audit_session_sources,
    get_audit_session_sources,
    get_audit_session_source_file,
    get_create_query_layout,
    get_edit_query_layout,
    get_results_table_layout,
    create_or_override_query,
    get_query_editor_queries,
    get_data_of_a_specified_query,
    delete_a_specified_custom_or_overridden_query,
    update_specified_query_metadata,
    update_multiple_query_sources,
    validate_the_queries_provided,
    execute_the_queries_on_the_audit_session_scanned_project,
    check_the_status_of_a_specified_request,
    cancel_the_specified_request_execution,
    get_all_results_data_summary_tree_for_all_the_session_runs,
    get_all_vulnerabilities_related_to_a_given_result,
    get_specified_vulnerability_data_such_as_attack_vector,
    get_specified_result_debug_messages,
    get_query_builder_history,
    delete_query_builder_gpt_history,
)
from CheckmarxPythonSDK.CxOne.dto import (
    SessionRequest,
    CreateQueryRequest,
    AuditQuery,
)

PROJECT_ID = os.getenv("CX_QE_PROJECT_ID")
SCAN_ID = os.getenv("CX_QE_SCAN_ID")
RESULT_QUERY = os.getenv("CX_QE_RESULT_QUERY", "Weak_Post_Quantum_Cryptography")
OVERRIDE_QUERY = os.getenv("CX_QE_OVERRIDE_QUERY", "Find_AWSLambda_Boto3_Session")

pytestmark = pytest.mark.skipif(
    not (PROJECT_ID and SCAN_ID),
    reason="set CX_QE_PROJECT_ID and CX_QE_SCAN_ID to run the live Query Editor tests",
)

LANGUAGE = "Python"
GROUP = "Python_Low_Visibility"


def wait_for(session_id, request_id, timeout=300):
    """Poll a session request until it completes; return its RequestStatus."""
    end = time.time() + timeout
    status = None
    while time.time() < end:
        status = check_the_status_of_a_specified_request(session_id, request_id)
        if status.completed:
            return status
        time.sleep(3)
    pytest.fail(f"request {request_id} did not complete in {timeout}s: {status}")


def find_leaves(session_id, title):
    """All leaves of the Python queries tree with this title."""
    found = []

    def walk(nodes):
        for node in nodes or []:
            if node.is_leaf and node.title == title:
                found.append(node)
            walk(node.children)

    walk(get_query_editor_queries(session_id, filters=[LANGUAGE]))
    return found


@pytest.fixture(scope="module")
def session_id():
    """One audit session with its sources scanned, shared by the tests."""
    session = create_new_audit_session(
        SessionRequest(projectId=PROJECT_ID, scanId=SCAN_ID)
    )
    assert session.id and session.request_id
    try:
        ready = wait_for(session.id, session.request_id)
        assert ready.status == "Finished", ready
        # a query run fails (code 804) until the sources have been scanned
        scan = scan_the_audit_session_sources(session.id)
        scanned = wait_for(session.id, scan.id)
        assert scanned.status == "Finished", scanned
        yield session.id
    finally:
        delete_audit_session_with_specific_id(session.id)


@pytest.fixture
def throwaway_query(session_id):
    """Create a uniquely named query with CWE 327; delete it afterwards."""
    name = f"ZZ_Test_{uuid.uuid4().hex[:8]}"
    created = create_or_override_query(
        CreateQueryRequest(name, LANGUAGE, GROUP, severity="Low", executable=True, cwe=327),
        session_id,
    )
    assert created.id
    time.sleep(3)
    leaves = find_leaves(session_id, name)
    assert len(leaves) == 1, f"{name} not found in the queries tree"
    key = leaves[0].key
    try:
        yield name, key
    finally:
        for leaf in find_leaves(session_id, name):
            delete_a_specified_custom_or_overridden_query(session_id, leaf.key)


# ---------------------------------------------------------------- session

def test_create_new_audit_session_parses_the_response(session_id):
    # the fixture created the session; here: it is alive
    assert heath_check_to_ensure_audit_session_is_kept_alive(session_id) is True


def test_check_the_status_of_a_specified_request(session_id):
    scan = scan_the_audit_session_sources(session_id)
    status = wait_for(session_id, scan.id)
    assert status.completed is True and status.status == "Finished"


def test_get_query_editor_session_logs(session_id):
    logs = get_query_editor_session_logs(session_id)
    assert isinstance(logs, bytes) and logs[:2] == b"PK"  # a zip archive


def test_delete_audit_session_with_specific_id():
    session = create_new_audit_session(
        SessionRequest(projectId=PROJECT_ID, scanId=SCAN_ID)
    )
    assert delete_audit_session_with_specific_id(session.id) is True


# ------------------------------------------------------------------- reads

def test_get_query_editor_queries_keeps_leaf_data(session_id):
    leaves = find_leaves(session_id, RESULT_QUERY)
    assert leaves, f"{RESULT_QUERY} not in the tree"
    assert {"isOverride", "level", "severity"} <= set(leaves[0].data)


def test_get_audit_session_sources_and_source_file(session_id):
    tree = get_audit_session_sources(session_id)
    assert tree

    def first_file(nodes):
        for node in nodes:
            if node.is_leaf and node.language == "python":
                return node.key
            found = first_file(node.children or [])
            if found:
                return found

    path = first_file(tree)
    assert path, "no python source file in the session"
    assert len(get_audit_session_source_file(session_id, path)) > 0


def test_layouts(session_id):
    assert get_create_query_layout(session_id)["properties"]
    assert get_results_table_layout(session_id)["properties"]
    leaf = find_leaves(session_id, RESULT_QUERY)[0]
    query = get_data_of_a_specified_query(session_id, leaf.key, True, False)
    assert get_edit_query_layout(session_id, {
        "id": query.id, "name": query.name, "level": query.level, "path": query.path,
        "cwe": query.metadata.cwe, "executable": query.metadata.executable,
        "language": query.metadata.language, "group": query.metadata.group,
        "severity": query.metadata.severity, "sastId": query.metadata.sast_id,
        "presets": query.metadata.presets, "description": query.metadata.description,
    })["properties"]


def test_get_data_of_a_specified_query(session_id):
    leaf = find_leaves(session_id, RESULT_QUERY)[0]
    query = get_data_of_a_specified_query(session_id, leaf.key, True, True)
    assert query.name == RESULT_QUERY and query.source
    assert query.metadata.language == LANGUAGE and query.metadata.severity


# ------------------------------------------------------- create / update

def test_create_or_override_query_with_cwe(session_id, throwaway_query):
    name, key = throwaway_query
    query = get_data_of_a_specified_query(session_id, key, True, False)
    assert query.name == name and query.level == "Tenant"
    assert query.metadata.cwe == 327
    assert (query.metadata.language, query.metadata.group) == (LANGUAGE, GROUP)
    assert query.metadata.severity == "Low" and query.metadata.executable is True


def test_update_specified_query_metadata_changes_cwe_and_severity(session_id, throwaway_query):
    _, key = throwaway_query
    request = update_specified_query_metadata("Medium", session_id, key, cwe=121)
    assert wait_for(session_id, request.id).status == "Finished"
    metadata = get_data_of_a_specified_query(session_id, key, True, False).metadata
    assert metadata.cwe == 121 and metadata.severity == "Medium"


def test_update_multiple_query_sources_and_validate(session_id, throwaway_query):
    _, key = throwaway_query
    source = "result = All.NewCxList();"
    updated = update_multiple_query_sources([AuditQuery(id=key, source=source)], session_id)
    assert wait_for(session_id, updated.id).status == "Finished"
    assert get_data_of_a_specified_query(session_id, key, False, True).source.strip() == source
    validated = validate_the_queries_provided([AuditQuery(id=key)], session_id)
    status = wait_for(session_id, validated.id)
    assert status.status == "Finished" and status.value == {"failed_queries": []}


def test_delete_a_specified_custom_or_overridden_query(session_id, throwaway_query):
    name, key = throwaway_query
    deleted = delete_a_specified_custom_or_overridden_query(session_id, key)
    assert wait_for(session_id, deleted.id).status == "Finished"
    time.sleep(2)
    assert find_leaves(session_id, name) == []


def test_override_an_existing_query(session_id):
    before = find_leaves(session_id, OVERRIDE_QUERY)
    if len(before) != 1 or before[0].data.get("isOverride") == "true":
        pytest.skip(f"{OVERRIDE_QUERY} is missing or already overridden; not touching it")
    product = get_data_of_a_specified_query(session_id, before[0].key, True, True)
    created = create_or_override_query(CreateQueryRequest.override_of(product), session_id)
    assert created.id
    override_key = None
    try:
        time.sleep(3)
        overrides = [leaf for leaf in find_leaves(session_id, OVERRIDE_QUERY)
                     if leaf.data.get("level") == "Tenant"]
        assert len(overrides) == 1 and overrides[0].data["isOverride"] == "true"
        override_key = overrides[0].key
        override = get_data_of_a_specified_query(session_id, override_key, True, True)
        assert override.level == "Tenant" and override.path == product.path
        assert override.metadata.cwe == product.metadata.cwe
        assert override.source.strip() == f"result = base.{OVERRIDE_QUERY}();"
        source = f"result = base.{OVERRIDE_QUERY}();\n"
        updated = update_multiple_query_sources([AuditQuery(id=override_key, source=source)], session_id)
        assert wait_for(session_id, updated.id).status == "Finished"
    finally:
        for leaf in find_leaves(session_id, OVERRIDE_QUERY):
            if leaf.data.get("level") == "Tenant":
                delete_a_specified_custom_or_overridden_query(session_id, leaf.key)
    time.sleep(3)
    after = find_leaves(session_id, OVERRIDE_QUERY)
    assert [leaf.data["level"] for leaf in after] == ["Cx"], "override was not removed"


# ------------------------------------------------------------- run, results

@pytest.fixture(scope="module")
def run_id(session_id):
    leaf = find_leaves(session_id, RESULT_QUERY)[0]
    run = execute_the_queries_on_the_audit_session_scanned_project(
        [AuditQuery(id=leaf.key)], session_id
    )
    status = wait_for(session_id, run.id)
    assert status.status == "Finished", status
    return run.id


@pytest.fixture(scope="module")
def result_leaf(session_id, run_id):
    tree = get_all_results_data_summary_tree_for_all_the_session_runs(session_id, run_id)
    leaves = []

    def walk(nodes):
        for node in nodes or []:
            if node.is_leaf and node.title.startswith(RESULT_QUERY):
                leaves.append(node)
            walk(node.children)

    walk(tree)
    if not leaves:
        pytest.skip(f"{RESULT_QUERY} returned no results on this scan")
    return leaves[0]


def test_execute_the_queries_and_get_results_tree(session_id, run_id):
    tree = get_all_results_data_summary_tree_for_all_the_session_runs(
        session_id, run_id=run_id
    )
    assert tree and tree[0].key == run_id
    # run_id is optional: all runs of the session
    assert get_all_results_data_summary_tree_for_all_the_session_runs(session_id)


def test_get_all_vulnerabilities_related_to_a_given_result(session_id, result_leaf):
    result = get_all_vulnerabilities_related_to_a_given_result(session_id, result_leaf.key)
    assert result.total_count == len(result.data) > 0
    assert result.data[0].vulnerability_id and result.data[0].source_file


def test_get_specified_vulnerability_data_such_as_attack_vector(session_id, result_leaf):
    first = get_all_vulnerabilities_related_to_a_given_result(
        session_id, result_leaf.key
    ).data[0]
    vulnerability = get_specified_vulnerability_data_such_as_attack_vector(
        session_id, result_leaf.key, first.vulnerability_id
    )
    assert vulnerability.vulnerability_id == first.vulnerability_id
    assert vulnerability.nodes, "the attack-vector nodes were dropped"
    node = vulnerability.nodes[0]
    assert node.name and node.full_name and node.file_id and node.line


def test_get_specified_result_debug_messages(session_id, result_leaf):
    messages = get_specified_result_debug_messages(session_id, result_leaf.key)
    assert messages.total_count is not None


def test_cancel_the_specified_request_execution(session_id):
    leaf = find_leaves(session_id, RESULT_QUERY)[0]
    run = execute_the_queries_on_the_audit_session_scanned_project(
        [AuditQuery(id=leaf.key)], session_id
    )
    assert cancel_the_specified_request_execution(session_id, run.id) is True
    status = wait_for(session_id, run.id)
    assert status.status in ("Canceled", "Finished")  # a fast run may finish first


# ------------------------------------------------------------ query builder

def test_get_query_builder_history_empty_is_a_list(session_id):
    assert get_query_builder_history(session_id) == []


def test_delete_query_builder_gpt_history(session_id):
    assert delete_query_builder_gpt_history(session_id) is True


@pytest.mark.skip(reason="uses AI credits; the tenant answered 500 / code 916 (AI assistant error)")
def test_process_query_builder_gpt_request():
    pass
