from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"D:\2024-se-49")
SCAN_DIR = ROOT / ".codex-security-scan" / "d709131d-8bbb-4a62-9b00-9ae024a50085"
ARTIFACTS = SCAN_DIR / "artifacts"
COVERAGE_DIR = ARTIFACTS / "03_coverage"
SCAN_ID = "d709131d-8bbb-4a62-9b00-9ae024a50085"
TARGET_ID = "target_sha256_a0b53b0553f25ab6f23647e2313b627808dff8b408860f6d0b886f82762231af"


def rpath(path: str) -> str:
    return path.replace("\\", "/")


def snippet(path: str, start: int, end: int | None = None) -> str:
    end = start if end is None else end
    lines = (ROOT / Path(path)).read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(lines[start - 1 : end])


def loc(path: str, start: int, end: int | None = None, role: str | None = None) -> dict:
    item = {"path": rpath(path), "startLine": start}
    if end is not None and end != start:
        item["endLine"] = end
    if role:
        item["role"] = role
    return item


def ev(
    eid: str,
    label: str,
    path: str,
    start: int,
    end: int | None,
    language: str,
    explanation: str,
) -> dict:
    item = {
        "id": eid,
        "label": label,
        "path": rpath(path),
        "startLine": start,
        "language": language,
        "code": snippet(path, start, end),
        "explanation": explanation,
    }
    if end is not None and end != start:
        item["endLine"] = end
    return item


def finding(
    rule_id: str,
    anchor: str,
    instance: str,
    title: str,
    summary: str,
    severity: str,
    severity_rationale: str,
    severity_change: str,
    confidence: str,
    confidence_rationale: str,
    category: str,
    cwe: list[str],
    locations: list[dict],
    evidence: list[dict],
    root_cause: str,
    root_refs: list[str],
    validation: dict,
    attack_path: dict,
    remediation: str,
    tests: list[str],
    controls: list[str],
    candidate_ids: list[str],
) -> dict:
    return {
        "ruleId": rule_id,
        "identity": {"anchor": anchor, "instance": instance},
        "title": title,
        "summary": summary,
        "severity": {
            "level": severity,
            "rationale": severity_rationale,
            "changeConditions": severity_change,
        },
        "confidence": {"level": confidence, "rationale": confidence_rationale},
        "taxonomy": {"category": category, "cwe": cwe},
        "locations": locations,
        "codeEvidence": evidence,
        "rootCause": {"summary": root_cause, "evidenceRefs": root_refs},
        "validation": validation,
        "attackPath": attack_path,
        "remediation": remediation,
        "remediationTests": tests,
        "preventiveControls": controls,
        "provenance": {"source": "codex_security_repository_scan"},
        "extensions": {"candidateIds": candidate_ids},
    }


def authz_validation(summary: str, refs: list[str], counter: list[str] | None = None) -> dict:
    item = {"method": "static source trace", "summary": summary, "evidenceRefs": refs}
    if counter:
        item["counterEvidence"] = counter
    return item


def attack(
    summary: str,
    flow: str,
    source: str,
    sink: str,
    outcome: str,
    attacker: str,
    entrypoint: str,
    refs: list[str],
    preconditions: list[str] | None = None,
) -> dict:
    reachability = {
        "summary": summary,
        "attacker": attacker,
        "entrypoint": entrypoint,
        "outcome": outcome,
    }
    if preconditions:
        reachability["preconditions"] = preconditions
    return {
        "summary": summary,
        "dataflow": {
            "summary": flow,
            "source": source,
            "sink": sink,
            "outcome": outcome,
        },
        "reachability": reachability,
        "evidenceRefs": refs,
    }


