[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$repositoryRoot = Split-Path -Parent $PSScriptRoot
$launcherRoot = Join-Path $repositoryRoot 'apps\launcher'
$outputDirectory = Join-Path $repositoryRoot 'dist'
$outputFile = Join-Path $outputDirectory 'ProofLayer.exe'

Push-Location $launcherRoot
try {
    cargo build --release --locked
    if ($LASTEXITCODE -ne 0) {
        throw "Cargo failed with exit code $LASTEXITCODE."
    }
} finally {
    Pop-Location
}

New-Item -ItemType Directory -Path $outputDirectory -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $launcherRoot 'target\release\prooflayer-launcher.exe') `
    -Destination $outputFile -Force

$artifact = Get-Item -LiteralPath $outputFile
Write-Host "Built $($artifact.FullName) ($([Math]::Round($artifact.Length / 1MB, 2)) MiB)"
