[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$skillRoot = Join-Path $projectRoot "skill\cn-social-research"

$required = @(
    "SKILL.md",
    "agents\openai.yaml",
    "package.json",
    "scripts\xhs_playwright_search.js",
    "scripts\xhs_playwright_read.js",
    "scripts\evidence_ledger.py",
    "scripts\render_report.py",
    "vendor\XiaohongshuSkills\scripts\chrome_launcher.py",
    "vendor\XiaohongshuSkills\scripts\cdp_publish.py"
)

foreach ($relativePath in $required) {
    $fullPath = Join-Path $skillRoot $relativePath
    if (-not (Test-Path -LiteralPath $fullPath)) {
        throw "Missing required file: $fullPath"
    }
}

node --check (Join-Path $skillRoot "scripts\xhs_playwright_search.js")
node --check (Join-Path $skillRoot "scripts\xhs_playwright_read.js")
python -m py_compile (Join-Path $skillRoot "scripts\evidence_ledger.py")
python -m py_compile (Join-Path $skillRoot "scripts\render_report.py")

Write-Host "Smoke test passed."
