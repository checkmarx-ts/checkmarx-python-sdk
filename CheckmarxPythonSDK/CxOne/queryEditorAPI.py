from dataclasses import dataclass, asdict
from CheckmarxPythonSDK.api_client import ApiClient
from CheckmarxPythonSDK.CxOne.config import construct_configuration
from CheckmarxPythonSDK.utilities.compat import OK, NO_CONTENT
from typing import List
from urllib.parse import quote
from .dto import (
    ResultsSummaryTree,
    ResultsResponse,
    ResultResponse,
    DebugMessageResponse,
    AsyncRequestResponse,
    QueriesTree,
    CreateQueryRequest,
    SessionRequest,
    SessionResponse,
    QueryResponse,
    AuditQuery,
    RequestStatus,
    QueryBuilderMessage,
    QueryBuilderPrompt,
)


class QueryEditorAPI(object):

    def __init__(self, api_client: ApiClient = None):
        if api_client is None:
            configuration = construct_configuration()
            api_client = ApiClient(configuration=configuration)
        self.api_client = api_client
        self.base_url = (
            f"{self.api_client.configuration.server_base_url}"
            "/api/query-editor"
        )

    def create_new_audit_session(
        self, data: SessionRequest
    ) -> SessionResponse:
        """
        Args:
            data (SessionRequest):

        Returns:
            SessionResponse
        """
        url = f"{self.base_url}/sessions"
        response = self.api_client.call_api(
            method="POST", url=url,
            json={k: v for k, v in asdict(data).items() if v is not None}
        )
        return SessionResponse.from_dict(response.json())

    def heath_check_to_ensure_audit_session_is_kept_alive(
        self, session_id: str
    ) -> bool:
        """
        Args:
            session_id (str):

        Returns:
            bool
        """
        url = f"{self.base_url}/sessions/{session_id}"
        response = self.api_client.call_api(method="PATCH", url=url)
        # the server answers 200 with an empty body (older docs said 204)
        return response.status_code in (OK, NO_CONTENT)

    def delete_audit_session_with_specific_id(
        self, session_id: str
    ) -> bool:
        """
        Args:
            session_id (str):

        Returns:
            bool
        """
        url = f"{self.base_url}/sessions/{session_id}"
        response = self.api_client.call_api(method="DELETE", url=url)
        return response.status_code == NO_CONTENT

    def get_query_editor_session_logs(
        self, session_id: str
    ) -> bytes:
        """
        Args:
            session_id (str):

        Returns:
            bytes
        """
        url = f"{self.base_url}/sessions/{session_id}/logs"
        response = self.api_client.call_api(method="GET", url=url)
        return response.content

    def scan_the_audit_session_sources(
        self, session_id: str
    ) -> AsyncRequestResponse:
        """
        Args:
            session_id (str):

        Returns:
            AsyncRequestResponse
        """
        url = f"{self.base_url}/sessions/{session_id}/sources/scan"
        response = self.api_client.call_api(method="POST", url=url)
        return AsyncRequestResponse.from_dict(response.json())

    def create_or_override_query(
        self, data: CreateQueryRequest, session_id: str
    ) -> AsyncRequestResponse:
        """
        Create a custom query, or override an existing one, in the session
        (POST /api/query-editor/sessions/{id}/queries). A new query can carry
        a CWE; to override a query pass ``CreateQueryRequest.override_of(query)``
        (the UI sends the query's full metadata plus its ``id``, ``level`` and
        ``path``) and then set the new source with ``update_multiple_query_sources``. The request body is ``{name, language, group,
        severity, executable, cwe}``; the query source is set separately with
        ``update_multiple_query_sources``.

        Args:
            data (CreateQueryRequest):
            session_id (str):

        Returns:
            AsyncRequestResponse: ``id`` is the id of the new query (a UUID, not
            the base32 key used in the queries tree).
        """
        if not isinstance(data, CreateQueryRequest):
            raise TypeError(
                "create_or_override_query expects a CreateQueryRequest "
                "(name, language, group, severity, executable, cwe); the "
                "old QueryRequest(path, name, source, metadata) body is rejected "
                "by the server with 400/792"
            )
        url = f"{self.base_url}/sessions/{session_id}/queries"
        response = self.api_client.call_api(
            method="POST", url=url, json=data.to_dict()
        )
        return AsyncRequestResponse.from_dict(response.json())

    def get_audit_session_sources(self, session_id: str) -> List[QueriesTree]:
        """
        Source files of the scanned project in the session (GET .../sources).

        Args:
            session_id (str):

        Returns:
            List[QueriesTree]
        """
        url = f"{self.base_url}/sessions/{session_id}/sources"
        response = self.api_client.call_api(method="GET", url=url)
        return [QueriesTree.from_dict(item) for item in (response.json() or [])]

    def get_create_query_layout(self, session_id: str) -> dict:
        """
        Form definition of the "create query" dialog (POST .../layout/createQuery):
        field names, validation rules and the allowed languages, groups and severities.

        Args:
            session_id (str):

        Returns:
            dict
        """
        url = f"{self.base_url}/sessions/{session_id}/layout/createQuery"
        response = self.api_client.call_api(method="POST", url=url, json={})
        return response.json()

    def get_results_table_layout(self, session_id: str) -> dict:
        """
        Column definition of the results table (POST .../layout/resultsTable).

        Args:
            session_id (str):

        Returns:
            dict
        """
        url = f"{self.base_url}/sessions/{session_id}/layout/resultsTable"
        response = self.api_client.call_api(method="POST", url=url, json={})
        return response.json()

    def get_audit_session_source_file(self, session_id: str, file_path: str) -> str:
        """
        Content of one source file of the scanned project
        (GET .../sources/{url-encoded path}, answered as text/plain).

        Args:
            session_id (str):
            file_path (str): the key from the sources tree, e.g. "/memcpu.py".

        Returns:
            str
        """
        url = (
            f"{self.base_url}/sessions/{session_id}"
            f"/sources/{quote(file_path, safe='')}"
        )
        response = self.api_client.call_api(method="GET", url=url)
        return response.text

    def get_edit_query_layout(self, session_id: str, query: dict) -> dict:
        """
        Form definition of the "edit query" dialog (POST .../layout/editQuery).

        Args:
            session_id (str):
            query (dict): the query's metadata as returned by
                ``GET .../queries/{key}?includeMetadata=true`` (``cwe``, ``executable``,
                ``language``, ``group``, ``severity``, ``sastId``, ``presets``, ``id``,
                ``name``, ``level``, ``path``).

        Returns:
            dict
        """
        url = f"{self.base_url}/sessions/{session_id}/layout/editQuery"
        response = self.api_client.call_api(method="POST", url=url, json=query)
        return response.json()

    def get_query_editor_queries(
        self,
        session_id: str,
        level: str = None,
        ids: List[str] = None,
        filters: List[str] = None,
    ) -> List[QueriesTree]:
        """
        Args:
            session_id (str): The session ID.
            level (str): Parameter to filter queries by its level.
            ids (List[str]): Parameter to filter queries by its IDs.
            filters (List[str]): Filters for queries. Language on SAST
                or Technology on IaC.

        Returns:
            List[QueriesTree]
        """
        url = f"{self.base_url}/sessions/{session_id}/queries"
        params = {"level": level, "ids": ids, "filters": filters}
        response = self.api_client.call_api(
            method="GET", url=url, params=params
        )
        return [
            QueriesTree.from_dict(item) for item in (response.json() or [])
        ]

    def get_data_of_a_specified_query(
        self,
        session_id: str,
        editor_query_id: str,
        include_metadata: bool = False,
        include_source: bool = False,
    ) -> QueryResponse:
        """
        Args:
            session_id (str): The session ID.
            editor_query_id (str):
            include_metadata (bool): If true, include the metadata
                object in the response.
            include_source (bool): If true, include the source of the
                query object in the response.

        Returns:
            QueryResponse
        """
        url = (
            f"{self.base_url}/sessions/{session_id}"
            f"/queries/{editor_query_id}"
        )
        params = {
            "includeMetadata": include_metadata,
            "includeSource": include_source,
        }
        response = self.api_client.call_api(
            method="GET", url=url, params=params
        )
        return QueryResponse.from_dict(response.json())

    def delete_a_specified_custom_or_overridden_query(
        self, session_id: str, editor_query_id: str
    ) -> AsyncRequestResponse:
        """
        Args:
            session_id (str):
            editor_query_id (str):

        Returns:
            AsyncRequestResponse
        """
        url = (
            f"{self.base_url}/sessions/{session_id}"
            f"/queries/{editor_query_id}"
        )
        response = self.api_client.call_api(method="DELETE", url=url)
        return AsyncRequestResponse.from_dict(response.json())

    def update_specified_query_metadata(
        self,
        severity: str,
        session_id: str,
        editor_query_id: str,
        cwe: int = None,
        executable: bool = None,
        description: int = None,
    ) -> AsyncRequestResponse:
        """
        Update a query's metadata (PUT .../queries/{key}/metadata).

        Args:
            severity (str): e.g. "Info", "Low", "Medium", "High".
            session_id (str):
            editor_query_id (str): the base32 query key from the queries tree.
            cwe (int): new CWE id, optional.
            executable (bool): optional.
            description (int): optional.

        Returns:
            AsyncRequestResponse
        """
        url = (
            f"{self.base_url}/sessions/{session_id}"
            f"/queries/{editor_query_id}/metadata"
        )
        body = {"severity": severity}
        if cwe is not None:
            body["cwe"] = cwe
        if executable is not None:
            body["executable"] = executable
        if description is not None:
            body["description"] = description
        response = self.api_client.call_api(method="PUT", url=url, json=body)
        return AsyncRequestResponse.from_dict(response.json())

    def update_multiple_query_sources(
        self, data: List[AuditQuery], session_id: str
    ) -> AsyncRequestResponse:
        url = f"{self.base_url}/sessions/{session_id}/queries/source"
        response = self.api_client.call_api(
            method="PUT",
            url=url,
            json=[item.to_dict() for item in data],
        )
        return AsyncRequestResponse.from_dict(response.json())

    def validate_the_queries_provided(
        self, data: List[AuditQuery], session_id: str
    ) -> AsyncRequestResponse:
        url = f"{self.base_url}/sessions/{session_id}/queries/validate"
        response = self.api_client.call_api(
            method="POST",
            url=url,
            json=[item.to_dict() for item in data],
        )
        return AsyncRequestResponse.from_dict(response.json())

    def execute_the_queries_on_the_audit_session_scanned_project(
        self, data: List[AuditQuery], session_id: str
    ) -> AsyncRequestResponse:
        """
        Run queries on the session's scanned project (POST .../queries/run).

        Call ``scan_the_audit_session_sources`` and wait for its request to
        finish first; otherwise the run ends with status ``Failed`` (code 804).
        The returned ``id`` is the run id: pass it as ``run_id`` to
        ``get_all_results_data_summary_tree_for_all_the_session_runs``.
        """
        url = f"{self.base_url}/sessions/{session_id}/queries/run"
        response = self.api_client.call_api(
            method="POST",
            url=url,
            json=[item.to_dict() for item in data],
        )
        return AsyncRequestResponse.from_dict(response.json())

    def check_the_status_of_a_specified_request(
        self, session_id: str, request_id: str = None
    ) -> RequestStatus:
        url = (
            f"{self.base_url}/sessions/{session_id}"
            f"/requests/{request_id}"
        )
        response = self.api_client.call_api(method="GET", url=url)
        return RequestStatus.from_dict(response.json())

    def cancel_the_specified_request_execution(
        self, session_id: str, request_id: str = None
    ) -> bool:
        url = (
            f"{self.base_url}/sessions/{session_id}"
            f"/requests/{request_id}/cancel"
        )
        response = self.api_client.call_api(method="PUT", url=url)
        return response.status_code == OK

    def get_all_results_data_summary_tree_for_all_the_session_runs(
        self,
        session_id: str,
        run_id: str = None,
        hide_empty: bool = False,
    ) -> List[ResultsSummaryTree]:
        """
        Args:
            session_id (str): The session ID.
            run_id (str): Filter results by the query execution run id.
            hide_empty (bool): If true, hide queries that have 0
                results.

        Returns:
            List[ResultsSummaryTree]
        """
        url = f"{self.base_url}/sessions/{session_id}/results"
        params = {"runId": run_id, "hideEmpty": hide_empty}
        response = self.api_client.call_api(
            method="GET", url=url, params=params
        )
        return [
            ResultsSummaryTree.from_dict(item)
            for item in (response.json() or [])
        ]

    def get_all_vulnerabilities_related_to_a_given_result(
        self,
        session_id: str,
        result_id: str,
        page_size: int = 1000,
        current_page: int = 1,
    ) -> ResultsResponse:
        """
        Args:
            session_id (str):
            result_id (str):
            page_size (int):
            current_page (int):

        Returns:
            ResultsResponse
        """
        url = (
            f"{self.base_url}/sessions/{session_id}"
            f"/results/{result_id}/vulnerabilities"
        )
        params = {"pageSize": page_size, "currentPage": current_page}
        response = self.api_client.call_api(
            method="GET", url=url, params=params
        )
        return ResultsResponse.from_dict(response.json())

    def get_specified_vulnerability_data_such_as_attack_vector(
        self,
        session_id: str,
        result_id: str,
        vulnerability_id: str,
    ) -> ResultResponse:
        url = (
            f"{self.base_url}/sessions/{session_id}"
            f"/results/{result_id}/vulnerabilities/{vulnerability_id}"
        )
        response = self.api_client.call_api(method="GET", url=url)
        return ResultResponse.from_dict(response.json())

    def get_specified_result_debug_messages(
        self,
        session_id: str,
        result_id: str,
        page_size: int = 1000,
        current_page: int = 1,
    ) -> DebugMessageResponse:
        url = (
            f"{self.base_url}/sessions/{session_id}"
            f"/results/{result_id}/debug-messages"
        )
        params = {"pageSize": page_size, "currentPage": current_page}
        response = self.api_client.call_api(
            method="GET", url=url, params=params
        )
        return DebugMessageResponse.from_dict(response.json())

    def get_query_builder_history(
        self, session_id: str
    ) -> List[QueryBuilderMessage]:
        """
        Args:
            session_id (str):

        Returns:
            List[QueryBuilderMessage]
        """
        url = f"{self.base_url}/sessions/{session_id}/gpt"
        try:
            response = self.api_client.call_api(method="GET", url=url)
        except ValueError as e:
            # an empty history is answered 204, which the shared api_client
            # treats as an error for GET requests
            if e.args and e.args[0] == "HttpStatusCode: 204":
                return []
            raise
        return [
            QueryBuilderMessage.from_dict(item)
            for item in (response.json() or [])
        ]

    def delete_query_builder_gpt_history(
        self, session_id: str
    ) -> bool:
        """
        Args:
            session_id (str):

        Returns:
            bool
        """
        url = f"{self.base_url}/sessions/{session_id}/gpt"
        response = self.api_client.call_api(method="DELETE", url=url)
        return response.status_code == NO_CONTENT

    def process_query_builder_gpt_request(
        self, data: QueryBuilderPrompt, session_id: str
    ) -> List[QueryBuilderMessage]:
        url = f"{self.base_url}/sessions/{session_id}/gpt"
        response = self.api_client.call_api(
            method="POST", url=url, json=asdict(data)
        )
        return [
            QueryBuilderMessage.from_dict(item)
            for item in (response.json() or [])
        ]


