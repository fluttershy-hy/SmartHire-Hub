# CI/CD, Docker, Deploy Scripts, Health/Smoke, Requirements File Review

Scope reviewed in full: `.gitlab-ci.yml`, `ci_docker/.gitlab-ci.yml`, `Dockerfile`, `docker-compose.yml`, `ci_docker/Dockerfile`, `ci_docker/docker-compose.yml`, root/frontend/agent_workflow/ci_docker `requirements.txt`, and scripts under `scripts/` named in the worker prompt.

Reportable candidates:

- `FR-CICD-001`: unquoted CI variables are interpolated into the remote SSH deployment shell command.
- `FR-CICD-002`: registry password is passed to remote `docker login` with `-p`, exposing it to process/audit surfaces on the deployment host.
- `FR-CICD-003`: production/compose deployment publishes an unauthenticated Streamlit HR app on `0.0.0.0:8501`.

Suppressed candidates:

- `FR-CICD-004`: containers run as root, but reviewed deployment files do not mount host paths, Docker socket, privileged mode, or extra capabilities; hardening issue only in this shard.
- `FR-CICD-005`: floating dependency ranges lack hashes, but local review found no package-specific advisory evidence or high-risk dependency source such as VCS/URL/local path/extra index.

Supporting counterevidence:

- `.dockerignore` excludes `.env` and `.streamlit/secrets.toml`, reducing image-context secret leakage.
- Healthcheck uses a fixed localhost URL, not attacker-controlled SSRF input.
- PowerShell helper scripts use fixed docker/venv commands; `setup_env.ps1` uses the call operator for a local Python command and was not treated as shell injection.
