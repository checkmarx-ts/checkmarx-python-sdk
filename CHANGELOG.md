# Changelog
All notable changes to this project will be documented in  this file.

1.9.6 - 2026-12-01
* [Add] CxScaApiSDK.Sca.create_scan_report_export / get_scan_report_export_status / wait_for_scan_report_export / download_scan_report_export / export_scan_report (module-level functions too) -- asynchronous scan report export for standalone SCA via POST /export/requests, polling, then GET /export/requests/{exportId}/download. Supports ScanReportPdf/Json/Xml/Csv plus the SBOM formats (previously only create_sbom_report with the 3 SBOM formats), optional streaming to a file, a poll deadline, and the same exportParameters DTOs as CxOne.ReportAPI.create_sca_scan_report. This is the fix for `get_scan_reports` failing with "504 Endpoint request timed out" on large scans: that synchronous endpoint is cut off by the API gateway after ~29 seconds regardless of client timeout or retries.
* [Fix] CxScaApiSDK.Sca.get_sbom_supported_file_formats requested the relative URL "export/file-formats" without the server base URL, so it could not work; it now uses `{base_url}/export/file-formats`.

1.9.5 - 2026-11-27
* [Change] CxLinkAPI.get_link (GET /api/v1/link/links/{id}) now returns the new CxLink dataclass (id, name, description, private_url, link_url, state, client_type, client_version, client_private_url, created_at) instead of a raw dict, consistent with other typed endpoints. Callers indexing the result as a dict should switch to attribute access. The other link methods are unchanged.
* [Add] DiscoveryAPI.get_orgs_coverage (GET /api/discovery/v2/orgs/coverage) -- repository import coverage per SCM instance and organization (repo counts, imported counts, KPI percentage, onPrem), returned as ScmCoverage/OrgCoverage dataclasses. The route is not in the published Swagger; response shape taken from the Checkmarx One UI's own call.
* [Add] `batch_import_repo(existing_project_names=...)`: pass the already-loaded project names so the full project list is not fetched on every call (e.g. when importing one group at a time).
* [Add] RepoManagerAPI.get_scm_types (GET /api/repos-manager/scm-types) -- the catalog of SCM types (id, name, displayName, scope) the UI takes `typeId` from when registering an SCM with create_oauth_based_scm, returned as the new ScmTypeInfo dataclass. Distinct from get_all_scm_types_v2, which lists the SCM instances registered in the tenant. The route is not in the published Swagger; shape taken from the Checkmarx One UI's own call.
* [Add] RepoManagerAPI.create_oauth_based_scm (POST /api/repos-manager/scms/oauth-based) -- registers an OAuth-based self-hosted SCM instance (e.g. on-prem GitLab behind a Checkmarx Link) from typeId/authCode/instanceName/repoBaseUrl/clientId/clientSecret and returns the new scmId. The route is not in the published Swagger; request/response shape taken from the Checkmarx One UI's own call.
* [Add] RepoManagerAPI.get_all_repos_for_scm_id (GET /api/repos-manager/v2/scms/{scmId}/orgs/{org}/repos) and RepoManagerAPI.repo_import_for_scm_id (POST /api/repos-manager/scms/{scmId}/orgs/{org}/repos) -- address any registered SCM by its id (the origin-based methods only reach the fixed ids 1-4), accept authCode or tokenId, and the import returns a typed RepoImportResult (orgConfigResult, per-repo repoConfigResultList with projectId/status and overriddenSettings) instead of a raw Response. The new import sends no copied browser headers.
* [Add] RepoManagerAPI.get_all_repo_orgs_for_scm_id (GET /api/repos-manager/v2/scms/{scmId}/user/orgs/config) -- lists the organizations of any registered SCM by its scm id; get_all_repo_orgs_for_a_scm_type could only reach the fixed ids 1-4 (and GitHub App), so self-hosted instances (e.g. on-prem GitLab via a Link, registered with create_oauth_based_scm) were unreachable. get_all_repo_orgs_for_a_scm_type now delegates to it.
* [Fix] `batch_import_repo` computed the number of rounds from all repos instead of the repos left after skipping existing projects, issuing empty import rounds.
* [Fix] `batch_import_repo` waited a full `delay_request_timeout` (30s by default) after every import round reached 100% -- even the last one -- and only re-checked job status once per 30s while below 100%. Status polling now starts at 2 seconds and doubles up to `delay_request_timeout`, and the next round starts immediately once status reaches 100%, so a finished import is detected within seconds instead of up to 30. A failed job-status poll (httpx transport error) no longer aborts the whole batch; it is logged and retried on the next interval, still bounded by `max_wait_per_round`.
* [Fix] `batch_import_repo` could treat the previous job's final 100% replay as the new round completing (the job-status stream replays the last finished job's event until the new job reports, as verified live), submitting the next round while the job was still running. New `RepoManagerAPI.get_job_status_details` exposes the full event (percentage, `jobRunning`, `currentPhase` as the new JobStatus dataclass), and the poll loop now trusts a 100% only after this round's job has been observed (percentage below 100 or `jobRunning` true); an unconfirmed 100% is accepted after `settle_timeout` seconds (default 60), so a job that finished before the first poll is not waited on forever.
* [Fix] `logging_level` in the configuration (e.g. `[CxOne] logging_level = DEBUG` or `CXONE_LOGGING_LEVEL`) set the module logger level but nothing was emitted: the SDK root logger's console handler (INFO unless `--cx_debug`) still dropped the DEBUG records. `set_module_logger_level` now lowers the root handler when a module requests a more verbose level, so per-section debug logging works without `--cx_debug` (documented in README Debug Mode).
* [Fix] RepoManagerAPI.get_job_status (GET /api/ssegateway/job-status) raised IndexError when the server-sent-events stream carried no progress event (no running job, or none reported yet). It now reads only `data:` lines, ignores keep-alives and malformed payloads, and returns None when there is no percentage; batch_import_repo keeps polling (still bounded by max_wait_per_round) instead of crashing. It also no longer sends the copied Chrome/Windows browser headers, only accept and Accept-Encoding.
* [Fix] Repo crashed with TypeError on the `imported`, `repoAdmin` and `suggested` keys the server returns for each repo; Repo gains those fields and Repo.from_dict ignores unknown keys. get_all_repos_of_an_org_for_a_scm now delegates to get_all_repos_for_scm_id.
* [Fix] RepoOrg crashed with TypeError on the `defaultRepositorySettings` key the server now returns on each org. RepoOrg gains a typed defaultRepositorySettings (DefaultRepositorySettings of RepoSetting value/allowOverride, plus FusionScanConfig) and RepoOrg.from_dict ignores unknown keys so future server fields cannot break it again.

