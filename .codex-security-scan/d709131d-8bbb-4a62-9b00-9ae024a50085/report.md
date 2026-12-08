# Security Review: 2024-se-49

## Scope

Repository-wide Codex Security scan of the Streamlit HR prototype, agent workflow, RAG helpers, Docker/GitLab deployment files, scripts, and tests in `D:/2024-se-49`.

- Scan mode: repository
- Target kind: git_worktree
- Target ID: target_sha256_a0b53b0553f25ab6f23647e2313b627808dff8b408860f6d0b886f82762231af
- Revision: 899b3793a6faedaf868a07bbca23578c43cf664a
- Snapshot digest: codex-security-snapshot/v1:sha256:abd2df34301f33bf1ff7a8be9465a09b11efe4f48ab08af28f23ec39fa5add88
- Inventory strategy: repository
- Included paths: .
- Excluded paths: none
- Runtime or test status: Static repository review with one bundled-Python runtime PoC for the agent salary authorization path. No production deployment or external network reachability test was performed.
- Artifacts reviewed: artifacts/01_context/threat_model.md, artifacts/02_discovery/rank_input.jsonl, artifacts/02_discovery/deep_review_input.jsonl, artifacts/02_discovery/work_ledger.jsonl, artifacts/02_discovery/raw_candidates.jsonl, artifacts/02_discovery/finding_discovery_report.md, artifacts/05_findings/\*/candidate_ledger.jsonl
- Scan context: The scan used a repo-local artifact directory because the Codex Security app scan directory was not writable from the sandbox after escalation failed with a transient approval-service error.

Limitations and exclusions:
- Current HR records are mock/demo data; severity changes if real payroll, leave, candidate, or approval data is connected.
- Several frontend API calls reference backend endpoints that are absent in this repository, so backend authorization behavior was deferred rather than reported as exploitable.
- RAG loader hardening gaps were deferred because reviewed upload/import surfaces do not pass attacker-controlled paths into the loader.
- The official Codex Security app scan directory could not be written; canonical artifacts are stored under the repository-local `.codex-security-scan` directory.

### Scan Summary

| Field | Value |
| --- | --- |
| Reportable findings | 7 |
| Severity mix | medium: 3, low: 4 |
| Confidence mix | high: 6, medium: 1 |
| Coverage | partial |
| Validation mode | repository-wide static review with candidate ledgers, worker receipts, and targeted runtime PoC |

Canonical artifacts: `scan-manifest.json`, `findings.json`, and `coverage.json`. This report is a deterministic projection of those files.

## Threat Model

This repository is a Streamlit-based HR assistant/prototype with agent workflow tools for salary, leave, policy, recruitment, dashboards, and deployment automation. The primary trust boundaries are browser/UI input into Streamlit session state, client-provided identity into agent tools, frontend pages into future backend APIs, file-upload metadata into parsing/RAG components, CI variables into remote deployment shells, and network users into the deployed Streamlit port.

### Assets

- Salary slips, leave balances, leave requests, expense approvals, candidate data, and HR dashboard summaries.
- Agent tool routing state and role/user identity fields.
- GitLab CI/CD registry credentials and deployment host access.
- Dockerized Streamlit production deployment surface.

### Trust Boundaries

- Browser and Streamlit session state to backend agent workflow.
- Caller-provided role/user fields to HR authorization checks.
- CI/CD variables and image names to remote shell commands over SSH.
- Network users to published Streamlit port `8501`.
- Uploaded files and future import paths to RAG parsing/loading helpers.

### Attacker Capabilities

- Interact with Streamlit pages and edit visible form/session inputs.
- Submit natural-language prompts to the agent workflow.
- Access a deployed Streamlit service if host port `8501` is reachable.
- Influence CI variables or pipeline configuration if granted project/deploy permissions.

### Security Objectives

- Bind HR actions to an authenticated principal and enforce object-level authorization for every sensitive tool and page.
- Prevent public unauthenticated access to HR workflows in production deployment.
- Keep CI secrets out of command text and prevent shell injection across SSH deployment boundaries.
- Contain file/RAG processing to approved paths and bounded resource usage before wiring uploads to loaders.

### Assumptions

- The reviewed application is a prototype/demo today, but deployment files describe a production Streamlit service.
- Mock data limits immediate data impact; real backend integration would increase impact for the same missing controls.
- No external network access or live deployment target was exercised during this scan.

## Findings

