$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$dotenv = Join-Path $repoRoot '.env'

if (-not (Test-Path -LiteralPath $python)) {
  throw "RAG environment not found. Create ml\RAG_PROJECT\.venv and install ml\RAG_PROJECT\requirements.txt first."
}
if (-not (Test-Path -LiteralPath $dotenv)) { throw 'Project .env is missing.' }

foreach ($line in Get-Content -LiteralPath $dotenv) {
  if ($line -match '^\s*(GROQ_API_KEY|CPLANT_RAG_TOKEN)\s*=\s*(.*)\s*$') {
    $value = $Matches[2].Trim().Trim('"').Trim("'")
    [Environment]::SetEnvironmentVariable($Matches[1], $value, 'Process')
  }
}
if (-not $env:CPLANT_RAG_TOKEN) { throw 'CPLANT_RAG_TOKEN is missing from the project .env file.' }

Set-Location -LiteralPath (Join-Path $repoRoot 'ml')
& $python -m waitress --listen=0.0.0.0:5001 RAG_PROJECT.cplant_api:app