1.9.4 - 2026-11-25
* [Add] file_format/export_parameters params to ReportAPI.create_sca_scan_report (POST /api/sca/export/requests) -- previously hardcoded to always request ScanReportJson with one fixed ExportParameters shape, now supports all 8 documented fileFormat values (CycloneDxJson/Xml, SpdxJson, RemediatedPackagesJson, ScanReportJson/Xml/Csv/Pdf) with the right exportParameters shape per format (2 new DTOs: ExportParametersSbom, ExportParametersScanReport; RemediatedPackagesJson's shape isn't documented by Checkmarx, so it takes a plain dict). Default behavior when called with just scan_id is unchanged. Live-verified against a real tenant across all 8 formats.
* [Fix] get_sca_scan_report crashing with UnicodeDecodeError on non-JSON export formats (XML/CSV/PDF) -- the download step unconditionally called response.json(); now returns dict for JSON formats and raw bytes otherwise, decided from the download response's actual Content-Type. Reproduced live with ScanReportPdf before fixing.
* [Add] get_sca_export_status (GET /api/sca/export/requests?exportId=) -- standalone, non-blocking status check for an SCA export request, returning the new ScaExportStatus DTO (exportId/exportStatus/fileUrl/errorMessage). Previously this call was only reachable indirectly, buried inside get_sca_scan_report's blocking poll loop; a caller wanting to check status once, or to get fileUrl without waiting, had no way to do that.
* [Add] get_sca_export_file_formats (GET /api/sca/export/file-formats) -- lists the fileFormat values accepted per SCA export route, as the new ScaExportFileFormats DTO (route/fileFormats). Checking this live surfaced a real gap in create_sca_scan_report's own format validation: the live /requests route also accepts "RemediatedPackages" (distinct from "RemediatedPackagesJson"), a 9th value not in the 8 documented ones -- added it to the accepted-formats set, and added a cross-check test asserting every fileFormat this endpoint reports for /requests is one create_sca_scan_report accepts, to catch future drift.
* [Add] download_sca_export (GET /api/sca/export/requests/{exportId}/download) -- standalone download of a completed SCA export, previously only reachable indirectly inside get_sca_scan_report's poll loop. get_sca_scan_report now calls this for its own download step instead of duplicating the logic.
* [Add] ApiClient.call_api optional per-call `timeout` (overrides configuration.timeout), plus a `timeout` param on the large report downloads (ReportAPI.get_scan_report/get_sca_scan_report, CxReporting.retrieve_the_file_of_a_specific_report/get_report, ScansAPI.get_report_by_id), so a very large report no longer requires raising the session-wide timeout.
* [Fix] ApiClient retry — idempotent requests (GET/HEAD/OPTIONS) are now retried with backoff on httpx timeouts and connection errors (previously a single ReadTimeout failed the call). POST/PUT/DELETE are deliberately not retried to avoid duplicate side effects.
* [Fix] Report polling loops could hang forever: ReportAPI.create_scan_report/create_scan_report_v2 never exited on a failed report, and none of the loops had a deadline. They now raise RuntimeError on failure and TimeoutError after `max_wait` seconds (default 3600). ReportAPI.get_sca_scan_report now raises on a Failed export instead of returning the status payload; CxReporting.get_report raises TimeoutError past `max_wait`.
* [Fix] RepoManagerAPI.batch_import_repo — the job-status loop retried RemoteProtocolError with no delay and had no upper bound; it now sleeps between polls and raises TimeoutError after `max_wait_per_round` seconds (default 7200).
* [Breaking] ProjectsAPI.get_all_projects — errors are no longer logged and swallowed (which returned a silently partial project list); they now propagate to the caller.
* [Add] ApiClient.download_to(method, url, path, ...) — streams a response body to a file in chunks instead of holding it in memory (writes `<path>.part`, then renames, so a failed download never leaves a truncated file; refreshes the token on 401; retries GET/HEAD on timeouts/connection errors). New streaming variants of the large downloads: ReportAPI.download_scan_report/download_sca_scan_report, CxReporting.download_report, ScansAPI.download_report_by_id/download_scan_logs, ScaAPI.download_scan_reports. The existing methods that return bytes are unchanged. The SOAP client still buffers responses, since suds parses them in memory.
* [Add] PolicyManagerAPI for the Cx Policy Manager REST API (/api/policy_management_service_uri) — tenant policies (create/get/update/delete, V2/V3 pagination, pin, project assignment), policy violations, per-scan policy evaluation, incidents (including the enhanced V2 view), incident results, and internal data-retention cleanup. 27 endpoints, 22 new DTOs.
* [Add] ApiSecAPI module-level convenience functions for 7 of the 10 Static Scan Reader (/api/apisec/static) endpoints that only had class methods: get_risk_summary_by_origin, get_all_risk_types, get_number_of_sensitive_data_apis, get_number_of_undocumented_apis, get_all_api_scan_metadata, get_risk_detail_by_risk_id, get_api_security_risks_by_scan_id, get_grouped_risk_summary (now exported from CxOne/__init__.py like every other endpoint in the SDK).
* [Add] ApiSecAPI.get_risk_complete — GET /api/apisec/static/api/risks/risk-orchestration/{scan_id}/{risk_id}, a newer endpoint (not in the public API reference) that returns the union of get_api_security_risks_by_scan_id's and get_risk_detail_by_risk_id's fields in one call.
* [Fix] ApiSecAPI.get_api_parameters — was hitting `{base_url}/risks/parameters`, which the server actually routes to GET /risks/{scan_id} with scan_id literally "parameters", 400ing with "Invalid UUID value to scan_id: parameters". Fixed to hit the documented GET /api/parameter/ endpoint (same one get_parameters calls).
* [Fix] ApiSecAPI.get_grouped_risk_summary — the sort query param for this endpoint is `sorting_order` (plain "asc"/"desc"), not `sorting` (the JSON array-of-{column,order} string the sibling get_api_security_risks_by_scan_id endpoint correctly uses). The old `sorting` param name wasn't just ineffective, it 500'd the server with "Internal Server Error" whenever a caller supplied it. Renamed the parameter and confirmed asc/desc now actually reorder the results.
* [Fix] ApiSecAPI Parameter.pii (used by get_api_parameters and get_parameters) — was reading the wire key `pii`, but the server actually sends the PII summary under `piis` (plural). Silently returned an empty list even when the API genuinely had PII fields. Also fixed ApiResponsePii.count's type (comes back as a string, e.g. "1", not an integer).
* [Fix] tests/CxOne/test_apisec_api.py — replaced a hardcoded scan_id/api_id pair that doesn't exist on this tenant (causing 5 of 11 tests to fail outright, independent of the two pre-existing xfail markers) with dynamic discovery of a real completed API Security scan, matching the pattern used elsewhere in the test suite.
* [Document] ApiSecAPI.get_risk_complete — confirmed live, reproduced twice, that this undocumented endpoint returns a 500 Internal Server Error for a valid scan_id/risk_id pair that get_api_security_risks_by_scan_id itself returns successfully. No code change, since there's no documented contract to diagnose against; test_get_risk_complete is a known failure against this tenant until the server side is fixed.