| Finding | Severity | Confidence |
| --- | --- | --- |
| [Unquoted CI variables are interpolated into the remote deploy shell](#finding-1) | medium | medium |
| [Client-controlled identity exposes other employees salary data](#finding-2) | medium | high |
| [Production deploy exposes unauthenticated Streamlit HR app on port 8501](#finding-3) | medium | high |
| [Client-controlled user id can create leave requests for another employee](#finding-4) | low | high |
| [Deploy job exposes registry password through docker login command arguments](#finding-5) | low | high |
| [Workflow and dashboard pages render shared HR data without role filtering](#finding-6) | low | high |
| [Client-controlled user id discloses another employees leave balance](#finding-7) | low | high |

### Confidence Scale

| Label | Meaning |
| --- | --- |
| high | Direct evidence supports the finding with no material unresolved blocker. |
| medium | Evidence supports a plausible issue, but material runtime or reachability proof remains. |
| low | Evidence is incomplete and the item is retained only for explicit follow-up. |

<a id="finding-1"></a>

### [1] Unquoted CI variables are interpolated into the remote deploy shell

| Field | Value |
| --- | --- |
| Severity | medium |
| Confidence | medium |
| Confidence rationale | The shell dataflow is clear in CI YAML, but exploitability depends on GitLab variable protection and who can trigger or modify deploy inputs in the real project. |
| Category | CI/CD command injection |
| CWE | CWE-78 |
| Affected lines | .gitlab-ci.yml:85-90, ci_docker/.gitlab-ci.yml:69-74 |

#### Summary

The deploy jobs build a double-quoted `ssh` command and interpolate registry, image, and deployment variables inside the remote shell script without argv-level quoting. If an attacker can influence one of those variables in a protected deployment context, shell metacharacters can execute on the deployment host as `DEPLOY_USER`.

#### Root Cause

CI variables should cross the SSH boundary as quoted data or as environment values consumed by a fixed script. This job splices variable text into a remote shell command, so shell syntax in a variable can change the command stream.

**Main deploy interpolates variables in remote shell** — `.gitlab-ci.yml:85-90`

The SSH command sends a remote shell string containing unquoted CI variables.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
        docker stop zhiqi-yunshu || true &&
        docker rm zhiqi-yunshu || true &&
        docker run -d --name zhiqi-yunshu --restart unless-stopped -p 8501:8501 $IMAGE_LATEST
```

**ci_docker deploy repeats the same pattern** — `ci_docker/.gitlab-ci.yml:69-74`

The duplicate CI configuration has the same remote shell interpolation pattern.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
        docker stop zhiqi-yunshu || true &&
        docker rm zhiqi-yunshu || true &&
        docker run -d --name zhiqi-yunshu --restart unless-stopped -p 8501:8501 $IMAGE_LATEST
```

#### Validation

Both deploy jobs pass unquoted variables such as `CI_REGISTRY`, `CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD`, and `IMAGE_LATEST` into a remote shell string. `ssh-keyscan` and branch/manual rules do not quote or sanitize those values.

Validation method: static source trace

**Main deploy interpolates variables in remote shell** — `.gitlab-ci.yml:85-90`

The SSH command sends a remote shell string containing unquoted CI variables.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
        docker stop zhiqi-yunshu || true &&
        docker rm zhiqi-yunshu || true &&
        docker run -d --name zhiqi-yunshu --restart unless-stopped -p 8501:8501 $IMAGE_LATEST
```

**ci_docker deploy repeats the same pattern** — `ci_docker/.gitlab-ci.yml:69-74`

The duplicate CI configuration has the same remote shell interpolation pattern.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
        docker stop zhiqi-yunshu || true &&
        docker rm zhiqi-yunshu || true &&
        docker run -d --name zhiqi-yunshu --restart unless-stopped -p 8501:8501 $IMAGE_LATEST
```

Counterevidence and remaining uncertainty:
- The job is manual and gated to `main`, reducing but not removing risk when variable control or deploy permission is delegated.

#### Dataflow

GitLab CI variable -\> YAML block scalar -\> local `ssh` command -\> remote shell -\> `docker login/pull/run` command stream.

- **Source:** CI/CD variables and image values

- **Sink:** remote shell running as `DEPLOY_USER`

- **Outcome:** command execution on the deployment host

**Main deploy interpolates variables in remote shell** — `.gitlab-ci.yml:85-90`

The SSH command sends a remote shell string containing unquoted CI variables.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
        docker stop zhiqi-yunshu || true &&
        docker rm zhiqi-yunshu || true &&
        docker run -d --name zhiqi-yunshu --restart unless-stopped -p 8501:8501 $IMAGE_LATEST
```

**ci_docker deploy repeats the same pattern** — `ci_docker/.gitlab-ci.yml:69-74`

The duplicate CI configuration has the same remote shell interpolation pattern.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
        docker stop zhiqi-yunshu || true &&
        docker rm zhiqi-yunshu || true &&
        docker run -d --name zhiqi-yunshu --restart unless-stopped -p 8501:8501 $IMAGE_LATEST
```

#### Reachability

An attacker who can affect a deploy variable or image reference introduces shell metacharacters. The runner expands the variable into the remote command string, and the remote shell executes the injected command on the deployment host.

- **Attacker:** project user or CI operator with deploy-variable influence

- **Entry point:** manual GitLab deploy job on `main`

- **Outcome:** command execution on the deployment host

Preconditions:
- Variable or image value influence
- Ability to run the deploy job

#### Severity

**Medium** — Successful exploitation can execute commands on the deployment host, but likelihood is limited by the job being manual and scoped to the `main` branch and by the need to influence protected CI variables or image values.

Severity would rise if untrusted maintainers can run protected deploy pipelines or set deployment variables; it would fall if all interpolated variables are protected immutable values and the remote command is rewritten with robust quoting.

#### Remediation

Move deployment logic into a checked-in remote script with `set -euo pipefail` and pass values as quoted environment variables, or use SSH argument passing with strict single-quote escaping for every value. Keep deploy variables protected/masked and avoid expanding secrets inside command strings.

Tests:
- Add a CI lint or shellcheck-style test that fails on unquoted remote-shell variable interpolation in deploy jobs.

Preventive controls:
- Protect deploy variables and restrict manual production jobs to trusted maintainers.
- Use a deployment tool or SSH wrapper that preserves argv boundaries.

<a id="finding-2"></a>

### [2] Client-controlled identity exposes other employees salary data

| Field | Value |
| --- | --- |
| Severity | medium |
| Confidence | high |
| Confidence rationale | Static source tracing reaches the salary sink, and a bundled-Python PoC showed spoofed `manager` and `admin` calls returning the target employee net salary while a normal employee self-scope check rejected the same target. |
| Category | Authorization bypass / IDOR |
| CWE | CWE-862, CWE-639 |
| Affected lines | agent_workflow/frontend/chat_app.py:91-92, agent_workflow/backend/agent/workflow.py:174-185, agent_workflow/backend/agent/workflow.py:19-37, agent_workflow/backend/agent/tool_router.py:112-118, agent_workflow/backend/agent/tools.py:206-218, agent_workflow/backend/agent/tools.py:127-155 |

#### Summary

The Streamlit chat UI lets the caller choose `user_role` and `user_id`; `run_agent()` stores those values as trusted state and salary authorization compares them directly to `target_user_id`. A caller can spoof `manager` or `admin` and receive salary fields for another employee.

#### Root Cause

Salary access must be evaluated against a server-authenticated employee and role. This path creates the authorization subject from user-editable Streamlit fields, and the salary tool treats those fields as authoritative.

**Caller chooses role and user id** — `agent_workflow/frontend/chat_app.py:91-92`

The Streamlit sidebar exposes both role and user identifier as caller-controlled input.

```python
        selected_role = st.radio("身份", list(ROLE_OPTIONS.keys()), horizontal=True)
        user_id = st.text_input("用户编号", value="u001")
```

**Agent trusts supplied identity** — `agent_workflow/backend/agent/workflow.py:174-185`

`run_agent()` stores the caller-supplied `user_id` and `user_role` directly in agent state.

```python
def run_agent(
    user_input: str,
    user_id: str = "u001",
    user_role: str = "employee",
    pending_state: AgentState | None = None,
    history: list[dict[str, str]] | None = None,
) -> AgentState:
    app = build_hr_agent_graph()
    initial_state: AgentState = {
        "user_input": user_input,
        "user_id": user_id,
        "user_role": user_role,
```

**Permission check only validates supplied role** — `agent_workflow/backend/agent/workflow.py:19-37`

The workflow checks only whether the supplied role is allowed for the intent.

```python
def check_permission(state: AgentState) -> AgentState:
    intent = state.get("intent", "unknown")
    user_role = state.get("user_role", "employee")
    allowed_roles = get_allowed_roles(intent)

    if allowed_roles and user_role not in allowed_roles:
        if intent == "salary_query" and user_role == "hr":
            return {
                "auth_passed": False,
                "auth_message": "HR 默认不能查看个人工资条。",
                "final_answer": "HR 默认只能查询薪资政策，不能查看员工个人工资条。",
            }
        return {
            "auth_passed": False,
            "auth_message": "当前账号没有该功能权限。",
            "final_answer": "当前账号没有该功能权限，请切换 HR 或管理员角色后再试。",
        }

    return {"auth_passed": True, "auth_message": "权限校验通过"}
```

**Salary authorization trusts caller fields** — `agent_workflow/backend/agent/tools.py:206-218`

The salary guard grants manager/admin access based on supplied role and supplied manager id.

```python
def _check_salary_access(user_id: str, user_role: str, target_user_id: str) -> dict[str, Any]:
    if user_role == "employee":
        if user_id == target_user_id:
            return {"allowed": True, "reason": "员工查询本人薪资。"}
        return {"allowed": False, "reason": "普通员工只能查询自己的工资条。"}

    if user_role == "manager":
        if target_user_id in MOCK_MANAGER_TEAM.get(user_id, set()):
            return {"allowed": True, "reason": "主管查询下属薪资。"}
        return {"allowed": False, "reason": "主管只能查询授权团队成员的工资条。"}

    if user_role == "admin":
        return {"allowed": True, "reason": "管理员查询授权薪资数据。"}
```

#### Validation

The trace follows sidebar input into `run_agent()`, through the role-only permission check, into `query_salary_tool()`. The PoC confirmed `employee` querying `E202608` was denied, while spoofed `manager` user `M001` and spoofed `admin` returned `net_salary: 9280` for `E202608`.

Validation method: static source trace plus runtime PoC with bundled Python

**Caller chooses role and user id** — `agent_workflow/frontend/chat_app.py:91-92`

The Streamlit sidebar exposes both role and user identifier as caller-controlled input.

```python
        selected_role = st.radio("身份", list(ROLE_OPTIONS.keys()), horizontal=True)
        user_id = st.text_input("用户编号", value="u001")
```

**Agent trusts supplied identity** — `agent_workflow/backend/agent/workflow.py:174-185`

`run_agent()` stores the caller-supplied `user_id` and `user_role` directly in agent state.

```python
def run_agent(
    user_input: str,
    user_id: str = "u001",
    user_role: str = "employee",
    pending_state: AgentState | None = None,
    history: list[dict[str, str]] | None = None,
) -> AgentState:
    app = build_hr_agent_graph()
    initial_state: AgentState = {
        "user_input": user_input,
        "user_id": user_id,
        "user_role": user_role,
```

**Router forwards trusted-looking state** — `agent_workflow/backend/agent/tool_router.py:112-118`

The salary tool receives role, caller id, target id, and month from mutable state and slots.

```python
    elif tool_name == "query_salary_tool":
        result = tool.handler(
            tool_args.get("user_id", state.get("user_id", "u001")),
            state.get("user_role", "employee"),
            tool_args.get("target_user_id", state.get("user_id", "u001")),
            tool_args.get("salary_month", "2026-07"),
        )
```

**Salary authorization trusts caller fields** — `agent_workflow/backend/agent/tools.py:206-218`

The salary guard grants manager/admin access based on supplied role and supplied manager id.

```python
def _check_salary_access(user_id: str, user_role: str, target_user_id: str) -> dict[str, Any]:
    if user_role == "employee":
        if user_id == target_user_id:
            return {"allowed": True, "reason": "员工查询本人薪资。"}
        return {"allowed": False, "reason": "普通员工只能查询自己的工资条。"}

    if user_role == "manager":
        if target_user_id in MOCK_MANAGER_TEAM.get(user_id, set()):
            return {"allowed": True, "reason": "主管查询下属薪资。"}
        return {"allowed": False, "reason": "主管只能查询授权团队成员的工资条。"}

    if user_role == "admin":
        return {"allowed": True, "reason": "管理员查询授权薪资数据。"}
```

**Salary sink returns sensitive fields** — `agent_workflow/backend/agent/tools.py:127-155`

When access is allowed the tool returns salary, deductions, and net salary for the requested employee.

```python
    slip = MOCK_SALARY_SLIPS.get((target_user_id, month))
    if not slip:
        return {
            "allowed": True,
            "found": False,
            "target_user_id": target_user_id,
            "month": month,
            "message": "未找到该月份工资条。",
        }

    deductions = {
        "social_security": slip["social_security"],
        "housing_fund": slip["housing_fund"],
        "tax": slip["tax"],
    }
    return {
        "allowed": True,
        "found": True,
        "user_id": user_id,
        "target_user_id": target_user_id,
        "month": month,
        "employee_name": slip["employee_name"],
        "department": slip["department"],
        "base_salary": slip["base_salary"],
        "performance_bonus": slip["performance_bonus"],
        "deductions": deductions,
        "total_deductions": sum(deductions.values()),
        "net_salary": slip["net_salary"],
    }
```

Evidence:
- Bundled Python imported `backend.agent.workflow.run_agent` and executed salary queries for employee, spoofed manager, and spoofed admin callers.
- The same target employee salary was denied to a normal employee and returned to spoofed manager/admin callers.

Counterevidence and remaining uncertainty:
- The `hr` role is explicitly denied for personal salary lookups, but that does not protect client-controlled `manager` and `admin` roles.
- The current salary records are mock data, so production impact depends on whether this path is connected to real payroll data.

#### Dataflow

Streamlit sidebar `user_role`/`user_id` -\> `run_agent()` state -\> `check_permission()` -\> `tool_router.route_tool()` -\> `_check_salary_access()` -\> `MOCK_SALARY_SLIPS` response.

- **Source:** caller-controlled role, user id, and target employee id

- **Sink:** salary slip fields returned by `query_salary_tool()`

- **Outcome:** cross-employee salary disclosure

**Caller chooses role and user id** — `agent_workflow/frontend/chat_app.py:91-92`

The Streamlit sidebar exposes both role and user identifier as caller-controlled input.

```python
        selected_role = st.radio("身份", list(ROLE_OPTIONS.keys()), horizontal=True)
        user_id = st.text_input("用户编号", value="u001")
```

**Agent trusts supplied identity** — `agent_workflow/backend/agent/workflow.py:174-185`

`run_agent()` stores the caller-supplied `user_id` and `user_role` directly in agent state.

```python
def run_agent(
    user_input: str,
    user_id: str = "u001",
    user_role: str = "employee",
    pending_state: AgentState | None = None,
    history: list[dict[str, str]] | None = None,
) -> AgentState:
    app = build_hr_agent_graph()
    initial_state: AgentState = {
        "user_input": user_input,
        "user_id": user_id,
        "user_role": user_role,
```

**Router forwards trusted-looking state** — `agent_workflow/backend/agent/tool_router.py:112-118`

The salary tool receives role, caller id, target id, and month from mutable state and slots.

```python
    elif tool_name == "query_salary_tool":
        result = tool.handler(
            tool_args.get("user_id", state.get("user_id", "u001")),
            state.get("user_role", "employee"),
            tool_args.get("target_user_id", state.get("user_id", "u001")),
            tool_args.get("salary_month", "2026-07"),
        )
```

**Salary sink returns sensitive fields** — `agent_workflow/backend/agent/tools.py:127-155`

When access is allowed the tool returns salary, deductions, and net salary for the requested employee.

```python
    slip = MOCK_SALARY_SLIPS.get((target_user_id, month))
    if not slip:
        return {
            "allowed": True,
            "found": False,
            "target_user_id": target_user_id,
            "month": month,
            "message": "未找到该月份工资条。",
        }

    deductions = {
        "social_security": slip["social_security"],
        "housing_fund": slip["housing_fund"],
        "tax": slip["tax"],
    }
    return {
        "allowed": True,
        "found": True,
        "user_id": user_id,
        "target_user_id": target_user_id,
        "month": month,
        "employee_name": slip["employee_name"],
        "department": slip["department"],
        "base_salary": slip["base_salary"],
        "performance_bonus": slip["performance_bonus"],
        "deductions": deductions,
        "total_deductions": sum(deductions.values()),
        "net_salary": slip["net_salary"],
    }
```

#### Reachability

An interactive user opens the Streamlit chat, selects or submits a privileged role/user id, asks for another employee salary, and receives the salary slip in the agent response.

- **Attacker:** any user who can access the Streamlit chat workflow

- **Entry point:** agent workflow chat sidebar and prompt

- **Outcome:** cross-employee salary disclosure

Preconditions:
- The agent workflow is reachable
- The attacker can choose or submit role/user id values

#### Severity

**Medium** — The impact is disclosure of salary, deductions, and net pay through a directly reachable agent path. Severity is held to medium because the repository currently uses mock HR data and local Streamlit deployment, but the same control would protect real salary data if connected.

Severity would rise if the workflow were connected to production payroll data or exposed to untrusted users; it would fall if a server-side authenticated principal replaced client-provided identity before tool routing.

#### Remediation

Bind every agent request to a server-authenticated principal, derive role and employee id from that principal, and make salary checks compare the authenticated subject to the target employee or an authoritative manager/team relationship. Remove role/user selectors from production flows or keep them behind an explicit demo-only flag.

Tests:
- Add negative tests where request state claims a different user or privileged role than the authenticated principal.
- Add positive tests for allowed self, manager, or admin access using an authoritative identity source.

Preventive controls:
- Centralize authentication and object-level authorization before agent tool routing.
- Pass an immutable authenticated subject object into sensitive HR tools instead of raw client fields.

<a id="finding-3"></a>

### [3] Production deploy exposes unauthenticated Streamlit HR app on port 8501

| Field | Value |
| --- | --- |
| Severity | medium |
| Confidence | high |
| Confidence rationale | Static deployment evidence shows `0.0.0.0`, `8501:8501`, and a production URL; frontend state evidence shows role switching is client-side/demo based. |
| Category | Missing authentication / public exposure |
| CWE | CWE-306, CWE-862 |
| Affected lines | Dockerfile:19, docker-compose.yml:10-11, .gitlab-ci.yml:90-94, frontend/pages/1_Login.py:46-48, frontend/pages/1_Login.py:70-83, frontend/src/state.py:35-38 |

#### Summary

The Docker and GitLab deploy paths bind Streamlit to `0.0.0.0`, publish host port `8501`, and advertise `http://$DEPLOY_HOST:8501` as the production URL. The app itself relies on demo role switching and session state rather than a server-enforced authentication boundary.

#### Root Cause

Production HR workflows should be exposed only behind an authenticated, authorized boundary. This deployment publishes the Streamlit service directly and the app implements role changes with client/session state intended for demos.

**Streamlit listens on all interfaces** — `Dockerfile:19`

The container command binds Streamlit to `0.0.0.0` on port `8501`.

```dockerfile
CMD ["streamlit", "run", "frontend/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--global.developmentMode=false"]
```

**Compose publishes host port** — `docker-compose.yml:10-11`

The compose service publishes container port `8501` on the host.

```yaml
    ports:
      - "8501:8501"
```

**CI deploy publishes production port** — `.gitlab-ci.yml:85-94`

The deploy job runs the container with `-p 8501:8501` and advertises the production URL on that port.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
        docker stop zhiqi-yunshu || true &&
        docker rm zhiqi-yunshu || true &&
        docker run -d --name zhiqi-yunshu --restart unless-stopped -p 8501:8501 $IMAGE_LATEST
      "
  environment:
    name: production
    url: http://$DEPLOY_HOST:8501
```

**Role switch writes session state** — `frontend/src/state.py:35-38`

`switch_role()` directly replaces the session role and user with demo data.

```python
def switch_role(role: str) -> None:
    st.session_state.role = role
    st.session_state.role_label = ROLE_OPTIONS[role]
    st.session_state.user = DEMO_USERS[role]
```

#### Validation

Dockerfile, compose, and GitLab deployment settings show the app exposed on host port `8501`. The frontend login/session code shows role selection is not a server-side authentication control.

Validation method: static deployment and frontend control review

**Streamlit listens on all interfaces** — `Dockerfile:19`

The container command binds Streamlit to `0.0.0.0` on port `8501`.

```dockerfile
CMD ["streamlit", "run", "frontend/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--global.developmentMode=false"]
```

**Compose publishes host port** — `docker-compose.yml:10-11`

The compose service publishes container port `8501` on the host.

```yaml
    ports:
      - "8501:8501"
```

**CI deploy publishes production port** — `.gitlab-ci.yml:85-94`

The deploy job runs the container with `-p 8501:8501` and advertises the production URL on that port.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
        docker stop zhiqi-yunshu || true &&
        docker rm zhiqi-yunshu || true &&
        docker run -d --name zhiqi-yunshu --restart unless-stopped -p 8501:8501 $IMAGE_LATEST
      "
  environment:
    name: production
    url: http://$DEPLOY_HOST:8501
```

**Login page switches role from UI** — `frontend/pages/1_Login.py:46-48`

The page exposes role-switching buttons.

```python
        if st.button(f"使用{ROLE_OPTIONS[role_key]}身份", key=f"role_{role_key}", use_container_width=True):
            switch_role(role_key)
            st.rerun()
```

**Role switch writes session state** — `frontend/src/state.py:35-38`

`switch_role()` directly replaces the session role and user with demo data.

```python
def switch_role(role: str) -> None:
    st.session_state.role = role
    st.session_state.role_label = ROLE_OPTIONS[role]
    st.session_state.user = DEMO_USERS[role]
```

Counterevidence and remaining uncertainty:
- The current dataset is mock/demo data and no external network reachability test was performed from this sandbox.

#### Dataflow

Docker/compose/CI port publish -\> Streamlit app -\> client-side role/session state -\> HR pages and agent workflow.

- **Source:** network request to the published Streamlit port

- **Sink:** HR application pages and agent tools

- **Outcome:** unauthenticated access to the HR demo surface

**Streamlit listens on all interfaces** — `Dockerfile:19`

The container command binds Streamlit to `0.0.0.0` on port `8501`.

```dockerfile
CMD ["streamlit", "run", "frontend/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--global.developmentMode=false"]
```

**Compose publishes host port** — `docker-compose.yml:10-11`

The compose service publishes container port `8501` on the host.

```yaml
    ports:
      - "8501:8501"
```

**CI deploy publishes production port** — `.gitlab-ci.yml:85-94`

The deploy job runs the container with `-p 8501:8501` and advertises the production URL on that port.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
        docker stop zhiqi-yunshu || true &&
        docker rm zhiqi-yunshu || true &&
        docker run -d --name zhiqi-yunshu --restart unless-stopped -p 8501:8501 $IMAGE_LATEST
      "
  environment:
    name: production
    url: http://$DEPLOY_HOST:8501
```

#### Reachability

A network user reaches `http://DEPLOY_HOST:8501`, uses the app demo role controls, and accesses HR dashboard or agent workflows without an enforced identity provider or reverse-proxy auth.

- **Attacker:** network user who can reach the deployment host

- **Entry point:** published Streamlit port `8501`

- **Outcome:** unauthenticated access to the HR demo surface

#### Severity

**Medium** — A network-reachable HR app with demo role switching exposes the authorization weaknesses found in the app and agent surfaces. Severity is medium because current data is mock/demo data, but the deployment is explicitly labeled production and would expose real HR workflows if connected.

Severity would rise if `DEPLOY_HOST:8501` is Internet-accessible or connected to real HR backends; it would fall if the port is restricted to a private development network and real authentication is added before any sensitive integration.

#### Remediation

Place the Streamlit app behind an authenticated reverse proxy, VPN, or allowlisted internal network; terminate TLS; remove direct `8501:8501` publication for production; and enforce login/role authorization server-side before rendering HR pages or invoking agent tools.

Tests:
- Add CI policy checks that fail if production compose/CI publishes Streamlit directly without an auth proxy.
- Add an integration test proving unauthenticated sessions cannot access HR pages.

Preventive controls:
- Separate demo role switching from production builds with an explicit environment flag.
- Document a production deployment pattern with TLS and authentication.

<a id="finding-4"></a>

### [4] Client-controlled user id can create leave requests for another employee

| Field | Value |
| --- | --- |
| Severity | low |
| Confidence | high |
| Confidence rationale | The static path is direct: caller-controlled `user_id` is copied into state and then emitted as the `user_id` on the created leave request. |
| Category | Authorization bypass / IDOR |
| CWE | CWE-862, CWE-639 |
| Affected lines | agent_workflow/frontend/chat_app.py:92, agent_workflow/backend/agent/workflow.py:174-185, agent_workflow/backend/agent/tool_router.py:108-109, agent_workflow/backend/agent/tools.py:98-109 |

#### Summary

The leave-application path creates a `pending_approval` request using `state.user_id`, which originates from the Streamlit sidebar. Required-slot validation checks dates and days, but no control binds the request subject to an authenticated employee.

#### Root Cause

Leave requests should be created only for the authenticated employee or an explicitly authorized target. This path uses a client-editable field as that subject and validates only that business slots exist.

**Caller controls user id** — `agent_workflow/frontend/chat_app.py:91-92`

The request subject is editable in the UI.

```python
        selected_role = st.radio("身份", list(ROLE_OPTIONS.keys()), horizontal=True)
        user_id = st.text_input("用户编号", value="u001")
```

**Agent state stores supplied user id** — `agent_workflow/backend/agent/workflow.py:174-185`

`run_agent()` copies the supplied `user_id` into state.

```python
def run_agent(
    user_input: str,
    user_id: str = "u001",
    user_role: str = "employee",
    pending_state: AgentState | None = None,
    history: list[dict[str, str]] | None = None,
) -> AgentState:
    app = build_hr_agent_graph()
    initial_state: AgentState = {
        "user_input": user_input,
        "user_id": user_id,
        "user_role": user_role,
```

**Created request uses state user id** — `agent_workflow/backend/agent/tools.py:98-109`

The request object is created with `user_id` from state and status `pending_approval`.

```python
def create_leave_request_tool(state: AgentState) -> dict[str, Any]:
    user_id = state.get("user_id", "u001")
    slots = state.get("slots", {})
    return {
        "request_id": "LR-0001",
        "user_id": user_id,
        "leave_type": slots.get("leave_type", "年假"),
        "leave_days": slots.get("leave_days"),
        "leave_start_date": slots.get("leave_start_date"),
        "status": "pending_approval",
        "message": "请假申请已生成，等待主管审批。",
    }
```

#### Validation

The reviewed path shows the caller-controlled user id stored in state and copied into the returned leave request object. No code checks that the caller is allowed to create a request for that id.

Validation method: static source trace

**Agent state stores supplied user id** — `agent_workflow/backend/agent/workflow.py:174-185`

`run_agent()` copies the supplied `user_id` into state.

```python
def run_agent(
    user_input: str,
    user_id: str = "u001",
    user_role: str = "employee",
    pending_state: AgentState | None = None,
    history: list[dict[str, str]] | None = None,
) -> AgentState:
    app = build_hr_agent_graph()
    initial_state: AgentState = {
        "user_input": user_input,
        "user_id": user_id,
        "user_role": user_role,
```

**Router forwards full state** — `agent_workflow/backend/agent/tool_router.py:108-109`

The leave-creation handler receives the entire agent state.

```python
    elif tool_name == "create_leave_request_tool":
        result = tool.handler(state)
```

**Created request uses state user id** — `agent_workflow/backend/agent/tools.py:98-109`

The request object is created with `user_id` from state and status `pending_approval`.

```python
def create_leave_request_tool(state: AgentState) -> dict[str, Any]:
    user_id = state.get("user_id", "u001")
    slots = state.get("slots", {})
    return {
        "request_id": "LR-0001",
        "user_id": user_id,
        "leave_type": slots.get("leave_type", "年假"),
        "leave_days": slots.get("leave_days"),
        "leave_start_date": slots.get("leave_start_date"),
        "status": "pending_approval",
        "message": "请假申请已生成，等待主管审批。",
    }
```

Counterevidence and remaining uncertainty:
- The current request object is mock output and is not persisted in the reviewed code.

#### Dataflow

Streamlit `user_id` and leave slots -\> `run_agent()` state -\> `create_leave_request_tool(state)` -\> request object with supplied `user_id`.

- **Source:** caller-controlled user id and leave request slots

- **Sink:** created leave request object

- **Outcome:** request creation under another employee id

**Caller controls user id** — `agent_workflow/frontend/chat_app.py:91-92`

The request subject is editable in the UI.

```python
        selected_role = st.radio("身份", list(ROLE_OPTIONS.keys()), horizontal=True)
        user_id = st.text_input("用户编号", value="u001")
```

**Router forwards full state** — `agent_workflow/backend/agent/tool_router.py:108-109`

The leave-creation handler receives the entire agent state.

```python
    elif tool_name == "create_leave_request_tool":
        result = tool.handler(state)
```

**Created request uses state user id** — `agent_workflow/backend/agent/tools.py:98-109`

The request object is created with `user_id` from state and status `pending_approval`.

```python
def create_leave_request_tool(state: AgentState) -> dict[str, Any]:
    user_id = state.get("user_id", "u001")
    slots = state.get("slots", {})
    return {
        "request_id": "LR-0001",
        "user_id": user_id,
        "leave_type": slots.get("leave_type", "年假"),
        "leave_days": slots.get("leave_days"),
        "leave_start_date": slots.get("leave_start_date"),
        "status": "pending_approval",
        "message": "请假申请已生成，等待主管审批。",
    }
```

#### Reachability

A caller changes the sidebar user id to a target employee, provides a complete leave request in chat, and the tool returns a `pending_approval` request for that target id.

- **Attacker:** any user who can access the agent workflow UI

- **Entry point:** agent workflow leave-application prompt

- **Outcome:** request creation under another employee id

Preconditions:
- The caller can edit `user_id`
- The prompt includes required leave slots

#### Severity

**Low** — The repository implementation returns a mock request object rather than persisting to a real approval backend, so current impact is limited. If connected to real workflow state, this becomes an integrity issue for attendance and approval records.

Severity would rise if leave requests are persisted or submitted to approvers; it would fall if this code remains a non-production demonstration with no state-changing backend.

#### Remediation

Derive the leave-request subject from an authenticated principal. If delegated creation is needed, add server-side policy for allowed delegates and log the acting principal separately from the target employee.

Tests:
- Add a negative test where an employee tries to create a leave request with another employee id in client state.

Preventive controls:
- Separate acting principal from target subject in agent state.
- Require policy checks before all state-changing HR tools.

<a id="finding-5"></a>

### [5] Deploy job exposes registry password through docker login command arguments

| Field | Value |
| --- | --- |
| Severity | low |
| Confidence | high |
| Confidence rationale | The secret-handling difference is explicit in CI YAML: build uses `--password-stdin`, while deploy uses `-p $CI_REGISTRY_PASSWORD`. |
| Category | Secret exposure in process arguments |
| CWE | CWE-522 |
| Affected lines | .gitlab-ci.yml:86, ci_docker/.gitlab-ci.yml:70, .gitlab-ci.yml:59, ci_docker/.gitlab-ci.yml:43 |

#### Summary

The build jobs correctly use `docker login --password-stdin`, but the deployment jobs pass `CI_REGISTRY_PASSWORD` as `docker login -p` inside the remote SSH command. That exposes the registry secret in remote process arguments and potentially shell history, audit, or process-monitoring telemetry on the deployment host.

#### Root Cause

Registry credentials should not be placed in process arguments or remote shell command text. The deploy job regresses from the safer build-job pattern and exposes the secret where host-local observers may read process arguments or command telemetry.

**Deploy uses password argument** — `.gitlab-ci.yml:85-87`

The remote deploy command passes the registry password with `-p`.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
```

**Build job uses safer stdin pattern** — `.gitlab-ci.yml:59`

The build job shows the safer `--password-stdin` pattern already used elsewhere.

```yaml
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" -u "$CI_REGISTRY_USER" --password-stdin
```

#### Validation

The deployment command includes `-p $CI_REGISTRY_PASSWORD`, while build jobs use `echo ... | docker login ... --password-stdin`. No runtime process capture was performed in this read-only scan.

Validation method: static source trace

**Deploy uses password argument** — `.gitlab-ci.yml:85-87`

The remote deploy command passes the registry password with `-p`.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
```

**Duplicate deploy uses password argument** — `ci_docker/.gitlab-ci.yml:69-71`

The duplicate deploy job repeats the same `-p` pattern.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
```

**Build job uses safer stdin pattern** — `.gitlab-ci.yml:59`

The build job shows the safer `--password-stdin` pattern already used elsewhere.

```yaml
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" -u "$CI_REGISTRY_USER" --password-stdin
```

#### Dataflow

GitLab masked variable -\> remote SSH shell command -\> `docker login -p` argv -\> host process/audit visibility.

- **Source:** `CI_REGISTRY_PASSWORD`

- **Sink:** remote process arguments and command telemetry

- **Outcome:** registry credential disclosure

**Deploy uses password argument** — `.gitlab-ci.yml:85-87`

The remote deploy command passes the registry password with `-p`.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
```

**Duplicate deploy uses password argument** — `ci_docker/.gitlab-ci.yml:69-71`

The duplicate deploy job repeats the same `-p` pattern.

```yaml
      ssh "$DEPLOY_USER@$DEPLOY_HOST" "
        docker login $CI_REGISTRY -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD &&
        docker pull $IMAGE_LATEST &&
```

#### Reachability

During deployment, the remote host runs a `docker login` process whose argv contains the registry password. A local observer or audit pipeline that records command arguments can capture the secret.

- **Attacker:** deployment-host local user or log/audit observer

- **Entry point:** manual deploy job

- **Outcome:** registry credential disclosure

#### Severity

**Low** — The issue can disclose a registry credential to observers on the deployment host, but exploitation requires local observation/audit access to that host during deployment or access to captured command telemetry.

Severity would rise if the deployment host is shared, heavily monitored with broad log access, or the registry password has broad write privileges; it would fall if the credential is short-lived, narrowly scoped, and the remote host is single-tenant with restricted telemetry access.

#### Remediation

Use `docker login --password-stdin` in the remote deploy step as well. Pass the password over stdin or a protected secret store rather than as a command argument, and ensure deployment logs never echo the expanded remote command.

Tests:
- Add a CI lint check rejecting `docker login -p` or `--password` in repository CI files.

Preventive controls:
- Use short-lived least-privilege deploy tokens for registry pulls.
- Keep CI variables masked and protected.

<a id="finding-6"></a>

### [6] Workflow and dashboard pages render shared HR data without role filtering

| Field | Value |
| --- | --- |
| Severity | low |
| Confidence | high |
| Confidence rationale | The rendered tables and shared data sources are visible in source, and no filtering or authorization control appears on these page paths. |
| Category | Missing authorization / data exposure |
| CWE | CWE-862, CWE-200 |
| Affected lines | frontend/pages/3_Workflows.py:51, frontend/pages/3_Workflows.py:67-72, frontend/pages/4_File_Upload.py:77-78, frontend/pages/5_Dashboard.py:45-46, frontend/src/mock_data.py:13-18, frontend/src/mock_data.py:40-45 |

#### Summary

Several Streamlit pages render global leave, expense, approval, and candidate datasets directly from shared mock data. The pages do not filter by authenticated user, role, department, or manager relationship before rendering tables.

#### Root Cause

The UI should render records scoped to the authenticated principal and role. Instead, pages import global datasets and render them wholesale, so page access implies access to every record in the dataset.

**Workflow page renders shared tables** — `frontend/pages/3_Workflows.py:48-72`

The workflow page renders leave, expense, and combined approval datasets without a role or subject filter.

```python
        st.markdown("#### 请假记录")
        if not leave_result.ok:
            st.caption(leave_result.get("message", "服务暂未连接，已使用演示数据。"))
        st.dataframe(pd.DataFrame(leave_rows), use_container_width=True, hide_index=True)

with tab_expense:
    left, right = st.columns([1, 1])
    with left:
        st.markdown("#### 新建报销申请")
        expense_name = st.text_input("报销事项", value="办公用品")
        amount = st.number_input("报销金额", min_value=0.0, value=120.0, step=10.0)
        note = st.text_area("说明", value="办公用品采购")
        if st.button("提交报销申请", type="primary"):
            st.success("报销申请已提交，等待审批。")
            st.write(f"报销事项：{expense_name}")
            st.write(f"报销金额：{amount:.2f} 元")
            st.write(f"说明：{note}")
    with right:
        st.markdown("#### 报销记录")
        st.dataframe(pd.DataFrame(EXPENSE_REQUESTS), use_container_width=True, hide_index=True)

with tab_approval:
    st.markdown("#### 待处理审批")
    approval_df = pd.DataFrame(LEAVE_REQUESTS + EXPENSE_REQUESTS)
    st.dataframe(approval_df, use_container_width=True, hide_index=True)
```

**Upload page renders candidate dataset** — `frontend/pages/4_File_Upload.py:75-78`

The upload page displays the complete candidate table.

```python
with right:
    st.markdown("#### 评分结果示例")
    candidate_df = pd.DataFrame(CANDIDATES)
    st.dataframe(candidate_df, use_container_width=True, hide_index=True)
```

**Dashboard renders leave details** — `frontend/pages/5_Dashboard.py:45-46`

The dashboard page renders the leave dataframe directly.

```python
st.markdown("#### 明细数据")
st.dataframe(leave_df, use_container_width=True, hide_index=True)
```

**Shared mock HR records** — `frontend/src/mock_data.py:13-45`

The data source contains global leave, expense, and candidate records shared by the pages.

```python
LEAVE_REQUESTS = [
    {
        "id": "L-20260707-001",
        "applicant": "张同学",
        "type": "年假",
        "start": "2026-07-20",
        "days": 1,
        "status": "待主管审批",
    },
    {
        "id": "L-20260706-003",
        "applicant": "陈同学",
        "type": "事假",
        "start": "2026-07-18",
        "days": 0.5,
        "status": "已通过",
    },
    {
        "id": "L-20260706-002",
        "applicant": "王同学",
        "type": "年假",
        "start": "2026-07-16",
        "days": 2,
        "status": "被驳回",
    },
]

EXPENSE_REQUESTS = [
    {"id": "E-001", "name": "差旅报销", "amount": 320.0, "status": "待审批"},
    {"id": "E-002", "name": "办公用品", "amount": 89.5, "status": "已通过"},
]

CANDIDATES = [
```

#### Validation

The inspected Streamlit pages call `st.dataframe()` on complete shared datasets. No page-level role guard or row-level filter was found on these paths.

Validation method: static source trace

**Workflow page renders shared tables** — `frontend/pages/3_Workflows.py:48-72`

The workflow page renders leave, expense, and combined approval datasets without a role or subject filter.

```python
        st.markdown("#### 请假记录")
        if not leave_result.ok:
            st.caption(leave_result.get("message", "服务暂未连接，已使用演示数据。"))
        st.dataframe(pd.DataFrame(leave_rows), use_container_width=True, hide_index=True)

with tab_expense:
    left, right = st.columns([1, 1])
    with left:
        st.markdown("#### 新建报销申请")
        expense_name = st.text_input("报销事项", value="办公用品")
        amount = st.number_input("报销金额", min_value=0.0, value=120.0, step=10.0)
        note = st.text_area("说明", value="办公用品采购")
        if st.button("提交报销申请", type="primary"):
            st.success("报销申请已提交，等待审批。")
            st.write(f"报销事项：{expense_name}")
            st.write(f"报销金额：{amount:.2f} 元")
            st.write(f"说明：{note}")
    with right:
        st.markdown("#### 报销记录")
        st.dataframe(pd.DataFrame(EXPENSE_REQUESTS), use_container_width=True, hide_index=True)

with tab_approval:
    st.markdown("#### 待处理审批")
    approval_df = pd.DataFrame(LEAVE_REQUESTS + EXPENSE_REQUESTS)
    st.dataframe(approval_df, use_container_width=True, hide_index=True)
```

**Upload page renders candidate dataset** — `frontend/pages/4_File_Upload.py:75-78`

The upload page displays the complete candidate table.

```python
with right:
    st.markdown("#### 评分结果示例")
    candidate_df = pd.DataFrame(CANDIDATES)
    st.dataframe(candidate_df, use_container_width=True, hide_index=True)
```

**Dashboard renders leave details** — `frontend/pages/5_Dashboard.py:45-46`

The dashboard page renders the leave dataframe directly.

```python
st.markdown("#### 明细数据")
st.dataframe(leave_df, use_container_width=True, hide_index=True)
```

**Shared mock HR records** — `frontend/src/mock_data.py:13-45`

The data source contains global leave, expense, and candidate records shared by the pages.

```python
LEAVE_REQUESTS = [
    {
        "id": "L-20260707-001",
        "applicant": "张同学",
        "type": "年假",
        "start": "2026-07-20",
        "days": 1,
        "status": "待主管审批",
    },
    {
        "id": "L-20260706-003",
        "applicant": "陈同学",
        "type": "事假",
        "start": "2026-07-18",
        "days": 0.5,
        "status": "已通过",
    },
    {
        "id": "L-20260706-002",
        "applicant": "王同学",
        "type": "年假",
        "start": "2026-07-16",
        "days": 2,
        "status": "被驳回",
    },
]

EXPENSE_REQUESTS = [
    {"id": "E-001", "name": "差旅报销", "amount": 320.0, "status": "待审批"},
    {"id": "E-002", "name": "办公用品", "amount": 89.5, "status": "已通过"},
]

CANDIDATES = [
```

Counterevidence and remaining uncertainty:
- The repository data source is mock data and not a production database.

#### Dataflow

Shared mock data import -\> page dataframe construction -\> `st.dataframe()` render.

- **Source:** global HR/candidate datasets

- **Sink:** browser-rendered tables

- **Outcome:** cross-user HR and candidate data visibility

**Workflow page renders shared tables** — `frontend/pages/3_Workflows.py:48-72`

The workflow page renders leave, expense, and combined approval datasets without a role or subject filter.

```python
        st.markdown("#### 请假记录")
        if not leave_result.ok:
            st.caption(leave_result.get("message", "服务暂未连接，已使用演示数据。"))
        st.dataframe(pd.DataFrame(leave_rows), use_container_width=True, hide_index=True)

with tab_expense:
    left, right = st.columns([1, 1])
    with left:
        st.markdown("#### 新建报销申请")
        expense_name = st.text_input("报销事项", value="办公用品")
        amount = st.number_input("报销金额", min_value=0.0, value=120.0, step=10.0)
        note = st.text_area("说明", value="办公用品采购")
        if st.button("提交报销申请", type="primary"):
            st.success("报销申请已提交，等待审批。")
            st.write(f"报销事项：{expense_name}")
            st.write(f"报销金额：{amount:.2f} 元")
            st.write(f"说明：{note}")
    with right:
        st.markdown("#### 报销记录")
        st.dataframe(pd.DataFrame(EXPENSE_REQUESTS), use_container_width=True, hide_index=True)

with tab_approval:
    st.markdown("#### 待处理审批")
    approval_df = pd.DataFrame(LEAVE_REQUESTS + EXPENSE_REQUESTS)
    st.dataframe(approval_df, use_container_width=True, hide_index=True)
```

**Upload page renders candidate dataset** — `frontend/pages/4_File_Upload.py:75-78`

The upload page displays the complete candidate table.

```python
with right:
    st.markdown("#### 评分结果示例")
    candidate_df = pd.DataFrame(CANDIDATES)
    st.dataframe(candidate_df, use_container_width=True, hide_index=True)
```

**Dashboard renders leave details** — `frontend/pages/5_Dashboard.py:45-46`

The dashboard page renders the leave dataframe directly.

```python
st.markdown("#### 明细数据")
st.dataframe(leave_df, use_container_width=True, hide_index=True)
```

#### Reachability

A user who can open the workflow, upload, or dashboard pages receives shared HR/candidate tables without object-level filtering.

- **Attacker:** any user who can access the Streamlit frontend pages

- **Entry point:** workflow, upload, and dashboard pages

- **Outcome:** cross-user HR and candidate data visibility

#### Severity

**Low** — The exposed records are mock/demo data in the current repository, so current impact is limited. If these pages are switched to real HR data without adding authorization, the issue becomes broader cross-user data exposure.

Severity would rise if `LEAVE_REQUESTS`, `EXPENSE_REQUESTS`, or `CANDIDATES` are backed by real services; it would fall if the pages remain demo-only and are clearly disabled in production.

#### Remediation

Fetch data through backend APIs that apply role and object-level authorization, and render only rows allowed for the authenticated principal. Keep mock-wide tables behind a demo-only flag or clearly separate demo pages from production navigation.

Tests:
- Add tests that employee users see only their own leave/expense rows and managers see only authorized team rows.

Preventive controls:
- Require every page with HR data to declare its authorization policy.
- Add row-scope tests when replacing mock data with backend services.

<a id="finding-7"></a>

### [7] Client-controlled user id discloses another employees leave balance

| Field | Value |
| --- | --- |
| Severity | low |
| Confidence | high |
| Confidence rationale | The dataflow is direct in source: sidebar `user_id` becomes agent state, the router passes it to `query_leave_balance_tool()`, and the tool returns the balance for that key. |
| Category | Authorization bypass / IDOR |
| CWE | CWE-862, CWE-639 |
| Affected lines | agent_workflow/frontend/chat_app.py:92, agent_workflow/backend/agent/workflow.py:174-185, agent_workflow/backend/agent/tool_router.py:106-107, agent_workflow/backend/agent/tools.py:93-95 |

#### Summary

The leave-balance path uses the caller-controlled `user_id` from Streamlit state as the lookup key for `MOCK_LEAVE_BALANCE`. There is no object-level check that the requested balance belongs to the authenticated employee or an allowed subordinate.

#### Root Cause

Leave-balance access should be self-or-authorized-subject access. The implementation has no authenticated subject and uses the client-provided `user_id` as both request subject and lookup object.

**Caller controls user id** — `agent_workflow/frontend/chat_app.py:91-92`

The UI lets the caller edit the user identifier used by agent tools.

```python
        selected_role = st.radio("身份", list(ROLE_OPTIONS.keys()), horizontal=True)
        user_id = st.text_input("用户编号", value="u001")
```

**Agent stores supplied user id** — `agent_workflow/backend/agent/workflow.py:174-185`

`run_agent()` copies the supplied `user_id` into state.

```python
def run_agent(
    user_input: str,
    user_id: str = "u001",
    user_role: str = "employee",
    pending_state: AgentState | None = None,
    history: list[dict[str, str]] | None = None,
) -> AgentState:
    app = build_hr_agent_graph()
    initial_state: AgentState = {
        "user_input": user_input,
        "user_id": user_id,
        "user_role": user_role,
```

**Router passes state user id** — `agent_workflow/backend/agent/tool_router.py:106-107`

The leave-balance handler is invoked with `tool_args.user_id` or the state `user_id` fallback.

```python
    elif tool_name == "query_leave_balance_tool":
        result = tool.handler(tool_args.get("user_id", state.get("user_id", "u001")))
```

**Leave balance lookup uses supplied key** — `agent_workflow/backend/agent/tools.py:93-95`

The tool indexes leave balance data by the supplied user id and returns the result.

```python
def query_leave_balance_tool(user_id: str) -> dict[str, Any]:
    balance = MOCK_LEAVE_BALANCE.get(user_id, {"annual_leave_days": 0, "sick_leave_days": 0})
    return {"user_id": user_id, **balance}
```

#### Validation

The reviewed path shows `user_id` entering from Streamlit, being stored in agent state, and being used as the leave-balance dictionary key without a self/subordinate/admin check.

Validation method: static source trace

**Caller controls user id** — `agent_workflow/frontend/chat_app.py:91-92`

The UI lets the caller edit the user identifier used by agent tools.

```python
        selected_role = st.radio("身份", list(ROLE_OPTIONS.keys()), horizontal=True)
        user_id = st.text_input("用户编号", value="u001")
```

**Agent stores supplied user id** — `agent_workflow/backend/agent/workflow.py:174-185`

`run_agent()` copies the supplied `user_id` into state.

```python
def run_agent(
    user_input: str,
    user_id: str = "u001",
    user_role: str = "employee",
    pending_state: AgentState | None = None,
    history: list[dict[str, str]] | None = None,
) -> AgentState:
    app = build_hr_agent_graph()
    initial_state: AgentState = {
        "user_input": user_input,
        "user_id": user_id,
        "user_role": user_role,
```

**Router passes state user id** — `agent_workflow/backend/agent/tool_router.py:106-107`

The leave-balance handler is invoked with `tool_args.user_id` or the state `user_id` fallback.

```python
    elif tool_name == "query_leave_balance_tool":
        result = tool.handler(tool_args.get("user_id", state.get("user_id", "u001")))
```

**Leave balance lookup uses supplied key** — `agent_workflow/backend/agent/tools.py:93-95`

The tool indexes leave balance data by the supplied user id and returns the result.

```python
def query_leave_balance_tool(user_id: str) -> dict[str, Any]:
    balance = MOCK_LEAVE_BALANCE.get(user_id, {"annual_leave_days": 0, "sick_leave_days": 0})
    return {"user_id": user_id, **balance}
```

Counterevidence and remaining uncertainty:
- The current sink is mock data; no real HR leave database is present in this repository.

#### Dataflow

Streamlit `user_id` -\> `run_agent()` state -\> leave-balance router branch -\> `MOCK_LEAVE_BALANCE.get(user_id)` -\> agent response.

- **Source:** caller-controlled user id

- **Sink:** leave balance response

- **Outcome:** cross-user leave and sick-day disclosure

**Caller controls user id** — `agent_workflow/frontend/chat_app.py:91-92`

The UI lets the caller edit the user identifier used by agent tools.

```python
        selected_role = st.radio("身份", list(ROLE_OPTIONS.keys()), horizontal=True)
        user_id = st.text_input("用户编号", value="u001")
```

**Router passes state user id** — `agent_workflow/backend/agent/tool_router.py:106-107`

The leave-balance handler is invoked with `tool_args.user_id` or the state `user_id` fallback.

```python
    elif tool_name == "query_leave_balance_tool":
        result = tool.handler(tool_args.get("user_id", state.get("user_id", "u001")))
```

**Leave balance lookup uses supplied key** — `agent_workflow/backend/agent/tools.py:93-95`

The tool indexes leave balance data by the supplied user id and returns the result.

```python
def query_leave_balance_tool(user_id: str) -> dict[str, Any]:
    balance = MOCK_LEAVE_BALANCE.get(user_id, {"annual_leave_days": 0, "sick_leave_days": 0})
    return {"user_id": user_id, **balance}
```

#### Reachability

A caller changes the sidebar user id to another employee id and asks for leave balance. The router sends that id to the balance tool and the response contains the selected employee balance.

- **Attacker:** any user who can access the agent workflow UI

- **Entry point:** agent workflow chat sidebar

- **Outcome:** cross-user leave and sick-day disclosure

#### Severity

**Low** — The concrete consequence in this repository is disclosure of mock annual and sick-leave balances, which is lower impact than salary disclosure. The same missing object check would become more serious if the tool were wired to real HR leave balances.

Severity would rise if the leave-balance tool queried real employee data or was reachable from a public deployment; it would fall if the app remains a local-only demo with no sensitive records.

#### Remediation

Use an authenticated principal as the only subject source, and have leave-balance tools enforce self, manager-subordinate, or administrator policy before looking up a target employee. Do not accept a raw `user_id` from client state for sensitive HR lookup.

Tests:
- Add a test proving an employee cannot request a different employee leave balance by changing `user_id` in request state.

Preventive controls:
- Centralize authentication and object-level authorization before agent tool routing.
- Pass an immutable authenticated subject object into sensitive HR tools instead of raw client fields.

## Reviewed Surfaces

| Surface | Risk Area | Outcome | Notes |
| --- | --- | --- | --- |
| Agent workflow salary authorization | authorization / sensitive HR data | Reported | Client-provided role and user id reach salary authorization; reported as the salary data exposure finding. Evidence: artifacts/02_discovery/agent_workflow_file_review_report.md, artifacts/05_findings/CS-AW-001/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| Agent workflow leave-balance lookup | authorization / object access | Reported | Client-provided user id is used as the leave-balance lookup key. Evidence: artifacts/02_discovery/agent_workflow_file_review_report.md, artifacts/05_findings/CS-AW-002/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| Agent workflow leave request creation | authorization / state change | Reported | Client-provided user id is copied into the created leave request object. Evidence: artifacts/02_discovery/agent_workflow_file_review_report.md, artifacts/05_findings/CS-AW-003/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| Frontend demo login and role switching | authentication / authorization | Reported | Frontend-controlled role switching was merged into the agent identity and deployment exposure findings. Evidence: artifacts/02_discovery/finding_discovery_report.md, artifacts/05_findings/FE-FRONTEND-AUTH-001/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| Frontend workflow, upload, and dashboard data tables | data exposure | Reported | Global mock HR/candidate datasets are rendered without role or object filtering. Evidence: artifacts/02_discovery/finding_discovery_report.md, artifacts/05_findings/FE-FRONTEND-DATA-004/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| GitLab remote SSH deploy command | CI/CD command injection | Reported | Unquoted deployment variables enter the remote shell command. Evidence: artifacts/02_discovery/finding_discovery_report.md, artifacts/05_findings/FR-CICD-001/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| GitLab remote docker login secret handling | secret exposure | Reported | The deploy job uses `docker login -p` with the registry password, while build uses `--password-stdin`. Evidence: artifacts/02_discovery/finding_discovery_report.md, artifacts/05_findings/FR-CICD-002/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| Docker and GitLab Streamlit deployment | public exposure / missing auth | Reported | Dockerfile, compose, and CI publish Streamlit on host port `8501`. Evidence: artifacts/02_discovery/finding_discovery_report.md, artifacts/05_findings/FR-CICD-003/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| Frontend API object-access calls | backend authorization | Needs follow-up | Frontend calls include user ids and approval actions, but corresponding backend endpoint implementations are absent from this repository. Evidence: artifacts/05_findings/FE-FRONTEND-BOLA-002/candidate_ledger.jsonl, artifacts/05_findings/FE-FRONTEND-AUTHZ-003/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| RAG file loader and upload/import reachability | path traversal / file parsing | Needs follow-up | RAG loader helpers lack path containment, but reviewed upload pages only display metadata and do not feed attacker-controlled paths into the loader. Evidence: artifacts/05_findings/RAG-FILE-001/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| RAG parsing, chunking, and retrieval resource bounds | denial of service | Needs follow-up | Unbounded parsing/splitting was observed but not reachable from an attacker-controlled upload/import path in the current app. Evidence: artifacts/05_findings/RAG-DOS-001/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| Container default root user | container hardening | Rejected | No host mounts, docker socket, privileged mode, or capability additions were found, so root-in-container was treated as hardening rather than an independent vulnerability. Evidence: artifacts/05_findings/FR-CICD-004/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| Floating Python dependencies without hashes | supply chain hygiene | Rejected | Requirements are loosely pinned, but no VCS/URL/path dependency, extra package index, suspicious package, or concrete advisory evidence was present. Evidence: artifacts/05_findings/FR-CICD-005/candidate_ledger.jsonl, artifacts/03_coverage/reviewed_surfaces.md |
| Repository source-like file worklist | coverage accounting | No issue found | The 38-row worklist was reviewed by focused workers; non-promoted rows were closed in the work ledger or candidate ledgers. Evidence: artifacts/02_discovery/rank_input.jsonl, artifacts/02_discovery/deep_review_input.jsonl, artifacts/02_discovery/work_ledger.jsonl, artifacts/02_discovery/raw_candidates.jsonl, artifacts/03_coverage/reviewed_surfaces.md |

## Open Questions And Follow Up

- When backend API endpoints for leave, approvals, or agent chat are added, verify they ignore client-supplied user ids and authorize every object access server-side.
  - Follow-up prompt: Run a scoped Codex Security scan on the backend API implementation for leave, approval, and agent chat endpoints once those files exist, focusing on object-level authorization and client-supplied identity.
- Before wiring uploads into RAG loaders, validate path containment, file size limits, parser limits, and safe temporary storage.
  - Follow-up prompt: Run a scoped Codex Security scan on rag/ and the upload-to-RAG integration path, focusing on path traversal, parser resource exhaustion, and unsafe file type handling.
- Frontend object-access and approval API calls could not be validated server-side because corresponding backend endpoint implementations are absent from this repository.
  - Follow-up prompt: Review deferred unit deferred_frontend_backend_api_authorization and close its stated proof gap. Paths: frontend/src/api.py, frontend/pages/3_Workflows.py. Surfaces: surface_frontend_api_backends_absent.
- RAG loader path containment and resource-bound checks need follow-up once an upload/import path invokes the loader with user-controlled files.
  - Follow-up prompt: Review deferred unit deferred_rag_loader_reachability and close its stated proof gap. Paths: rag/, frontend/pages/4_File_Upload.py. Surfaces: surface_rag_loader_paths, surface_rag_resource_bounds.
