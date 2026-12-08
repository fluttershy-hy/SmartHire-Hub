$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

docker build -t zhiqi-yunshu:latest .
docker images zhiqi-yunshu:latest