1.9.3 - 2026-11-12
* [Fix] ReportAPI.create_scan_report_v2 (POST /reports/v2, Improved Scan Report) — the hardcoded severities filter silently excluded Critical, the single most severe category. Confirmed live against a real scan: the generated report's own reportFilters.filters showed "excluded": ["Critical"], and totalResults jumped from 117 to 139 (exactly the 22 Critical findings that were missing) once fixed. Every report generated by this method before this fix was silently missing all Critical-severity results.
* [Add] ReportAPI.create_scan_report_v2 optional severities/states/status/sections/report_type/emails/report_filename/timezone params, matching the documented request body — previously these were all hardcoded with no way for callers to override them. report_filename, when omitted, now lets the server apply its own "Cx_ScanReport_{Scan_Date}" default instead of forcing an empty string.
* [Fix] ScansAPI.sca_recalculate (POST /scans/recalculate) — was returning the raw httpx Response instead of a parsed object, and wasn't exported from CxOne/__init__.py. Now returns a Scan (the live response is the same Scan schema as create_scan's), matching the documented response body, and is exported like every other endpoint.
* [Breaking] ScansAPI.sca_recalculate — removed the hardcoded, undocumented `config: [{"type": "sca", "value": {"enableContainersScan": True}}]` that was silently sent on every call; it isn't part of the documented request body. Replaced with an optional `config` param (raw list of dicts, left untyped since it's undocumented) that defaults to not being sent at all.
* [Fix] CxOne.ScaAPI (and anything else passing url_prefix to ApiClient) — Sca.__init__ built base_url straight from configuration.server_base_url, never applying api_client.url_prefix. The combining logic was removed in 63bc292 ([refactor] eliminate is_iam, relative_url, and create_url) back in May 2026 when Sca switched from relative URLs through create_url (which did honor url_prefix) to building absolute f-string URLs itself; url_prefix was left on ApiClient but nothing read it again. CxOne/scaAPI.py's url_prefix="/api/sca" has been silently ineffective ever since, so every CxOne SCA call (including gql_url) hit `https://<tenant>/...` instead of `https://<tenant>/api/sca/...`. Reproduced live: get_all_projects() via CxOne.ScaAPI failed with "400 Request Header Or Cookie Too Large" (misrouted by the tenant's gateway) before the fix, succeeded (18 real projects) after. CxScaApiSDK's own direct usage is unaffected since it never passes url_prefix. **Affected versions: 1.8.2 through 1.9.2** (every release containing 63bc292, confirmed via `git merge-base --is-ancestor` against each version tag) — 1.8.1 and earlier are not affected, since url_prefix was still honored by create_url there. Every CxOne.ScaAPI call in every one of those releases has been silently hitting the wrong URL.
* [Fix] tests/CxOne/test_sca_api.py — all 24 tests were `@pytest.mark.skip`'d with the misdiagnosed reason "400 Request Header Too Large - SCA API nginx header buffer limitation"; that 400 was actually the url_prefix bug above. Removed the skip markers now that it's fixed: 23 pass live. The 24th (test_get_one_vulnerability) uncovered a real, separate, pre-existing bug -- get_one_vulnerability's GraphQL query requests a `vulnerabilityFixResolutionText` field that the live schema 400s on ("does not exist on the type `VulnerabilityModel`") -- documented with an accurate skip reason instead of fixed, since it's unrelated to url_prefix.

