# Reviewed Surfaces

| Surface | Risk Area | Outcome | Notes |
| --- | --- | --- | --- |
| Agent workflow salary authorization | authorization / sensitive HR data | Reported | Client-provided role and user id reach salary authorization; reported as the salary data exposure finding. |
| Agent workflow leave-balance lookup | authorization / object access | Reported | Client-provided user id is used as the leave-balance lookup key. |
| Agent workflow leave request creation | authorization / state change | Reported | Client-provided user id is copied into the created leave request object. |
| Frontend demo login and role switching | authentication / authorization | Reported | Frontend-controlled role switching was merged into the agent identity and deployment exposure findings. |
| Frontend workflow, upload, and dashboard data tables | data exposure | Reported | Global mock HR/candidate datasets are rendered without role or object filtering. |
| GitLab remote SSH deploy command | CI/CD command injection | Reported | Unquoted deployment variables enter the remote shell command. |
| GitLab remote docker login secret handling | secret exposure | Reported | The deploy job uses `docker login -p` with the registry password, while build uses `--password-stdin`. |
| Docker and GitLab Streamlit deployment | public exposure / missing auth | Reported | Dockerfile, compose, and CI publish Streamlit on host port `8501`. |
| Frontend API object-access calls | backend authorization | Needs follow-up | Frontend calls include user ids and approval actions, but corresponding backend endpoint implementations are absent from this repository. |
| RAG file loader and upload/import reachability | path traversal / file parsing | Needs follow-up | RAG loader helpers lack path containment, but reviewed upload pages only display metadata and do not feed attacker-controlled paths into the loader. |
| RAG parsing, chunking, and retrieval resource bounds | denial of service | Needs follow-up | Unbounded parsing/splitting was observed but not reachable from an attacker-controlled upload/import path in the current app. |
| Container default root user | container hardening | Rejected | No host mounts, docker socket, privileged mode, or capability additions were found, so root-in-container was treated as hardening rather than an independent vulnerability. |
| Floating Python dependencies without hashes | supply chain hygiene | Rejected | Requirements are loosely pinned, but no VCS/URL/path dependency, extra package index, suspicious package, or concrete advisory evidence was present. |
| Repository source-like file worklist | coverage accounting | No issue found | The 38-row worklist was reviewed by focused workers; non-promoted rows were closed in the work ledger or candidate ledgers. |
