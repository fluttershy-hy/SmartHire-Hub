# Integration Checklist

Use this checklist when frontend, backend, and Agent/RAG work are being connected.

## 1. Ownership Check

Before changing files, confirm the owner:

| Area | Owner | Typical paths |
| --- | --- | --- |
| Streamlit UI | Frontend | `frontend/` |
| Spring Boot APIs | Backend | `backend/` |
| Agent workflow | Agent/RAG | `agent_workflow/` |
| RAG knowledge retrieval | Agent/RAG | `rag/` |
| Runbooks and records | Docs/Test | `docs/` |
| AI rules and boundaries | Shared | `.agent/` |

Do not cross boundaries without explicit approval.

## 2. Backend Readiness

Backend owner should provide:

- [ ] startup command
- [ ] Java and Maven requirements
- [ ] `application.yml` example without secrets
- [ ] MySQL schema SQL
- [ ] seed data SQL
- [ ] Swagger URL
- [ ] list of implemented endpoints
- [ ] sample success response
- [ ] sample failure response

Expected local backend:

```text
http://localhost:8081
```

Health/API docs check:

```powershell
Invoke-WebRequest -UseBasicParsing -Uri http://localhost:8081/v3/api-docs -TimeoutSec 5
```

## 3. API Contract Check

Every integrated backend API should return:

```json
{
  "code": 200,
  "message": "success",
  "data": {}
}
```

New public fields should use camelCase:

```text
candidateName
targetPosition
matchScore
interviewTime
```

Frontend should record any mismatch before adapting code.

## 4. Priority API List

```text
POST /api/user/login
POST /api/resume/upload
GET  /api/resume/list
GET  /api/resume/detail/{resumeId}
POST /api/resume/score
POST /api/resume/match
POST /api/interview/schedule
GET  /api/dashboard/recruitment
POST /api/agent/chat
```

If backend uses a different path, agree on one canonical contract before the frontend adapts.

## 5. Frontend Integration Steps

- [ ] Confirm Swagger fields.
- [ ] Add or adjust wrapper in `frontend/src/api.py`.
- [ ] Keep page imports from `src.api`.
- [ ] Preserve local fallback when the backend is unavailable.
- [ ] Ensure user-facing errors are friendly.
- [ ] Add or update frontend tests.
- [ ] Run verification commands.

Minimum frontend checks:

```powershell
.venv\Scripts\python.exe -m compileall -q frontend frontend\pages frontend\src
.venv\Scripts\python.exe -m unittest frontend.tests.test_frontend_ci
```

## 6. Agent/RAG Integration Steps

- [ ] Confirm Agent input/output contract.
- [ ] Confirm RAG dependencies are installed.
- [ ] Confirm PDF knowledge files load.
- [ ] Confirm RAG answers include sources.
- [ ] Confirm Agent fallback is safe when RAG or model calls fail.

Suggested checks:

```powershell
.venv\Scripts\python.exe -m compileall -q agent_workflow\backend rag scripts
.venv\Scripts\python.exe scripts\smoke_test.py
```

## 7. Demo Acceptance

A demo-ready build should show:

- [ ] frontend starts at `http://localhost:8501`
- [ ] login page does not crash when backend is unavailable
- [ ] resume upload page keeps friendly fallback
- [ ] AI chat returns structured content or fallback
- [ ] candidate scoring page renders without raw debug output
- [ ] interview scheduling flow shows result or friendly fallback
- [ ] dashboard renders without backend data
- [ ] no raw traceback appears in the UI

## 8. Failure Record Template

When integration fails, record:

```text
Date:
Owner:
Endpoint or page:
Command or action:
Expected:
Actual:
Evidence:
Likely owner:
Next action:
```