def build_findings() -> list[dict]:
    common_auth_tests = [
        "Add negative tests where request state claims a different user or privileged role than the authenticated principal.",
        "Add positive tests for allowed self, manager, or admin access using an authoritative identity source.",
    ]
    common_auth_controls = [
        "Centralize authentication and object-level authorization before agent tool routing.",
        "Pass an immutable authenticated subject object into sensitive HR tools instead of raw client fields.",
    ]

    return [
        finding(
            "authz.client-supplied-identity",
            "agent-workflow-client-identity",
            "salary-query",
            "Client-controlled identity exposes other employees salary data",
            "The Streamlit chat UI lets the caller choose `user_role` and `user_id`; `run_agent()` stores those values as trusted state and salary authorization compares them directly to `target_user_id`. A caller can spoof `manager` or `admin` and receive salary fields for another employee.",
            "medium",
            "The impact is disclosure of salary, deductions, and net pay through a directly reachable agent path. Severity is held to medium because the repository currently uses mock HR data and local Streamlit deployment, but the same control would protect real salary data if connected.",
            "Severity would rise if the workflow were connected to production payroll data or exposed to untrusted users; it would fall if a server-side authenticated principal replaced client-provided identity before tool routing.",
            "high",
            "Static source tracing reaches the salary sink, and a bundled-Python PoC showed spoofed `manager` and `admin` calls returning the target employee net salary while a normal employee self-scope check rejected the same target.",
            "Authorization bypass / IDOR",
            ["CWE-862", "CWE-639"],
            [
                loc("agent_workflow/frontend/chat_app.py", 91, 92, "source"),
                loc("agent_workflow/backend/agent/workflow.py", 174, 185, "state_binding"),
                loc("agent_workflow/backend/agent/workflow.py", 19, 37, "root_control"),
                loc("agent_workflow/backend/agent/tool_router.py", 112, 118, "router"),
                loc("agent_workflow/backend/agent/tools.py", 206, 218, "root_control"),
                loc("agent_workflow/backend/agent/tools.py", 127, 155, "sink"),
            ],
            [
                ev("sidebar-identity", "Caller chooses role and user id", "agent_workflow/frontend/chat_app.py", 91, 92, "python", "The Streamlit sidebar exposes both role and user identifier as caller-controlled input."),
                ev("agent-state", "Agent trusts supplied identity", "agent_workflow/backend/agent/workflow.py", 174, 185, "python", "`run_agent()` stores the caller-supplied `user_id` and `user_role` directly in agent state."),
                ev("role-check", "Permission check only validates supplied role", "agent_workflow/backend/agent/workflow.py", 19, 37, "python", "The workflow checks only whether the supplied role is allowed for the intent."),
                ev("salary-router", "Router forwards trusted-looking state", "agent_workflow/backend/agent/tool_router.py", 112, 118, "python", "The salary tool receives role, caller id, target id, and month from mutable state and slots."),
                ev("salary-access", "Salary authorization trusts caller fields", "agent_workflow/backend/agent/tools.py", 206, 218, "python", "The salary guard grants manager/admin access based on supplied role and supplied manager id."),
                ev("salary-return", "Salary sink returns sensitive fields", "agent_workflow/backend/agent/tools.py", 127, 155, "python", "When access is allowed the tool returns salary, deductions, and net salary for the requested employee."),
            ],
            "Salary access must be evaluated against a server-authenticated employee and role. This path creates the authorization subject from user-editable Streamlit fields, and the salary tool treats those fields as authoritative.",
            ["sidebar-identity", "agent-state", "role-check", "salary-access"],
            {
                "method": "static source trace plus runtime PoC with bundled Python",
                "summary": "The trace follows sidebar input into `run_agent()`, through the role-only permission check, into `query_salary_tool()`. The PoC confirmed `employee` querying `E202608` was denied, while spoofed `manager` user `M001` and spoofed `admin` returned `net_salary: 9280` for `E202608`.",
                "evidenceRefs": ["sidebar-identity", "agent-state", "salary-router", "salary-access", "salary-return"],
                "evidence": [
                    "Bundled Python imported `backend.agent.workflow.run_agent` and executed salary queries for employee, spoofed manager, and spoofed admin callers.",
                    "The same target employee salary was denied to a normal employee and returned to spoofed manager/admin callers.",
                ],
                "counterEvidence": [
                    "The `hr` role is explicitly denied for personal salary lookups, but that does not protect client-controlled `manager` and `admin` roles.",
                    "The current salary records are mock data, so production impact depends on whether this path is connected to real payroll data.",
                ],
            },
            attack(
                "An interactive user opens the Streamlit chat, selects or submits a privileged role/user id, asks for another employee salary, and receives the salary slip in the agent response.",
                "Streamlit sidebar `user_role`/`user_id` -> `run_agent()` state -> `check_permission()` -> `tool_router.route_tool()` -> `_check_salary_access()` -> `MOCK_SALARY_SLIPS` response.",
                "caller-controlled role, user id, and target employee id",
                "salary slip fields returned by `query_salary_tool()`",
                "cross-employee salary disclosure",
                "any user who can access the Streamlit chat workflow",
                "agent workflow chat sidebar and prompt",
                ["sidebar-identity", "agent-state", "salary-router", "salary-return"],
                ["The agent workflow is reachable", "The attacker can choose or submit role/user id values"],
            ),
            "Bind every agent request to a server-authenticated principal, derive role and employee id from that principal, and make salary checks compare the authenticated subject to the target employee or an authoritative manager/team relationship. Remove role/user selectors from production flows or keep them behind an explicit demo-only flag.",
            common_auth_tests,
            common_auth_controls,
            ["CS-AW-001", "FE-FRONTEND-AUTH-001"],
        ),
        finding(
            "authz.client-supplied-identity",
            "agent-workflow-client-identity",
            "leave-balance",
            "Client-controlled user id discloses another employees leave balance",
            "The leave-balance path uses the caller-controlled `user_id` from Streamlit state as the lookup key for `MOCK_LEAVE_BALANCE`. There is no object-level check that the requested balance belongs to the authenticated employee or an allowed subordinate.",
            "low",
            "The concrete consequence in this repository is disclosure of mock annual and sick-leave balances, which is lower impact than salary disclosure. The same missing object check would become more serious if the tool were wired to real HR leave balances.",
            "Severity would rise if the leave-balance tool queried real employee data or was reachable from a public deployment; it would fall if the app remains a local-only demo with no sensitive records.",
            "high",
            "The dataflow is direct in source: sidebar `user_id` becomes agent state, the router passes it to `query_leave_balance_tool()`, and the tool returns the balance for that key.",
            "Authorization bypass / IDOR",
            ["CWE-862", "CWE-639"],
            [
                loc("agent_workflow/frontend/chat_app.py", 92, None, "source"),
                loc("agent_workflow/backend/agent/workflow.py", 174, 185, "state_binding"),
                loc("agent_workflow/backend/agent/tool_router.py", 106, 107, "router"),
                loc("agent_workflow/backend/agent/tools.py", 93, 95, "sink"),
            ],
            [
                ev("sidebar-user", "Caller controls user id", "agent_workflow/frontend/chat_app.py", 91, 92, "python", "The UI lets the caller edit the user identifier used by agent tools."),
                ev("agent-state", "Agent stores supplied user id", "agent_workflow/backend/agent/workflow.py", 174, 185, "python", "`run_agent()` copies the supplied `user_id` into state."),
                ev("leave-router", "Router passes state user id", "agent_workflow/backend/agent/tool_router.py", 106, 107, "python", "The leave-balance handler is invoked with `tool_args.user_id` or the state `user_id` fallback."),
                ev("leave-balance-sink", "Leave balance lookup uses supplied key", "agent_workflow/backend/agent/tools.py", 93, 95, "python", "The tool indexes leave balance data by the supplied user id and returns the result."),
            ],
            "Leave-balance access should be self-or-authorized-subject access. The implementation has no authenticated subject and uses the client-provided `user_id` as both request subject and lookup object.",
            ["sidebar-user", "agent-state", "leave-router", "leave-balance-sink"],
            authz_validation(
                "The reviewed path shows `user_id` entering from Streamlit, being stored in agent state, and being used as the leave-balance dictionary key without a self/subordinate/admin check.",
                ["sidebar-user", "agent-state", "leave-router", "leave-balance-sink"],
                ["The current sink is mock data; no real HR leave database is present in this repository."],
            ),
            attack(
                "A caller changes the sidebar user id to another employee id and asks for leave balance. The router sends that id to the balance tool and the response contains the selected employee balance.",
                "Streamlit `user_id` -> `run_agent()` state -> leave-balance router branch -> `MOCK_LEAVE_BALANCE.get(user_id)` -> agent response.",
                "caller-controlled user id",
                "leave balance response",
                "cross-user leave and sick-day disclosure",
                "any user who can access the agent workflow UI",
                "agent workflow chat sidebar",
                ["sidebar-user", "leave-router", "leave-balance-sink"],
            ),
            "Use an authenticated principal as the only subject source, and have leave-balance tools enforce self, manager-subordinate, or administrator policy before looking up a target employee. Do not accept a raw `user_id` from client state for sensitive HR lookup.",
            ["Add a test proving an employee cannot request a different employee leave balance by changing `user_id` in request state."],
            common_auth_controls,
            ["CS-AW-002"],
        ),
        finding(
            "authz.client-supplied-identity",
            "agent-workflow-client-identity",
            "leave-request-create",
            "Client-controlled user id can create leave requests for another employee",
            "The leave-application path creates a `pending_approval` request using `state.user_id`, which originates from the Streamlit sidebar. Required-slot validation checks dates and days, but no control binds the request subject to an authenticated employee.",
            "low",
            "The repository implementation returns a mock request object rather than persisting to a real approval backend, so current impact is limited. If connected to real workflow state, this becomes an integrity issue for attendance and approval records.",
            "Severity would rise if leave requests are persisted or submitted to approvers; it would fall if this code remains a non-production demonstration with no state-changing backend.",
            "high",
            "The static path is direct: caller-controlled `user_id` is copied into state and then emitted as the `user_id` on the created leave request.",
            "Authorization bypass / IDOR",
            ["CWE-862", "CWE-639"],
            [
                loc("agent_workflow/frontend/chat_app.py", 92, None, "source"),
                loc("agent_workflow/backend/agent/workflow.py", 174, 185, "state_binding"),
                loc("agent_workflow/backend/agent/tool_router.py", 108, 109, "router"),
                loc("agent_workflow/backend/agent/tools.py", 98, 109, "sink"),
            ],
            [
                ev("sidebar-user", "Caller controls user id", "agent_workflow/frontend/chat_app.py", 91, 92, "python", "The request subject is editable in the UI."),
                ev("agent-state", "Agent state stores supplied user id", "agent_workflow/backend/agent/workflow.py", 174, 185, "python", "`run_agent()` copies the supplied `user_id` into state."),
                ev("leave-create-router", "Router forwards full state", "agent_workflow/backend/agent/tool_router.py", 108, 109, "python", "The leave-creation handler receives the entire agent state."),
                ev("leave-create-sink", "Created request uses state user id", "agent_workflow/backend/agent/tools.py", 98, 109, "python", "The request object is created with `user_id` from state and status `pending_approval`."),
            ],
            "Leave requests should be created only for the authenticated employee or an explicitly authorized target. This path uses a client-editable field as that subject and validates only that business slots exist.",
            ["sidebar-user", "agent-state", "leave-create-sink"],
            authz_validation(
                "The reviewed path shows the caller-controlled user id stored in state and copied into the returned leave request object. No code checks that the caller is allowed to create a request for that id.",
                ["agent-state", "leave-create-router", "leave-create-sink"],
                ["The current request object is mock output and is not persisted in the reviewed code."],
            ),
            attack(
                "A caller changes the sidebar user id to a target employee, provides a complete leave request in chat, and the tool returns a `pending_approval` request for that target id.",
                "Streamlit `user_id` and leave slots -> `run_agent()` state -> `create_leave_request_tool(state)` -> request object with supplied `user_id`.",
                "caller-controlled user id and leave request slots",
                "created leave request object",
                "request creation under another employee id",
                "any user who can access the agent workflow UI",
                "agent workflow leave-application prompt",
                ["sidebar-user", "leave-create-router", "leave-create-sink"],
                ["The caller can edit `user_id`", "The prompt includes required leave slots"],
            ),
            "Derive the leave-request subject from an authenticated principal. If delegated creation is needed, add server-side policy for allowed delegates and log the acting principal separately from the target employee.",
            ["Add a negative test where an employee tries to create a leave request with another employee id in client state."],
            ["Separate acting principal from target subject in agent state.", "Require policy checks before all state-changing HR tools."],
            ["CS-AW-003"],
        ),
        finding(
            "deployment.unauthenticated-streamlit",
            "deployment-streamlit-public-hr-app",
            "port-8501",
            "Production deploy exposes unauthenticated Streamlit HR app on port 8501",
            "The Docker and GitLab deploy paths bind Streamlit to `0.0.0.0`, publish host port `8501`, and advertise `http://$DEPLOY_HOST:8501` as the production URL. The app itself relies on demo role switching and session state rather than a server-enforced authentication boundary.",
            "medium",
            "A network-reachable HR app with demo role switching exposes the authorization weaknesses found in the app and agent surfaces. Severity is medium because current data is mock/demo data, but the deployment is explicitly labeled production and would expose real HR workflows if connected.",
            "Severity would rise if `DEPLOY_HOST:8501` is Internet-accessible or connected to real HR backends; it would fall if the port is restricted to a private development network and real authentication is added before any sensitive integration.",
            "high",
            "Static deployment evidence shows `0.0.0.0`, `8501:8501`, and a production URL; frontend state evidence shows role switching is client-side/demo based.",
            "Missing authentication / public exposure",
            ["CWE-306", "CWE-862"],
            [
                loc("Dockerfile", 19, None, "binding"),
                loc("docker-compose.yml", 10, 11, "network_exposure"),
                loc(".gitlab-ci.yml", 90, 94, "deployment"),
                loc("frontend/pages/1_Login.py", 46, 48, "client_role_switch"),
                loc("frontend/pages/1_Login.py", 70, 83, "client_role_switch"),
                loc("frontend/src/state.py", 35, 38, "client_role_switch"),
            ],
            [
                ev("docker-bind", "Streamlit listens on all interfaces", "Dockerfile", 19, None, "dockerfile", "The container command binds Streamlit to `0.0.0.0` on port `8501`."),
                ev("compose-port", "Compose publishes host port", "docker-compose.yml", 10, 11, "yaml", "The compose service publishes container port `8501` on the host."),
                ev("ci-run-port", "CI deploy publishes production port", ".gitlab-ci.yml", 85, 94, "yaml", "The deploy job runs the container with `-p 8501:8501` and advertises the production URL on that port."),
                ev("login-role-button", "Login page switches role from UI", "frontend/pages/1_Login.py", 46, 48, "python", "The page exposes role-switching buttons."),
                ev("session-role", "Role switch writes session state", "frontend/src/state.py", 35, 38, "python", "`switch_role()` directly replaces the session role and user with demo data."),
            ],
            "Production HR workflows should be exposed only behind an authenticated, authorized boundary. This deployment publishes the Streamlit service directly and the app implements role changes with client/session state intended for demos.",
            ["docker-bind", "compose-port", "ci-run-port", "session-role"],
            {
                "method": "static deployment and frontend control review",
                "summary": "Dockerfile, compose, and GitLab deployment settings show the app exposed on host port `8501`. The frontend login/session code shows role selection is not a server-side authentication control.",
                "evidenceRefs": ["docker-bind", "compose-port", "ci-run-port", "login-role-button", "session-role"],
                "counterEvidence": ["The current dataset is mock/demo data and no external network reachability test was performed from this sandbox."],
            },
            attack(
                "A network user reaches `http://DEPLOY_HOST:8501`, uses the app demo role controls, and accesses HR dashboard or agent workflows without an enforced identity provider or reverse-proxy auth.",
                "Docker/compose/CI port publish -> Streamlit app -> client-side role/session state -> HR pages and agent workflow.",
                "network request to the published Streamlit port",
                "HR application pages and agent tools",
                "unauthenticated access to the HR demo surface",
                "network user who can reach the deployment host",
                "published Streamlit port `8501`",
                ["docker-bind", "compose-port", "ci-run-port"],
            ),
            "Place the Streamlit app behind an authenticated reverse proxy, VPN, or allowlisted internal network; terminate TLS; remove direct `8501:8501` publication for production; and enforce login/role authorization server-side before rendering HR pages or invoking agent tools.",
            ["Add CI policy checks that fail if production compose/CI publishes Streamlit directly without an auth proxy.", "Add an integration test proving unauthenticated sessions cannot access HR pages."],
            ["Separate demo role switching from production builds with an explicit environment flag.", "Document a production deployment pattern with TLS and authentication."],
            ["FR-CICD-003"],
        ),
        finding(
            "ci.remote-shell-injection",
            "gitlab-ci-remote-ssh-deploy",
            "unquoted-vars",
            "Unquoted CI variables are interpolated into the remote deploy shell",
            "The deploy jobs build a double-quoted `ssh` command and interpolate registry, image, and deployment variables inside the remote shell script without argv-level quoting. If an attacker can influence one of those variables in a protected deployment context, shell metacharacters can execute on the deployment host as `DEPLOY_USER`.",
            "medium",
            "Successful exploitation can execute commands on the deployment host, but likelihood is limited by the job being manual and scoped to the `main` branch and by the need to influence protected CI variables or image values.",
            "Severity would rise if untrusted maintainers can run protected deploy pipelines or set deployment variables; it would fall if all interpolated variables are protected immutable values and the remote command is rewritten with robust quoting.",
            "medium",
            "The shell dataflow is clear in CI YAML, but exploitability depends on GitLab variable protection and who can trigger or modify deploy inputs in the real project.",
            "CI/CD command injection",
            ["CWE-78"],
            [loc(".gitlab-ci.yml", 85, 90, "sink"), loc("ci_docker/.gitlab-ci.yml", 69, 74, "sink")],
            [
                ev("deploy-ssh", "Main deploy interpolates variables in remote shell", ".gitlab-ci.yml", 85, 90, "yaml", "The SSH command sends a remote shell string containing unquoted CI variables."),
                ev("ci-docker-deploy-ssh", "ci_docker deploy repeats the same pattern", "ci_docker/.gitlab-ci.yml", 69, 74, "yaml", "The duplicate CI configuration has the same remote shell interpolation pattern."),
            ],
            "CI variables should cross the SSH boundary as quoted data or as environment values consumed by a fixed script. This job splices variable text into a remote shell command, so shell syntax in a variable can change the command stream.",
            ["deploy-ssh", "ci-docker-deploy-ssh"],
            authz_validation(
                "Both deploy jobs pass unquoted variables such as `CI_REGISTRY`, `CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD`, and `IMAGE_LATEST` into a remote shell string. `ssh-keyscan` and branch/manual rules do not quote or sanitize those values.",
                ["deploy-ssh", "ci-docker-deploy-ssh"],
                ["The job is manual and gated to `main`, reducing but not removing risk when variable control or deploy permission is delegated."],
            ),
            attack(
                "An attacker who can affect a deploy variable or image reference introduces shell metacharacters. The runner expands the variable into the remote command string, and the remote shell executes the injected command on the deployment host.",
                "GitLab CI variable -> YAML block scalar -> local `ssh` command -> remote shell -> `docker login/pull/run` command stream.",
                "CI/CD variables and image values",
                "remote shell running as `DEPLOY_USER`",
                "command execution on the deployment host",
                "project user or CI operator with deploy-variable influence",
                "manual GitLab deploy job on `main`",
                ["deploy-ssh", "ci-docker-deploy-ssh"],
                ["Variable or image value influence", "Ability to run the deploy job"],
            ),
            "Move deployment logic into a checked-in remote script with `set -euo pipefail` and pass values as quoted environment variables, or use SSH argument passing with strict single-quote escaping for every value. Keep deploy variables protected/masked and avoid expanding secrets inside command strings.",
            ["Add a CI lint or shellcheck-style test that fails on unquoted remote-shell variable interpolation in deploy jobs."],
            ["Protect deploy variables and restrict manual production jobs to trusted maintainers.", "Use a deployment tool or SSH wrapper that preserves argv boundaries."],
            ["FR-CICD-001"],
        ),
        finding(
            "data-exposure.frontend-unfiltered-hr-pages",
            "frontend-global-hr-mock-data",
            "workflows-dashboard-upload",
            "Workflow and dashboard pages render shared HR data without role filtering",
            "Several Streamlit pages render global leave, expense, approval, and candidate datasets directly from shared mock data. The pages do not filter by authenticated user, role, department, or manager relationship before rendering tables.",
            "low",
            "The exposed records are mock/demo data in the current repository, so current impact is limited. If these pages are switched to real HR data without adding authorization, the issue becomes broader cross-user data exposure.",
            "Severity would rise if `LEAVE_REQUESTS`, `EXPENSE_REQUESTS`, or `CANDIDATES` are backed by real services; it would fall if the pages remain demo-only and are clearly disabled in production.",
            "high",
            "The rendered tables and shared data sources are visible in source, and no filtering or authorization control appears on these page paths.",
            "Missing authorization / data exposure",
            ["CWE-862", "CWE-200"],
            [
                loc("frontend/pages/3_Workflows.py", 51, None, "sink"),
                loc("frontend/pages/3_Workflows.py", 67, 72, "sink"),
                loc("frontend/pages/4_File_Upload.py", 77, 78, "sink"),
                loc("frontend/pages/5_Dashboard.py", 45, 46, "sink"),
                loc("frontend/src/mock_data.py", 13, 18, "data_source"),
                loc("frontend/src/mock_data.py", 40, 45, "data_source"),
            ],
            [
                ev("workflow-tables", "Workflow page renders shared tables", "frontend/pages/3_Workflows.py", 48, 72, "python", "The workflow page renders leave, expense, and combined approval datasets without a role or subject filter."),
                ev("upload-candidates", "Upload page renders candidate dataset", "frontend/pages/4_File_Upload.py", 75, 78, "python", "The upload page displays the complete candidate table."),
                ev("dashboard-table", "Dashboard renders leave details", "frontend/pages/5_Dashboard.py", 45, 46, "python", "The dashboard page renders the leave dataframe directly."),
                ev("mock-data", "Shared mock HR records", "frontend/src/mock_data.py", 13, 45, "python", "The data source contains global leave, expense, and candidate records shared by the pages."),
            ],
            "The UI should render records scoped to the authenticated principal and role. Instead, pages import global datasets and render them wholesale, so page access implies access to every record in the dataset.",
            ["workflow-tables", "upload-candidates", "dashboard-table", "mock-data"],
            authz_validation(
                "The inspected Streamlit pages call `st.dataframe()` on complete shared datasets. No page-level role guard or row-level filter was found on these paths.",
                ["workflow-tables", "upload-candidates", "dashboard-table", "mock-data"],
                ["The repository data source is mock data and not a production database."],
            ),
            attack(
                "A user who can open the workflow, upload, or dashboard pages receives shared HR/candidate tables without object-level filtering.",
                "Shared mock data import -> page dataframe construction -> `st.dataframe()` render.",
                "global HR/candidate datasets",
                "browser-rendered tables",
                "cross-user HR and candidate data visibility",
                "any user who can access the Streamlit frontend pages",
                "workflow, upload, and dashboard pages",
                ["workflow-tables", "upload-candidates", "dashboard-table"],
            ),
            "Fetch data through backend APIs that apply role and object-level authorization, and render only rows allowed for the authenticated principal. Keep mock-wide tables behind a demo-only flag or clearly separate demo pages from production navigation.",
            ["Add tests that employee users see only their own leave/expense rows and managers see only authorized team rows."],
            ["Require every page with HR data to declare its authorization policy.", "Add row-scope tests when replacing mock data with backend services."],
            ["FE-FRONTEND-DATA-004"],
        ),
        finding(
            "secret.exposed-process-argument",
            "gitlab-ci-docker-login-password-argv",
            "deploy-job",
            "Deploy job exposes registry password through docker login command arguments",
            "The build jobs correctly use `docker login --password-stdin`, but the deployment jobs pass `CI_REGISTRY_PASSWORD` as `docker login -p` inside the remote SSH command. That exposes the registry secret in remote process arguments and potentially shell history, audit, or process-monitoring telemetry on the deployment host.",
            "low",
            "The issue can disclose a registry credential to observers on the deployment host, but exploitation requires local observation/audit access to that host during deployment or access to captured command telemetry.",
            "Severity would rise if the deployment host is shared, heavily monitored with broad log access, or the registry password has broad write privileges; it would fall if the credential is short-lived, narrowly scoped, and the remote host is single-tenant with restricted telemetry access.",
            "high",
            "The secret-handling difference is explicit in CI YAML: build uses `--password-stdin`, while deploy uses `-p $CI_REGISTRY_PASSWORD`.",
            "Secret exposure in process arguments",
            ["CWE-522"],
            [
                loc(".gitlab-ci.yml", 86, None, "sink"),
                loc("ci_docker/.gitlab-ci.yml", 70, None, "sink"),
                loc(".gitlab-ci.yml", 59, None, "safe_comparison"),
                loc("ci_docker/.gitlab-ci.yml", 43, None, "safe_comparison"),
            ],
            [
                ev("deploy-login-password", "Deploy uses password argument", ".gitlab-ci.yml", 85, 87, "yaml", "The remote deploy command passes the registry password with `-p`."),
                ev("ci-docker-deploy-login-password", "Duplicate deploy uses password argument", "ci_docker/.gitlab-ci.yml", 69, 71, "yaml", "The duplicate deploy job repeats the same `-p` pattern."),
                ev("build-password-stdin", "Build job uses safer stdin pattern", ".gitlab-ci.yml", 59, None, "yaml", "The build job shows the safer `--password-stdin` pattern already used elsewhere."),
            ],
            "Registry credentials should not be placed in process arguments or remote shell command text. The deploy job regresses from the safer build-job pattern and exposes the secret where host-local observers may read process arguments or command telemetry.",
            ["deploy-login-password", "build-password-stdin"],
            authz_validation(
                "The deployment command includes `-p $CI_REGISTRY_PASSWORD`, while build jobs use `echo ... | docker login ... --password-stdin`. No runtime process capture was performed in this read-only scan.",
                ["deploy-login-password", "ci-docker-deploy-login-password", "build-password-stdin"],
            ),
            attack(
                "During deployment, the remote host runs a `docker login` process whose argv contains the registry password. A local observer or audit pipeline that records command arguments can capture the secret.",
                "GitLab masked variable -> remote SSH shell command -> `docker login -p` argv -> host process/audit visibility.",
                "`CI_REGISTRY_PASSWORD`",
                "remote process arguments and command telemetry",
                "registry credential disclosure",
                "deployment-host local user or log/audit observer",
                "manual deploy job",
                ["deploy-login-password", "ci-docker-deploy-login-password"],
            ),
            "Use `docker login --password-stdin` in the remote deploy step as well. Pass the password over stdin or a protected secret store rather than as a command argument, and ensure deployment logs never echo the expanded remote command.",
            ["Add a CI lint check rejecting `docker login -p` or `--password` in repository CI files."],
            ["Use short-lived least-privilege deploy tokens for registry pulls.", "Keep CI variables masked and protected."],
            ["FR-CICD-002"],
        ),
    ]