def create_new_audit_session(data: SessionRequest) -> SessionResponse:
    return QueryEditorAPI().create_new_audit_session(data=data)


def heath_check_to_ensure_audit_session_is_kept_alive(
    session_id: str,
) -> bool:
    return QueryEditorAPI().heath_check_to_ensure_audit_session_is_kept_alive(
        session_id=session_id
    )


def delete_audit_session_with_specific_id(session_id: str) -> bool:
    return QueryEditorAPI().delete_audit_session_with_specific_id(
        session_id=session_id
    )


def get_query_editor_session_logs(
    session_id: str,
) -> bytes:
    return QueryEditorAPI().get_query_editor_session_logs(
        session_id=session_id
    )


def scan_the_audit_session_sources(
    session_id: str,
) -> AsyncRequestResponse:
    return QueryEditorAPI().scan_the_audit_session_sources(
        session_id=session_id
    )


def create_or_override_query(
    data: CreateQueryRequest, session_id: str
) -> AsyncRequestResponse:
    return QueryEditorAPI().create_or_override_query(
        data=data, session_id=session_id
    )


def get_audit_session_sources(session_id: str) -> List[QueriesTree]:
    return QueryEditorAPI().get_audit_session_sources(session_id=session_id)


def get_create_query_layout(session_id: str) -> dict:
    return QueryEditorAPI().get_create_query_layout(session_id=session_id)