1.9.2 - 2026-11-03
* [Fix] api_client retry decorator — 500/502/503/504 responses are now actually retried (check_response used to raise before the retry logic could see them), with a backoff before each retry: honors Retry-After when present, otherwise exponential backoff (30s, 60s, 120s, ... capped at 180s / 3 minutes). 429 handling now works the same way. Improves recovery from gateway timeouts such as SCA scan report export 504s.
* [Fix] configUtility env/CLI timeout (and max_try) parsing -- the int() conversion ran, then was immediately overwritten back to the raw string by an unconditional `if`/`else` a few lines later (needed to be `elif`), so e.g. setting cxsca_timeout=120 produced the string '120'. httpx later failed with TypeError: an integer is required (got type str) in socket.settimeout(). Affected every platform's env-var/CLI-arg timeout, though CxOne/config.py happened to mask it with its own redundant `int(config.get("timeout"))` cast. Fixed the shared root cause (env var and CLI arg parsing both now use elif), and added the same defensive int() cast to the 5 platforms that were missing it (CxScaApiSDK, CxRestAPISDK/CxSAST, CxReporting, CxODataApiSDK, CxPortalSoapApiSDK), matching CxOne's existing convention -- this also covers a config.json edge case (a quoted "60" instead of a numeric 60) that the root-cause fix alone doesn't reach. verify/cert/proxy/logging_level/max_retries/rate_limit_* were also audited; all are either already handled correctly or (for max_retries/rate_limit_*) not yet reachable via config outside CxOne, so not currently exposed to this bug.
* [Breaking] Rename CxOne functions whose package-level exports collided in CxOne/__init__.py: dast_get_results (was dastResultsAPI.get_results), create_byor_import_v1 (was byorResultsHandlerAPI.create_byor_import), get_query_editor_queries (was queryEditorAPI.get_all_queries), get_query_editor_session_logs (was queryEditorAPI.get_the_logs_associated_to_the_audit_session)

1.9.1 - 2026-09-02
* [Add] alwaysOverride and group fields to ScanParameter DTO
* [Fix] Log "Start getting all projects" at DEBUG level instead of INFO in get_all_projects
* [Fix] retrieve_ai_triage_results 404 — URL-encode group_id before using it as a path parameter, since SCA group ids can contain reserved characters (e.g. `#`) that get misread as a URL fragment

1.9.0 - 2026-08-14
* [Fix] get_scan_report_status field names — the CxPortal SOAP GetScanReportStatus response has no `Status` field; return the real `IsReady`/`IsFailed` booleans instead
* [Add] Python 3.13 and 3.14 to setup.py classifiers, matching existing python_requires support
* [StepSecurity] Apply security best practices to GitHub Actions workflows
* [Refactor] Split AiTriageAndRemediationAPI into separate AiTriageAPI and AiRemediationAPI modules, with corrected endpoints/DTOs matching the Checkmarx One API reference, and a new get_ai_triage_status SSE endpoint
* [Fix] GET /api/results — handle multiple filter parameter values correctly by joining them into a comma-separated list, as the endpoint expects
* [Add] examples/CxOne/disable_exploitable_path_for_all_projects.py — dry-run-by-default script to disable the SCA "Exploitable Path" setting across every project in a tenant
* [Refactor] Remove legacy head_request/get_request/post_request/put_request/patch_request/delete_request wrappers from ApiClient — all SDK modules now call call_api directly
* [Refactor] examples/CxSAST/sast_high_level_report.py now uses ScansODataAPI.call_api instead of the removed CxODataApiSDK.HttpRequests.get_request

1.8.9 - 2026-06-24
* [Fix] SSL context creation for self-signed CA certificates without BasicConstraints — switched from ssl.create_default_context() to ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT) to avoid VERIFY_X509_STRICT enforcement, matching urllib3's behavior

1.8.8 - 2026-06-15
* [Fix] CxRestAPISDK get_all_scan_results — the /cxrestapi/sast/results endpoint interprets offset as a page number (records skipped = offset * limit), not a record count. Fixed pagination loop to increment offset by 1 per page instead of by the page size, which was causing results to be silently skipped.
* [Add] get_all_scan_results method in CxRestAPISDK ScansAPI — safe pagination helper that correctly walks all pages and deduplicates by path_id
* [Add] examples/CxSAST/dump_all_path_ids.py — example script dumping all path_ids from a scan using get_all_scan_results
* [Add] tests/CxSAST/CxRestAPI/test_sast_results_pagination.py — diagnostic tests for SAST results pagination
* [Add] CxPortalWebService.get_sources_by_scan_id — retrieve per-file source code for specific files in a scan (Portal SOAP GetSourcesByScanID)
* [Add] CxPortalWebService.get_source_by_scan_id — deprecated singular variant; CxSAST 9.x returns "no longer supported"
* [Add] CxPortalWebService.get_file_names_for_path — get file names associated with a result path (Portal SOAP GetFileNamesForPath)
* [Add] tests for get_sources_by_scan_id, get_file_names_for_path, and get_source_by_scan_id
* [Fix] get_branch_project_status — replaced magic number `item["status"]["id"] == 2` with status name extraction via `status.get("value")`; now returns string ("Started"/"InProgress"/"Completed"/"Failed") instead of bool; added docstring with known status values; handles both dict and plain-string status formats
* [Update] test_get_branch_project_status — now creates a real branch from an existing project, polls and displays all intermediate statuses, asserts on status name string
* [Fix] api_client.call_api — strip explicit Content-Type header when files are present so httpx can auto-set multipart/form-data boundary; fixes 400/500 errors on file upload endpoints

