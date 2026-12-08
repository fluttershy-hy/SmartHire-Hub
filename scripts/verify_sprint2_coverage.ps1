param(
    [string]$Python = ".\.venv\Scripts\python.exe"
)

$ErrorActionPreference = "Stop"

& $Python -m coverage erase
& $Python -m coverage run -m unittest frontend.tests.test_frontend_ci frontend.tests.test_personalized_interview_questions
& $Python -m coverage run --append -m unittest agent_workflow.backend.agent.test_api agent_workflow.backend.agent.test_llm_intent_classifier
& $Python -m coverage report
& $Python -m coverage xml
& $Python -m coverage html

Write-Host "Coverage reports generated: coverage.xml and htmlcov/index.html"