def get_results_table_layout(session_id: str) -> dict:
    return QueryEditorAPI().get_results_table_layout(session_id=session_id)


def get_audit_session_source_file(session_id: str, file_path: str) -> str:
    return QueryEditorAPI().get_audit_session_source_file(
        session_id=session_id, file_path=file_path
    )


def get_edit_query_layout(session_id: str, query: dict) -> dict:
    return QueryEditorAPI().get_edit_query_layout(
        session_id=session_id, query=query
    )


def get_query_editor_queries(
    session_id: str,
    level: str = None,
    ids: List[str] = None,
    filters: List[str] = None,
) -> List[QueriesTree]:
    return QueryEditorAPI().get_query_editor_queries(
        session_id=session_id, level=level, ids=ids, filters=filters
    )


def get_data_of_a_specified_query(
    session_id: str,
    editor_query_id: str,
    include_metadata: bool = False,
    include_source: bool = False,
) -> QueryResponse:
    return QueryEditorAPI().get_data_of_a_specified_query(
        session_id=session_id,
        editor_query_id=editor_query_id,
        include_metadata=include_metadata,
        include_source=include_source,
    )


def delete_a_specified_custom_or_overridden_query(
    session_id: str, editor_query_id: str
) -> AsyncRequestResponse:
    return QueryEditorAPI().delete_a_specified_custom_or_overridden_query(
        session_id=session_id, editor_query_id=editor_query_id
    )


