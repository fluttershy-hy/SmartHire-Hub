# Resume Agent API integration

This FastAPI service is the internal HTTP boundary between the Java HR backend
and the Python resume Agent. It runs separately from the Streamlit UI.

## Start the Agent

Run this command from the repository root:

```powershell
.\.venv\Scripts\uvicorn.exe agent_workflow.backend.agent.api:app --host 0.0.0.0 --port 8000
```

For the Docker development stack, start the `resume-agent` service defined in
`docker-compose.yml`. Its health endpoint is `GET /health`.

Interactive contract documentation is available at `http://localhost:8000/docs`.

## Java backend contract

The Java `ResumeAgentClient` calls the following endpoints. The defaults are
configured with `RESUME_AGENT_PARSE_URL` and `RESUME_AGENT_EXPLAIN_URL` in the
Spring backend.

| Java call | Agent endpoint | Responsibility |
| --- | --- | --- |
| `parseResume` | `POST /agent/resume/parse` | Extract resume-grounded, structured facts. |
| `explainResume` | `POST /agent/resume/explain` | Explain the Java backend's existing score. |

The parse request must include `jobId`, `candidateId`, `jobTitle`,
`jobDescription`, and `resumeText`. The response always returns the unchanged
`candidateId` plus the fields in `ResumeParseResultDTO`.

The explanation request includes the backend-owned `scoreResult`. The Agent
returns only `candidateId`, `recommendationReason`, `riskNotes`, and
`interviewSuggestions`. It must not return `finalScore`, `screeningStatus`,
`rank`, or any protected personal attributes.

## Deployment configuration

When the Java backend and Agent run on different hosts, set the full URLs in
the Java service environment:

```text
RESUME_AGENT_PARSE_URL=http://<agent-host>:8000/agent/resume/parse
RESUME_AGENT_EXPLAIN_URL=http://<agent-host>:8000/agent/resume/explain
```

Keep the Java backend responsible for persistence, scoring, and the final
screening decision. The Agent is limited to extraction and explanation.