1.8.7 - 2026-06-02
* [Add] AiAssetsAPI — AI supply chain asset management (findings, asset types, assets, applications, global inventory results, scan results, risks)
* [Add] AnalyticsAPI — KPI query endpoint
* [Add] ApplicationsOverviewAPI — applications overview / aggregate / count
* [Add] AuditEventProcessorAPI — audit event listing
* [Add] CxLinkAPI — CxOne link/tunnel management (CRUD + recreate)
* [Add] DataRetentionAPI — data retention processes, locked scans, lock/unlock, start/abort
* [Add] FusionDispatcherAPI — correlation dispatcher
* [Add] FusionResultsAPI — correlation results (applications, summary, resources, microservices, risk scores)
* [Add] GlobalInventoryReaderAPI — APIsec global inventory (api changes, inventory, data origin, risks, risk groups/widget/details)
* [Add] KicsMetadataAPI — KICS scan metadata
* [Add] KicsResultsPredicatesAPI — KICS results predicates
* [Add] ListsAPI — enum value lists
* [Add] MicroEnginesAPI — SSCS micro-engines service (13 endpoints)
* [Add] OrganizationalDomainsAPI — organizational domain management
* [Add] RepositoryInsightsAPI — repository insights
* [Add] ResultsOverviewAPI — project results overview
* [Add] RiskManagementAPI — risk management service
* [Add] SastPresetManagerAPI — SAST/IaC preset management (renamed from PresetManagerAPI with sast_ method prefix)
* [Add] SastResultsCompareAPI — SAST scan comparison
* [Add] StaticCorrelatorAPI — APIsec risk correlation
* [Add] ByorResultsHandlerV2API — additional V2 endpoints (imports CRUD, aggregate, summaries, triage)
* [Add] cx-audit endpoints — create query, query source, update by level
* [Add] SAST results endpoints — compare scans, similar results, attack-vector, changelog, status
* [Add] SAST metadata endpoints — DOM persistence, file exclusion configs
* [Add] scan API endpoints — fieldValues, scansBrief, tags, rescan, recalculation
* [Add] project API endpoints — schedules CRUD, tagsByFilters, reassign
* [Add] multipart upload endpoints — start, presigned, complete, abort
* [Add] webhook module-level functions — get by ID, create on project, etc.
* [Add] cxiam endpoints — API keys, group managers, OTP, PIP, token exchange
* [Add] PATCH endpoint for partial application update
* [Add] CxOne REST API List documentation with full endpoint mapping table, swagger YAML files, cross-reference
* [Fix] doubled /api/ path in get_parameters (STATIC_INVENTORY_READER)
* [Fix] broken method/path entries in CxOne REST API list

1.8.6 - 2026-06-01
* [Add] DAST Scans Service REST API (CxOne/dastScanAPI.py) — all 14 endpoints typed end-to-end: tenant overview; create/update/delete/retrieve Environments; list Environments with filter/match/sort/pagination; count Environments by group; run/update/cancel/delete scans; multipart scan upload; list scans; count scans by group; retrieve scan info; download scan log (ZIP)
* [Add] Run public scan endpoint (POST /api/dast/scans/publicScan) for preconfigured Environments
* [Add] DAST Results Service REST API (CxOne/dastResultsAPI.py) — all 4 endpoints typed: retrieve results with filter/sort/pagination; update results (changelog: severity/state/notes); retrieve detailed result info; count results by group
* [Add] ~50 new DTOs under CxOne/dto/ covering DAST Environment, Scan, Result, and ScanConfig trees plus enums for status, state, sort columns, group-by columns, and severity
* [Add] Live integration tests for both services under tests/CxOne/

1.8.5 - 2026-05-29
* [Fix] Detect CxOne by Keycloak OIDC URL shape so refresh_token auth works on single-tenant deployments (<tenant>.cxone.cloud), not just iam.checkmarx.net