def build_manifest() -> dict:
    return {
        "documentType": "codex-security.scan-manifest",
        "schemaVersion": "1.0",
        "scan": {
            "id": SCAN_ID,
            "producer": {"name": "codex-security-plugin", "version": "2f1a8948"},
            "status": "completed",
            "startedAt": "2026-07-09T02:23:16Z",
            "completedAt": datetime.now(timezone.utc)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z"),
            "target": {
                "kind": "git_worktree",
                "targetId": TARGET_ID,
                "displayName": "2024-se-49",
                "revision": "899b3793a6faedaf868a07bbca23578c43cf664a",
                "snapshotDigest": "codex-security-snapshot/v1:sha256:abd2df34301f33bf1ff7a8be9465a09b11efe4f48ab08af28f23ec39fa5add88",
            },
            "scope": {
                "includePaths": ["."],
                "excludePaths": [],
                "summary": "Repository-wide Codex Security scan of the Streamlit HR prototype, agent workflow, RAG helpers, Docker/GitLab deployment files, scripts, and tests in `D:/2024-se-49`.",
                "artifactsReviewed": [
                    "artifacts/01_context/threat_model.md",
                    "artifacts/02_discovery/rank_input.jsonl",
                    "artifacts/02_discovery/deep_review_input.jsonl",
                    "artifacts/02_discovery/work_ledger.jsonl",
                    "artifacts/02_discovery/raw_candidates.jsonl",
                    "artifacts/02_discovery/finding_discovery_report.md",
                    "artifacts/05_findings/*/candidate_ledger.jsonl",
                ],
                "runtimeStatus": "Static repository review with one bundled-Python runtime PoC for the agent salary authorization path. No production deployment or external network reachability test was performed.",
                "validationMode": "repository-wide static review with candidate ledgers, worker receipts, and targeted runtime PoC",
                "context": "The scan used a repo-local artifact directory because the Codex Security app scan directory was not writable from the sandbox after escalation failed with a transient approval-service error.",
                "limitations": [
                    "Current HR records are mock/demo data; severity changes if real payroll, leave, candidate, or approval data is connected.",
                    "Several frontend API calls reference backend endpoints that are absent in this repository, so backend authorization behavior was deferred rather than reported as exploitable.",
                    "RAG loader hardening gaps were deferred because reviewed upload/import surfaces do not pass attacker-controlled paths into the loader.",
                    "The official Codex Security app scan directory could not be written; canonical artifacts are stored under the repository-local `.codex-security-scan` directory.",
                ],
            },
            "threatModel": {
                "summary": "This repository is a Streamlit-based HR assistant/prototype with agent workflow tools for salary, leave, policy, recruitment, dashboards, and deployment automation. The primary trust boundaries are browser/UI input into Streamlit session state, client-provided identity into agent tools, frontend pages into future backend APIs, file-upload metadata into parsing/RAG components, CI variables into remote deployment shells, and network users into the deployed Streamlit port.",
                "assets": [
                    "Salary slips, leave balances, leave requests, expense approvals, candidate data, and HR dashboard summaries.",
                    "Agent tool routing state and role/user identity fields.",
                    "GitLab CI/CD registry credentials and deployment host access.",
                    "Dockerized Streamlit production deployment surface.",
                ],
                "trustBoundaries": [
                    "Browser and Streamlit session state to backend agent workflow.",
                    "Caller-provided role/user fields to HR authorization checks.",
                    "CI/CD variables and image names to remote shell commands over SSH.",
                    "Network users to published Streamlit port `8501`.",
                    "Uploaded files and future import paths to RAG parsing/loading helpers.",
                ],
                "attackerCapabilities": [
                    "Interact with Streamlit pages and edit visible form/session inputs.",
                    "Submit natural-language prompts to the agent workflow.",
                    "Access a deployed Streamlit service if host port `8501` is reachable.",
                    "Influence CI variables or pipeline configuration if granted project/deploy permissions.",
                ],
                "securityObjectives": [
                    "Bind HR actions to an authenticated principal and enforce object-level authorization for every sensitive tool and page.",
                    "Prevent public unauthenticated access to HR workflows in production deployment.",
                    "Keep CI secrets out of command text and prevent shell injection across SSH deployment boundaries.",
                    "Contain file/RAG processing to approved paths and bounded resource usage before wiring uploads to loaders.",
                ],
                "assumptions": [
                    "The reviewed application is a prototype/demo today, but deployment files describe a production Streamlit service.",
                    "Mock data limits immediate data impact; real backend integration would increase impact for the same missing controls.",
                    "No external network access or live deployment target was exercised during this scan.",
                ],
            },
            "coverageRef": "coverage.json",
            "findingsRef": "findings.json",
        },
    }