def update_specified_query_metadata(
    severity: str,
    session_id: str,
    editor_query_id: str,
    cwe: int = None,
    executable: bool = None,
    description: int = None,
) -> AsyncRequestResponse:
    return QueryEditorAPI().update_specified_query_metadata(
        severity=severity,
        session_id=session_id,
        editor_query_id=editor_query_id,
        cwe=cwe,
        executable=executable,
        description=description,
    )


def update_multiple_query_sources(
    data: List[AuditQuery], session_id: str
) -> AsyncRequestResponse:
    return QueryEditorAPI().update_multiple_query_sources(
        data=data, session_id=session_id
    )


def validate_the_queries_provided(
    data: List[AuditQuery], session_id: str
) -> AsyncRequestResponse:
    return QueryEditorAPI().validate_the_queries_provided(
        data=data, session_id=session_id
    )


def execute_the_queries_on_the_audit_session_scanned_project(
    data: List[AuditQuery], session_id: str
) -> AsyncRequestResponse:
    return (
        QueryEditorAPI()
        .execute_the_queries_on_the_audit_session_scanned_project(
            data=data, session_id=session_id
        )
    )


def check_the_status_of_a_specified_request(
    session_id: str,
    request_id: str,
) -> RequestStatus:
    return QueryEditorAPI().check_the_status_of_a_specified_request(
        session_id=session_id, request_id=request_id
    )


