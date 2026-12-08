# Project Documentation Index

This folder contains project-facing documentation, integration notes, deployment notes, and reports.

AI working rules and team boundaries live in the root `.agent/` folder. Start there before editing code:

```text
.agent/AGENTS.md
```

## Documentation Map

| File | Purpose |
| --- | --- |
| `.agent/AGENTS.md` | AI entry guide and required read order |
| `.agent/architecture.md` | ownership, runtime shape, and integration boundaries |
| `.agent/conventions.md` | coding, API, UI, verification, and commit rules |
| `.agent/resume-agent-constraints.md` | resume Agent contract and scoring authority boundary |
| `.agent/decisions.md` | technical decision record |
| `.agent/progress.md` | current progress, known issues, and next steps |
| `docs/devops.md` | local run, Docker, and CI/CD notes |
| `docs/feature_gap_report.md` | feature test and gap report |
| `docs/feature-gap-import.md` | import-flow feature gap report for JD, resume, RAG, and database import |
| `docs/integration_checklist.md` | frontend/backend/Agent integration checklist |
| `docs/sprint2-刘新宇AI反思日志.md` | 刘新宇的 Sprint 2 AI 使用记录、反思与验收核对清单 |
| `docs/sprint2-殷嘉忆代码审查.md` | 殷嘉忆对刘新宇前端代码的 Sprint 2 Review 记录 |
| `docs/sprint2-殷嘉忆AI反思日志.md` | 殷嘉忆的 Sprint 2 AI 使用记录、反思与验收核对清单 |
| `docs/sprint2-刘新宇代码审查.md` | 刘新宇对殷嘉忆相关代码的 Sprint 2 Review 记录 |
| `docs/sprint2_coverage_report.md` | Sprint 2 核心函数覆盖率范围、结果与复现方式 |
| `docs/superpowers/plans/` | implementation plans created during prior work |

## Duplication Rule

Do not duplicate AI rules in `docs/`.

If a rule affects how AI agents modify the repository, put it under `.agent/`.
If a document explains how to run, demo, test, deploy, or hand off the project, keep it under `docs/`.
