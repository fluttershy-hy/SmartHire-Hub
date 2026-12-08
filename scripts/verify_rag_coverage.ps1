param(
    [string]$Python = ".\.venv\Scripts\python.exe"
)

$ErrorActionPreference = "Stop"
$previousDashScopeKey = $env:DASHSCOPE_API_KEY
$previousOpenAIKey = $env:OPENAI_API_KEY

try {
    # The quality gate must be deterministic and must not call paid external APIs.
    $env:DASHSCOPE_API_KEY = ""
    $env:OPENAI_API_KEY = ""

    & $Python -m coverage erase
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & $Python -m coverage run --rcfile=.coveragerc-rag -m pytest -q rag/test_rag.py rag/test_quality_gate.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & $Python -m coverage report --rcfile=.coveragerc-rag
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & $Python -m coverage xml --rcfile=.coveragerc-rag
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & $Python -m coverage html --rcfile=.coveragerc-rag
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "RAG coverage gate passed. Reports: coverage-rag.xml and htmlcov-rag/index.html"
}
finally {
    $env:DASHSCOPE_API_KEY = $previousDashScopeKey
    $env:OPENAI_API_KEY = $previousOpenAIKey
}