def cancel_the_specified_request_execution(
    session_id: str,
    request_id: str,
) -> bool:
    return QueryEditorAPI().cancel_the_specified_request_execution(
        session_id=session_id, request_id=request_id
    )


def get_all_results_data_summary_tree_for_all_the_session_runs(
    session_id: str,
    run_id: str = None,
    hide_empty: bool = False,
) -> List[ResultsSummaryTree]:
    return QueryEditorAPI().get_all_results_data_summary_tree_for_all_the_session_runs(
        session_id=session_id, run_id=run_id, hide_empty=hide_empty
    )


def get_all_vulnerabilities_related_to_a_given_result(
    session_id: str,
    result_id: str,
    page_size: int = 1000,
    current_page: int = 1,
) -> ResultsResponse:
    return QueryEditorAPI().get_all_vulnerabilities_related_to_a_given_result(
        session_id=session_id,
        result_id=result_id,
        page_size=page_size,
        current_page=current_page,
    )


def get_specified_vulnerability_data_such_as_attack_vector(
    session_id: str, result_id: str, vulnerability_id: str
) -> ResultResponse:
    return QueryEditorAPI().get_specified_vulnerability_data_such_as_attack_vector(
        session_id=session_id,
        result_id=result_id,
        vulnerability_id=vulnerability_id,
    )


def get_specified_result_debug_messages(
    session_id: str,
    result_id: str,
    page_size: int = 1000,
    current_page: int = 1,
) -> DebugMessageResponse:
    return QueryEditorAPI().get_specified_result_debug_messages(
        session_id=session_id,
        result_id=result_id,
        page_size=page_size,
        current_page=current_page,
    )


def get_query_builder_history(
    session_id: str,
) -> List[QueryBuilderMessage]:
    return QueryEditorAPI().get_query_builder_history(session_id=session_id)


def delete_query_builder_gpt_history(session_id: str) -> bool:
    return QueryEditorAPI().delete_query_builder_gpt_history(
        session_id=session_id
    )


def process_query_builder_gpt_request(
    data: QueryBuilderPrompt, session_id: str
) -> List[QueryBuilderMessage]:
    return QueryEditorAPI().process_query_builder_gpt_request(
        data=data, session_id=session_id
    )