1.8.4 - 2026-05-26
* [Fix] CxOne Result DTO key casing (similarityID/firstScanID) and add alternateId
* [Fix] CxOne EffectivePermissionsForResourceResponse DTO key casing (entityID/resourceID)
* [Fix] CxOne Queries DTO id key casing (Id)
* [Fix] CxOne ScanParameter DTO valueType/valueTypeParams key casing
* [Fix] CxOne TaskInfo DTO key casing (Source/Timestamp/Info)
* [Fix] Guard SastResult.from_dict against null changeDetails
* [Fix] Guard BflTree/WebHook/ContributorInsights/QuerySearch/ManagementPermissionReference/ResultsSummary/QueryResponse from_dict against null nested fields
* [Fix] CxRestAPISDK ProjectsAPI url parameter shadowing in set_remote_source_setting_to_git and set_remote_source_setting_to_git_using_ssh (PR #198, thanks @eyals24)
* [Update] Bump python_requires to >=3.9 (httpx>=0.28.1 already required 3.8+; 3.7 is EOL)
* [Update] Align setup.py install_requires floors with requirements.txt (httpx>=0.28.1, suds-community>=1.2.0)
* [Update] Publish workflow uses Python 3.12 (was 3.7.17, no longer available on Ubuntu 24.04 runners)
* [Update] StepSecurity hardening for scan.yml (top-level least-privilege permissions, switch to cx-public-ubuntu-x64 runner)
* [Chore] Ignore *.csv (CxSAST scan report artifacts)
* [Add] Identify the SDK in the User-Agent header (checkmarx-python-sdk/<version>) so CxOne attributes scans to the SDK instead of python-httpx

1.8.3 - 2026-05-12
* [Update] Deprecated version

1.8.2 - 2026-05-12
* [Refactor] migrate requests to httpx
* [Refactor] migrate zeep to suds-community
* [Refactor] refactor DTO class to use @dataclass

1.8.1 - 2026-03-26
* [Fix] batch_import_repo

1.8.0 - 2026-03-25
* [Add] support for github app SCM import

1.7.9 - 2026-03-10
* [Fix] CxODataApiSDK/Utilities.py quote issue

1.7.8 - 2026-02-28
* [Add] ClientRoleMappingsApi tests
* [Add] test_client_role_mappings_api.py::test_post_group_role_mappings_client
* [Add] test_client_role_mappings_api.py::test_delete_group_role_mappings_client

1.7.7 - 2026-02-25
* [Add] IdentityProvidersApi tests
* [Add] RolesApi tests
* [Add] ClientsApi tests

1.7.6 - 2026-02-11
* [Fix] CxOne\KeycloakAPI\test_roles_api.py post_client_role_composites

1.7.5 - 2025-01-12
* [Remove] print response info from call_api
* [Add] test_access_management_api.py::test_retrieve_accessible_resources test_retrieve_groups
* [Add] test_access_management_api.py::test_retrieve_entities
* [Add] test_access_management_api.py::test_check_access
* Merge pull request #182 from yangy-23/master

1.7.4 - 2025-12-11
* [Fix] CxOne repoStoreServiceAPI view_source_code_of_specified_file

1.7.3 - 2025-11-28
* [Add] SCA API get_packages_from_inventory_by_name_and_version

1.7.2 - 2025-11-24
* Lower dependency typing-extensions version from 4.15.0 to 3.6.2

1.7.1 - 2025-11-24
* [Fix] repoManagerAPI construct_repo_request and batch_import_repo missing parameters

1.7.0 - 2025-11-24
* [Update] add parameter delay_request_timeout default 30 seconds to RepoManagerAPI method batch_import_repo
* [Fix] RealmsAdminAPI get_events is broken
* [Fix] RolesByIdApi and RoleMapperApi incorrect URLs

1.6.9 - 2025-11-18
* Fix repoManagerAPI

1.6.8 - 2025-11-17
* Add debug info in repoManagerAPI

1.6.7 - 2025-11-17
* Fix setup.py add new dependency typing-extensions

1.6.6 - 2025-11-17
* this version is yanked

1.6.5 - 2025-11-15
* Fix configuration verify as bool issue

1.6.4 - 2025-11-15
* Fix configuration verify as bool issue

1.6.3 - 2025-11-14
* Fix setup.py

1.6.2 - 2025-11-14
* Fix repoManagerAPI ossfScoreCardScannerEnabled and secretsDetectionScannerEnabled typo issue

1.6.1 - 2025-11-06
* Add the get_warnings_of_a_scan method (SCA) 

1.6.0 - 2025-11-05
* use certifi/cacert.pem to verify ssl if verify is set to True

1.5.9 - 2025-11-04
* Refactor self defined StrEnum

1.5.8 - 2025-11-04
* Refactor self defined StrEnum

1.5.7 - 2025-11-04
* Refactor setup.py

1.5.6 - 2025-11-04
* Fix DTO null rules parsing and field mapping

1.5.5 - 2025-11-04
* lower the supported python version to 3.7

1.5.4 - 2025-11-04
* Refactor using typing.Union instead of operator |
* lower the supported python version to 3.9

1.5.3 - 2025-10-29
* Fix soap config imports

1.5.2 - 2025-10-29
* Fix zeep client infinite loop

1.5.1 - 2025-10-21
* Fix retrieve_import_status

1.5.0 - 2025-09-18
* Add VersionsAPI, WebHookAPI

1.4.9 - 2025-09-18
* Refactor all CxOne dto class to python dataclass

1.4.8 - 2025-09-17
* Fix feature Flag API
* Refactor api_client CustomTLSAdapter

1.4.7 - 2025-09-16
* Fix config f-string issue

1.4.6 - 2025-09-13
* Refactor verify ssl cert, make the name align in sdk

1.4.5 - 2025-09-13
* Fix verify with self-signed certificate

1.4.4 - 2025-09-12
* Fix api_client headers issue

1.4.3 - 2025-09-12
* Fix request session using CustomTLSAdaptor

1.4.2 - 2025-09-12
* Fix CxONe UploadingAPI upload_zip_content_for_scanning

1.4.1 - 2025-09-12
* Fix CxONe UploadingAPI upload_zip_content_for_scanning

1.4.0 - 2025-09-12
* Fix configUtility

1.3.9 - 2025-09-12
* Fix: ssl cert verification now default to True

1.3.8 - 2025-09-12
* Refactor: allow connection to multiple systems at the same time

1.3.7 - 2025-09-03
* Fix bug: 'Response' object has no attribute 'status' when calling define_parameters_in_the_input_list_for_the_current_tenant() function.
  
1.3.6 - 2025-07-01
* Fix get_repo_by_id update_repo_by_id

1.3.5 - 2025-07-01
* Update batch_import_repo construct_repo_request

1.3.4 - 2025-07-01
* Add get_repo_by_id update_repo_by_id
* Update get_a_project_by_id

1.3.3 - 2025-06-27
* Fix batch_import_repo

1.3.2 - 2025-06-27
* Update repoManagerAPI batch_import_repo

1.3.1 - 2025-06-11
* Fix define_data_retention_by_rolling_months

1.3.0 - 2025-06-08
* Refactor repoManagerAPI

1.2.9 - 2025-06-05
* Add ScaAPI get_package_details_by_scan_id_and_package_id

1.2.8 - 2025-05-31
* Fix type |, it is only supported since python 3.10
* Remove get_password_from_keyring
* Refactor dependencies

1.2.7 - 2025-05-28
* Add CxOne API queryEditorAPI sastResultsPredicatesAPI

1.2.6 - 2025-05-08
* Update SCA API is_private_dependency

1.2.5 - 2025-04-30
* Update SCA API get_direct_third_party_packages_by_scan_id get_transitive_third_party_packages_by_scan_id

1.2.4 - 2025-04-18
* Add get_all_projects

1.2.3 - 2025-04-18
* Add repoManagerAPI

1.2.2 - 2025-04-03
* Update utilities/httpRequests.py

1.2.1 - 2025-03-21
*Update SCA API get_vulnerabilities_risks_by_scan_id include cvss4

1.2.0 - 2025-03-17
* use requests Session Object to reuse underlying TCP connection

1.1.9 - 2025-03-13
* Fix CxOne dto Scan

1.1.8 - 2025-03-12
* Add get_scans_by_filters

1.1.7 - 2025-02-18
* Add critical severity support get_statistics_results_by_scan_id version 6.0

1.1.6 - 2025-02-13
* Fix upload big file issue

1.1.5 - 2025-01-24
* Add get_all_roles_for_the_client
* Add create_role_for_the_client
* Add delete_role_by_name
* Add get_role_by_name
* Add update_role_by_id
* Add get_roles_children
* Add add_children_to_a_composite_role
* Add get_all_roles_for_the_realm

1.1.4 - 2025-01-14
* Add vulnerabilityFixResolutionText for SCA API get_vulnerabilities_risks_by_scan_id
* Add SCA API get_one_vulnerability

1.1.3 - 2024-12-15
* Add get_user_id_by_name, delete_user

1.1.2 - 2024-12-14
* Add support environment variables upper case and lower case

1.1.1 - 2024-12-10
* Add import_code_repository
* Add retrieve_import_status

1.1.0 - 2024-12-04
* Fix get_sast_aggregate_results

1.0.9 - 2024-12-03
* Fix Fail to create scan because of the user-agent header

1.0.8 - 2024-12-03
* Fix setup.py dependencies

1.0.7 - 2024-11-24
* Add support for SCA GraphQL APIs

1.0.6 - 2024-11-24
* Add support for SCA GraphQL APIs

1.0.5 - 2024-11-04
* Add support for CxOne Flags API
* Fix header Authorization default to None issue

1.0.4 - 2024-10-16
* Add support for CxOne SCA APIs

1.0.3 - 2024-10-09
* Fix CxOne ProjectsAPI get_last_scan_info

1.0.2 - 2024-09-27
* Fix ConnectionError

1.0.1 - 2024-09-26
* Fix CxOne ScanConfig

1.0.0 - 2024-09-12
* Fix Sarif report rueId use queryName instead of queryId

0.9.9 - 2024-09-12
* Fix CxSAST Odata api proxy issue

0.9.8 - 2024-09-12
* Fix CxOne upload file ssl cert verify issue

0.9.7 - 2024-09-11
* Fix SARIF report
* Fix CxOne project create issue

0.9.6 - 2024-09-03
* Fix type checking

0.9.5 - 2024-08-26
* Fix update_header proxy issue

0.9.4 - 2024-08-26
* Add support for proxy

0.9.3 - 2024-08-26
* CxOne refactor header user-agent

0.9.2 - 2024-08-23
* Add support for CxOne APIs

0.9.1 - 2024-07-17
* Add support for new APIs

0.9.0 - 2024-07-14
* Add support for ProjectsAPI force_scan_on_no_code_changes

0.8.9 - 2024-07-14
* Add support for GeneralAPI get_result_states, create_result_state, update_result_state, delete_result_state

0.8.8 - 2024-06-14
* Update Projects API set_remote_source_setting_to_git

0.8.7 - 2024-04-19
* Fix CxOne ProjectInput.py criticality tag

0.8.6 - 2024-04-18
* Fix CxReporting 415 issue
* Fix SCA APi get_artifact_info

0.8.5 - 2024-02-08
* Add new support for SCA API: create_sbom_report, get_sbom_report_creation_status, get_sbom_supported_file_formats, run_file_analysis, retrieve_analysis_result 
* CxOne API report API, scan configuration API

0.8.4 - 2023-11-28
* Fix CxSAST REST API ProjectsAPI get_project_id_by_project_name_and_team_full_name

0.8.3 - 2023-11-16
* Add SCA MoR endpoints

0.8.2 - 2023-09-21
* Fix SAST Rest API, ScansAPI create_new_scan_with_settings, use API version 4

0.8.1 - 2023-08-11
* Fix get_query_id_by_language_group_and_query_name
* Add get_cx_description_by_query_id

0.8.0 - 2023-08-09
* Add ODATA API get_all_scan_ids_within_a_predefined_time_range_for_all_projects_in_a_team, get_number_of_results_for_a_specific_scan_id_with_result_state

0.7.9 - 2023-08-08
* Add Portal SOAP API get_query_description_by_query_id

0.7.8 - 2023-07-20
* Fix SCA Access Control API
* Add some CxOne API

0.7.7 - 2023-07-13
* Add Portal SOAP API get_pivot_data which is used by Portal Data Analysis

0.7.6 - 2023-05-11
* Fix use of undefined variable

0.7.5 - 2023-05-08
* Fix version issue

0.7.4 - 2023-05-08
* Add CxOne scanConfigurationAPI

0.7.3 - 2023-04-25
* Fix ScansAPI __construct_scan_queue_detail

0.7.2 - 2023-04-13
* Fix AccessControl API get_all_roles

0.7.1 - 2023-04-12
* Add support for get_server_license_data

0.7.0 - 2023-02-26
* Fix AccessControl API get_windows_domain_user_entries_by_search_criteria

0.6.9 - 2023-01-30
* Fix SCA API get_states_associated_with_a_project and get_comments_associated_with_a_project

0.6.8 - 2023-01-10
* Add SCA API get_scan_reports

0.6.7 - 2023-01-09
* Add support for sast xml to sarif

0.6.6 - 2023-01-05
* Fix the get_user_entries_by_search_criteria AccessControl method. 

0.6.5 - 2022-12-10
* Fix --cx_debug command line option issue

0.6.4 - 2022-12-09
* Fix --cx_debug command line option issue

0.6.3 - 2022-12-01
* add Portal SOAP API postpone_scan

0.6.2 - 2022-12-01
* add creation_date field to User class in AccessControl

0.6.1 - 2022-12-01
* Add command line option --cx_debug true to enable debug mode. In debug mode, the process to load configuration and every http request will be printed in console
* Rename CxAST module to CxOne as required by Checkmarx Product Team
* Add Keycloak API dto types

0.6.0 - 2022-10-25
* Fix Portal SOAP API get_query_collection to handle query group without queries

0.5.9 - 2022-10-09
* make change to ScansAPI, method get_last_scan_id_of_a_project

0.5.8 - 2022-09-23
* export AccessControlAPI for sca

0.5.7 - 2022-09-23
* Add Portal SOAP API get_associated_group_list
* Add Portal SOAP API get_projects_display_data

0.5.6 - 2022-09-20
* Refactor code to remove duplicate http request logic

0.5.5 - 2022-06-17
* Fix NoKeyringError when using Keyring with PyInstaller

0.5.4 - 2022-06-17
* Update setup.py

0.5.3 - 2022-06-16
* Add support for using keyring to get password from Windows Credential Manager

0.5.2 - 2022-05-01
* Will not complain about missing config files only if names are non-empty 

0.5.1 - 2022-03-23
* Fix config file issue

0.5.0 - 2022-03-21
* Fix the team_id parameter default to None issue

0.4.9 - 2022-03-20
* Fix CxReporting data transfer object CreateReportDTO and FilterDTO

0.4.8 - 2022-03-20
* Add CxReporting api get_report

0.4.7 - 2022-03-19
* Add get_config_info_from_config_json_file

0.4.6 - 2022-03-18
* Add support for CxReporting API

0.4.5 - 2022-02-28
* Add ODATA API get_results_for_a_specific_scan_id_with_similarity_ids

0.4.4 - 2022-02-09
* Add new dependency in setup.py

0.4.3 - 2022-02-09
* Add method define_data_retention_by_rolling_date, define_data_retention_by_rolling_months for DataRetentionAPI

0.4.2 - 2022-02-08
* fix not did retry_when_unauthorized for sca api

0.4.1 - 2022-01-28
* Add Portal SOAP API get_result_path

0.4.0 - 2022-01-27
* Add Portal Soap API get_results_for_scan

0.3.9 - 2022-01-20
* Add roleMapping and teamMapping support for access control api

0.3.8 - 2022-01-13
* Fix TeamAPI get_team_id_by_team_full_name if using "CxServer\SP\Company"

0.3.7 - 2022-01-04
* Add field PathId, DirectLink for csv report

0.3.5 - 2021-09-30
* Add field LOC for csv report

0.3.3 - 2021-08-19
* Add field origin for csv report

0.3.2 - 2021-08-17
* Fix EnginesAPI register_engine

0.3.0 - 2021-08-12
* Change config.py to be compatible with python 2.7

0.2.9 - 2021-08-09
* Add support for QueriesAPI get_the_full_description_of_the_query
* Update support for OsaAPI  get_osa_scan_libraries
* Add support for ScansAPI get_scan_logs, get_basic_metrics_of_a_scan, 
* get_parsed_files_metrics_of_a_scan, get_failed_queries_metrics_of_a_scan, 
* get_failed_general_queries_metrics_of_a_scan, get_succeeded_general_queries_metrics_of_a_scan
* Add support for ProjectsAPI set_project_queue_setting, update_project_queue_setting

0.2.8 - 2021-05-20
* Add support for CustomTaskAPI get_custom_task_by_name
* Add support for ScansAPI create_new_scan_with_settings
* Add support for Portal SOAP API get_version_number_as_int
* Add support for ScansAPI update_scan_result_labels_fields, get_scan_result_labels_fields

0.2.7 - 2021-05-13
* Add support for the UploadQueries operation (CxAudit SOAP API)

0.2.6 - 2021-05-06
* Fix bug when reponse status code is UNAUTHORIZED

0.2.5 - 2021-04-22
* Add support for Portal SOAP API: import_preset, import_queries, get_import_queries_status
* Add support for Portal SOAP API: export_preset, export_queries, get_query_id_by_language_group_and_query_name
* Modify support for Portal SOAP API create_scan_report

0.2.4 - 2021-03-26
* Fix bug for API POST /sast/results/tickets

0.2.3 - 2021-03-25
* Fix bug for API POST /sast/results/tickets
* Make SCA access control url configurable

0.2.2 - 2021-02-07
* Refactor false positive scan results statistics logic

0.2.1 - 2021-01-25
* Fix config max_try issue
* Add 3 new REST API for scan results
* Add 1 portal soap api get_query_collection

0.2.0 - 2021-01-21
* Fix forbidden issue for access control

0.1.9 - 2021-01-20
* Fix missing section CxSCA if not provided
* Add support for report folder in config

0.1.8 - 2021-01-20
* Add support for CxSCA API
* Add example scripts, cxsca_scan.py

0.1.6 - 2021-01-06
* Add configuration API
* Refactor Projects API get_all_project_details, get_project_details_by_id to use API v2, add custom fields into project detail

0.1.5 - 2020-12-02
* Add get_path_comments_history for portal soap api
* Add TeamName, TeamId for get_results_and_write_to_csv_file

0.1.4 - 2020-11-27
* Fix portal soap api with retry_when_unauthorized, when have invalid token
* Refactor OData API

0.1.2 - 2020-11-15
* Change get_results_and_write_to_csv_file to use only last scan of a project, instead of iterate through every scan

0.1.1 - 2020-11-15
* Add a few support for OData API

0.0.8 - 2020-08-31
* Add support for get configuration information from environment variables and command line arguments
* Add Portal SOAP APIs: create_new_preset, delete_preset, delete_project, delete_projects, get_preset_list, get_server_license_data, get_server_license_summary

0.0.7 - 2020-08-06
* Add SAST REST API for Get Short Vulnerability Description for a Scan Result

0.0.6 - 2020-07-15
* Fix OSA API URL optional itemsPerPage bug

0.0.5 - 2020-06-25
* Fix OSA API URL optional parameters bug

0.0.4 - 2020-05-22
* Add a verify CA certificate option for each HTTP request, default to False

0.0.3 - 2020-03-12
* Fix bugs for optional parameters used in URL

* 0.0.2 - 2020-03-10
* Refactor code to change URL related variables from class variable to local variable to fix some bugs

0.0.1 - 2020-03-05
* First release
