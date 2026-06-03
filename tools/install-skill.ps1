[CmdletBinding()]
param(
    [string]$Destination = (Join-Path $HOME ".codex\skills\cn-social-research"),
    [switch]$SkipNpmInstall
)

$ErrorActionPreference = "Stop"

$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$source = [System.IO.Path]::GetFullPath((Join-Path $projectRoot "skill\cn-social-research"))
$destinationPath = [System.IO.Path]::GetFullPath($Destination)
$skillsRoot = [System.IO.Path]::GetFullPath((Join-Path $HOME ".codex\skills"))

if (-not $destinationPath.StartsWith($skillsRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Destination must stay inside $skillsRoot"
}

if (-not (Test-Path -LiteralPath (Join-Path $source "SKILL.md"))) {
    throw "Skill source is missing: $source"
}

if (Test-Path -LiteralPath $destinationPath) {
    Remove-Item -LiteralPath $destinationPath -Recurse -Force
}

New-Item -ItemType Directory -Force -Path $destinationPath | Out-Null
Get-ChildItem -LiteralPath $source -Force |
    Where-Object { $_.Name -notin @("node_modules", ".npm-cache", "__pycache__") } |
    ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination $destinationPath -Recurse -Force
}

if (-not $SkipNpmInstall) {
    Push-Location $destinationPath
    try {
        $env:npm_config_cache = ".npm-cache"
        npm install
    }
    finally {
        Pop-Location
    }
}

Write-Host "Installed cn-social-research to $destinationPath"
