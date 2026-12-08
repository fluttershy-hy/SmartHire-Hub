# Codex Security Threat Model: 2024-se-49

## Overview

This repository implements a course/project prototype for an enterprise HR Agent platform. The primary runtime surfaces are a Streamlit frontend under `frontend/`, an agent workflow under `agent_workflow/backend/agent/`, a lightweight RAG subsystem under `rag/`, bundled policy documents under `rag/knowledge/`, and deployment/CI assets such as `Dockerfile`, `docker-compose.yml`, `.gitlab-ci.yml`, and `scripts/`.

The product intent is privacy-sensitive: employees ask about leave, salary, attendance, and policy documents; HR users upload or review job descriptions and resumes; manager/admin roles view approvals, dashboards, or global data. Even if the current implementation is partly mocked, the code models workflows that would handle employee PII, salary data, candidate resumes, policy documents, and role-dependent business actions. Security review should therefore treat authentication state, role checks, file upload handling, RAG document parsing, prompt/tool routing, and deployment secrets as the most important repository-wide areas.

## Threat Model, Trust Boundaries, and Assumptions

Actors and privileges:

- Employee users should only access their own leave, salary, attendance, and application records.
- HR users should access recruitment and candidate/resume workflows, not arbitrary employee salary or admin configuration unless explicitly authorized.
- Managers should access approval workflows for their own subordinates.
- Admin users may access dashboards and global configuration, but admin operations should still be auditable and protected.
- Developers/operators control source code, environment variables, CI variables, Docker deployment scripts, and local knowledge-base contents.

Primary trust boundaries:

- Browser/user input to Streamlit pages in `frontend/pages/` and `frontend/app.py`.
- UI session state and selected role/user identity to frontend API wrappers in `frontend/src/`.
- Frontend API wrappers to the agent workflow entrypoint `agent_workflow/backend/agent/workflow.py`.
- Agent intent recognition and slot filling to tool routing and tool execution in `agent_workflow/backend/agent/tool_router.py` and `tools.py`.
- RAG queries and uploaded/loaded documents to PDF/text parsing, chunking, vector retrieval, and answer assembly in `rag/`.
- Local `.env` and process environment variables to model/embedding providers configured in `rag/rag_config.py`.
- CI/CD variables and GitLab runner context to image build, registry push, SSH deployment, and runtime container environment.

Attacker-controlled inputs include Streamlit text fields, chat prompts, role/user selections if the UI trusts client-side state, uploaded documents, resume/JD text, policy-query text, file names/metadata, and any data that can enter future HTTP API endpoints described in the docs. Operator-controlled inputs include `.env`, CI variables, deployment host/user/private key, Docker compose settings, and the policy document corpus. Developer-controlled inputs include source code, requirements, tests, and scripts.

Important assumptions for severity calibration:

- The current repository appears to be a local/course prototype with mocked data in several places. A vulnerability is most severe when it would survive replacement of mocks with real HR data or when the current code already exposes realistic local secrets/files.
- A role shown in Streamlit UI is not a security boundary by itself. Authorization must be enforced in shared backend/tool code before sensitive data access or workflow actions.
- RAG output should not be treated as authoritative for access control. Retrieval and generated answers need source scoping, role checks, and safe handling of malicious documents.
- Uploaded documents, PDFs, and resumes are untrusted content even when used in HR workflows.
- CI/CD and deployment scripts are privileged operational surfaces because they can expose registry credentials, SSH keys, deployment hosts, or production configuration.

## Attack Surface, Mitigations, and Attacker Stories

Main attack surfaces:

- Login and identity selection in `frontend/pages/1_Login.py` and shared state in `frontend/src/state.py`.
- Chat and agent calls in `frontend/pages/2_AI_Chat.py`, `frontend/src/api.py`, and `agent_workflow/backend/agent/workflow.py`.
- Permission checks and tool routing in `agent_workflow/backend/agent/intent_recognizer.py`, `tool_router.py`, and `tools.py`.
- Leave, salary, resume, dashboard, workflow, and upload pages under `frontend/pages/`.
- RAG loading, splitting, retrieval, and local vector storage in `rag/loader.py`, `splitter.py`, `retriever.py`, and `vector_store.py`.
- PDF/DOCX/TXT corpus files under `rag/knowledge/` and any future upload destination.
- Environment and API provider configuration in `rag/rag_config.py` and `.env` loading.
- Docker, Compose, CI, and PowerShell helper scripts that build, run, health-check, smoke-test, and deploy the application.

Existing mitigations and review anchors:

- The documented architecture explicitly calls out role-based access checks before sensitive tool calls.
- The agent workflow separates intent recognition, permission checking, required-slot checking, routing, tool execution, and answer generation.
- The RAG module is local/lightweight in this repository and does not require a network vector database for basic retrieval.
- The Dockerfile and scripts provide repeatable local runtime entry points, which helps make runtime surfaces identifiable.

Realistic attacker stories:

- A normal employee manipulates client-side role or user ID state to ask for another employee's salary, leave balance, or application data.
- A user crafts a chat prompt that causes the agent to route to a privileged tool or reveal data outside the user's role.
- A malicious resume, JD, or policy document injects instructions into RAG context so the agent ignores access rules, reveals hidden prompts, or fabricates policy answers.
- A malicious upload uses path traversal, large files, unsupported parser behavior, or crafted PDFs/DOCX files to read/write unintended local files or exhaust resources.
- A CI/CD or deployment misconfiguration leaks API keys, registry tokens, SSH private keys, or runtime `.env` values.
- An unauthenticated or weakly authenticated future HTTP endpoint performs state-changing actions such as leave creation or workflow approval without server-side authorization.

Out-of-scope or lower-realism attacker stories:

- Kernel/container escape from parsing libraries is outside this repository unless the code disables sandboxing, runs parsers with excessive privilege, or uses unsafe subprocess calls.
- Direct compromise of GitLab, Docker, DashScope/OpenAI-compatible providers, or deployment hosts is outside repository scope, though leaked credentials or unsafe scripts in this repo remain in scope.
- Pure UI spoofing with no data or state impact is usually low severity unless it enables credential theft or unauthorized workflow action.

## Severity Calibration (Critical, High, Medium, Low)

Critical findings would include unauthenticated or employee-level access to all salary/PII records; arbitrary file read/write or command execution through upload/RAG parsing or deployment scripts; CI/CD secret exfiltration from repository-controlled configuration; or a workflow path that lets a low-privileged user approve HR actions for arbitrary users in a production-like deployment.

High findings would include broken server/tool-side authorization for salary, leave, candidate, or approval data; prompt/tool injection that reliably triggers privileged tool execution or cross-user data disclosure; path traversal in uploads or knowledge-base ingestion; unsafe deserialization or subprocess execution reachable from user-controlled files/text; or deployment configuration that exposes the Streamlit app or secrets without authentication.

Medium findings would include user-controllable role/session confusion limited to mock or demo data; stored or reflected script/HTML injection in Streamlit-rendered markdown where impact is limited by Streamlit escaping or local-only use; denial of service through oversized document parsing or unbounded retrieval; leakage of non-secret internal paths/configuration; or weak auditability for sensitive workflow decisions.

Low findings would include missing hardening headers in a local Streamlit prototype, verbose error messages without secret disclosure, documentation drift around intended auth rules, dependency hygiene issues without known exploitable paths, and test-only or developer-only weaknesses that do not cross a real trust boundary.