def build_surfaces() -> list[dict]:
    return [
        {
            "id": "surface_agent_salary_authz",
            "label": "Agent workflow salary authorization",
            "disposition": "reported",
            "riskArea": "authorization / sensitive HR data",
            "notes": "Client-provided role and user id reach salary authorization; reported as the salary data exposure finding.",
            "receiptRefs": ["artifacts/02_discovery/agent_workflow_file_review_report.md", "artifacts/05_findings/CS-AW-001/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_agent_leave_balance",
            "label": "Agent workflow leave-balance lookup",
            "disposition": "reported",
            "riskArea": "authorization / object access",
            "notes": "Client-provided user id is used as the leave-balance lookup key.",
            "receiptRefs": ["artifacts/02_discovery/agent_workflow_file_review_report.md", "artifacts/05_findings/CS-AW-002/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_agent_leave_create",
            "label": "Agent workflow leave request creation",
            "disposition": "reported",
            "riskArea": "authorization / state change",
            "notes": "Client-provided user id is copied into the created leave request object.",
            "receiptRefs": ["artifacts/02_discovery/agent_workflow_file_review_report.md", "artifacts/05_findings/CS-AW-003/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_frontend_role_switch",
            "label": "Frontend demo login and role switching",
            "disposition": "reported",
            "riskArea": "authentication / authorization",
            "notes": "Frontend-controlled role switching was merged into the agent identity and deployment exposure findings.",
            "receiptRefs": ["artifacts/02_discovery/finding_discovery_report.md", "artifacts/05_findings/FE-FRONTEND-AUTH-001/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_frontend_global_data_pages",
            "label": "Frontend workflow, upload, and dashboard data tables",
            "disposition": "reported",
            "riskArea": "data exposure",
            "notes": "Global mock HR/candidate datasets are rendered without role or object filtering.",
            "receiptRefs": ["artifacts/02_discovery/finding_discovery_report.md", "artifacts/05_findings/FE-FRONTEND-DATA-004/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_ci_remote_shell",
            "label": "GitLab remote SSH deploy command",
            "disposition": "reported",
            "riskArea": "CI/CD command injection",
            "notes": "Unquoted deployment variables enter the remote shell command.",
            "receiptRefs": ["artifacts/02_discovery/finding_discovery_report.md", "artifacts/05_findings/FR-CICD-001/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_ci_registry_secret",
            "label": "GitLab remote docker login secret handling",
            "disposition": "reported",
            "riskArea": "secret exposure",
            "notes": "The deploy job uses `docker login -p` with the registry password, while build uses `--password-stdin`.",
            "receiptRefs": ["artifacts/02_discovery/finding_discovery_report.md", "artifacts/05_findings/FR-CICD-002/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_deployment_streamlit",
            "label": "Docker and GitLab Streamlit deployment",
            "disposition": "reported",
            "riskArea": "public exposure / missing auth",
            "notes": "Dockerfile, compose, and CI publish Streamlit on host port `8501`.",
            "receiptRefs": ["artifacts/02_discovery/finding_discovery_report.md", "artifacts/05_findings/FR-CICD-003/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_frontend_api_backends_absent",
            "label": "Frontend API object-access calls",
            "disposition": "needs_follow_up",
            "riskArea": "backend authorization",
            "notes": "Frontend calls include user ids and approval actions, but corresponding backend endpoint implementations are absent from this repository.",
            "receiptRefs": ["artifacts/05_findings/FE-FRONTEND-BOLA-002/candidate_ledger.jsonl", "artifacts/05_findings/FE-FRONTEND-AUTHZ-003/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_rag_loader_paths",
            "label": "RAG file loader and upload/import reachability",
            "disposition": "needs_follow_up",
            "riskArea": "path traversal / file parsing",
            "notes": "RAG loader helpers lack path containment, but reviewed upload pages only display metadata and do not feed attacker-controlled paths into the loader.",
            "receiptRefs": ["artifacts/05_findings/RAG-FILE-001/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_rag_resource_bounds",
            "label": "RAG parsing, chunking, and retrieval resource bounds",
            "disposition": "needs_follow_up",
            "riskArea": "denial of service",
            "notes": "Unbounded parsing/splitting was observed but not reachable from an attacker-controlled upload/import path in the current app.",
            "receiptRefs": ["artifacts/05_findings/RAG-DOS-001/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_container_root_user",
            "label": "Container default root user",
            "disposition": "rejected",
            "riskArea": "container hardening",
            "notes": "No host mounts, docker socket, privileged mode, or capability additions were found, so root-in-container was treated as hardening rather than an independent vulnerability.",
            "receiptRefs": ["artifacts/05_findings/FR-CICD-004/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_dependency_locking",
            "label": "Floating Python dependencies without hashes",
            "disposition": "rejected",
            "riskArea": "supply chain hygiene",
            "notes": "Requirements are loosely pinned, but no VCS/URL/path dependency, extra package index, suspicious package, or concrete advisory evidence was present.",
            "receiptRefs": ["artifacts/05_findings/FR-CICD-005/candidate_ledger.jsonl"],
        },
        {
            "id": "surface_repository_worklist",
            "label": "Repository source-like file worklist",
            "disposition": "no_issue_found",
            "riskArea": "coverage accounting",
            "notes": "The 38-row worklist was reviewed by focused workers; non-promoted rows were closed in the work ledger or candidate ledgers.",
            "receiptRefs": ["artifacts/02_discovery/rank_input.jsonl", "artifacts/02_discovery/deep_review_input.jsonl", "artifacts/02_discovery/work_ledger.jsonl", "artifacts/02_discovery/raw_candidates.jsonl"],
        },
    ]


def write_reviewed_surfaces(surfaces: list[dict]) -> None:
    COVERAGE_DIR.mkdir(parents=True, exist_ok=True)
    labels = {
        "reported": "Reported",
        "no_issue_found": "No issue found",
        "rejected": "Rejected",
        "not_applicable": "Not applicable",
        "needs_follow_up": "Needs follow-up",
    }
    lines = [
        "# Reviewed Surfaces",
        "",
        "| Surface | Risk Area | Outcome | Notes |",
        "| --- | --- | --- | --- |",
    ]
    for surface in surfaces:
        lines.append(
            f"| {surface['label']} | {surface['riskArea']} | {labels[surface['disposition']]} | {surface['notes']} |"
        )
    (COVERAGE_DIR / "reviewed_surfaces.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for surface in surfaces:
        surface["receiptRefs"].append("artifacts/03_coverage/reviewed_surfaces.md")


def build_coverage(surfaces: list[dict]) -> dict:
    return {
        "documentType": "codex-security.coverage",
        "schemaVersion": "1.0",
        "scanId": SCAN_ID,
        "mode": "repository",
        "completeness": "partial",
        "inventoryStrategy": "repository",
        "includePaths": ["."],
        "excludePaths": [],
        "surfaces": surfaces,
        "explicitExclusions": [],
        "deferred": [
            {
                "id": "deferred_frontend_backend_api_authorization",
                "reason": "Frontend object-access and approval API calls could not be validated server-side because corresponding backend endpoint implementations are absent from this repository.",
                "paths": ["frontend/src/api.py", "frontend/pages/3_Workflows.py"],
                "surfaceIds": ["surface_frontend_api_backends_absent"],
            },
            {
                "id": "deferred_rag_loader_reachability",
                "reason": "RAG loader path containment and resource-bound checks need follow-up once an upload/import path invokes the loader with user-controlled files.",
                "paths": ["rag/", "frontend/pages/4_File_Upload.py"],
                "surfaceIds": ["surface_rag_loader_paths", "surface_rag_resource_bounds"],
            },
        ],
        "openQuestions": [
            {
                "question": "When backend API endpoints for leave, approvals, or agent chat are added, verify they ignore client-supplied user ids and authorize every object access server-side.",
                "followUpPrompt": "Run a scoped Codex Security scan on the backend API implementation for leave, approval, and agent chat endpoints once those files exist, focusing on object-level authorization and client-supplied identity.",
            },
            {
                "question": "Before wiring uploads into RAG loaders, validate path containment, file size limits, parser limits, and safe temporary storage.",
                "followUpPrompt": "Run a scoped Codex Security scan on rag/ and the upload-to-RAG integration path, focusing on path traversal, parser resource exhaustion, and unsafe file type handling.",
            },
        ],
    }


def write_json(name: str, payload: dict) -> None:
    (SCAN_DIR / name).write_text(
        json.dumps(payload, ensure_ascii=True, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    surfaces = build_surfaces()
    write_reviewed_surfaces(surfaces)
    write_json("scan-manifest.json", build_manifest())
    write_json(
        "findings.json",
        {
            "documentType": "codex-security.findings",
            "schemaVersion": "1.0",
            "scanId": SCAN_ID,
            "findings": build_findings(),
        },
    )
    write_json("coverage.json", build_coverage(surfaces))
    print("wrote canonical scan contract")


if __name__ == "__main__":
    main()
