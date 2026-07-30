[CmdletBinding()]
param(
    [switch]$SkipBuildChecks
)

$ErrorActionPreference = 'Stop'
$repositoryRoot = Split-Path -Parent $PSScriptRoot
$failures = [System.Collections.Generic.List[string]]::new()

function Add-Failure {
    param([Parameter(Mandatory)][string]$Message)
    $failures.Add($Message)
    Write-Host "[FAIL] $Message" -ForegroundColor Red
}

function Add-Pass {
    param([Parameter(Mandatory)][string]$Message)
    Write-Host "[ OK ] $Message" -ForegroundColor Green
}

Push-Location $repositoryRoot
try {
    $requiredFiles = @(
        'LICENSE',
        'NOTICE',
        'README.md',
        'SECURITY.md',
        'CODE_OF_CONDUCT.md',
        'CONTRIBUTING.md',
        'GOVERNANCE.md',
        'THREAT_MODEL.md',
        'SUPPORT.md',
        'AGENTS.md',
        '.gitignore',
        '.dockerignore',
        '.env.example'
    )
    foreach ($requiredFile in $requiredFiles) {
        if (-not (Test-Path -LiteralPath $requiredFile -PathType Leaf)) {
            Add-Failure "Required open-source file is missing: $requiredFile"
        }
    }

    $candidateFiles = @(
        git ls-files --cached --others --exclude-standard |
            Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) }
    )
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not enumerate publishable Git files.'
    }

    $sensitiveNamePattern =
        '(?i)(^|/)(\.env($|\.)|\.envrc$|\.npmrc$|\.pypirc$|\.netrc$|' +
        'id_(rsa|ed25519)$|credentials?($|[._-])|secrets?($|[._-])|' +
        'service-account|terraform\.tfstate)|\.(pem|key|p12|pfx|kdbx|jks|keystore|' +
        'tfvars|sqlite3?|db)$'
    $binaryExtensions = @(
        '.exe', '.dll', '.png', '.jpg', '.jpeg', '.gif', '.ico', '.pdf', '.zip',
        '.gz', '.woff', '.woff2'
    )
    $workspacePatterns = @(
        [regex]::Escape($repositoryRoot),
        [regex]::Escape($repositoryRoot.Replace('\', '/'))
    )
    $windowsHomeDirectory = 'Use' + 'rs'
    $unixHomeDirectory = 'ho' + 'me'
    $homePathPattern =
        "(?i)([A-Z]:\\$windowsHomeDirectory\\[^\\/\s]+|/$windowsHomeDirectory/[^/\s]+|/$unixHomeDirectory/[^/\s]+)"
    $secretPatterns = @(
        '-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
        ('AK' + 'IA[0-9A-Z]{16}'),
        ('github' + '_pat_[A-Za-z0-9_]{20,}'),
        ('gh' + '[pousr]_[A-Za-z0-9_]{30,}'),
        ('xox' + '[baprs]-[A-Za-z0-9-]{10,}'),
        ('s' + 'k-[A-Za-z0-9]{20,}'),
        ('AI' + 'za[0-9A-Za-z_-]{35}'),
        ('s' + 'k_live_[0-9A-Za-z]{16,}'),
        ('S' + 'G\.[0-9A-Za-z_-]{20,}\.[0-9A-Za-z_-]{20,}'),
        ('ey' + 'J[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}')
    )

    foreach ($relativePath in $candidateFiles) {
        $normalizedPath = $relativePath.Replace('\', '/')
        if (
            $normalizedPath -ne '.env.example' -and
            $normalizedPath -match $sensitiveNamePattern
        ) {
            Add-Failure "Sensitive-looking filename would be published: $normalizedPath"
        }

        $item = Get-Item -LiteralPath $relativePath
        if ($item.Length -gt 10MB) {
            Add-Failure "File exceeds the 10 MiB source limit: $normalizedPath"
        }

        if ($binaryExtensions -contains $item.Extension.ToLowerInvariant()) {
            continue
        }

        try {
            $content = [IO.File]::ReadAllText($item.FullName)
        } catch {
            Add-Failure "Could not inspect text file: $normalizedPath"
            continue
        }
        if ($content.Contains([char]0)) {
            continue
        }

        if ($content -match $homePathPattern) {
            Add-Failure "Absolute user-home path found in: $normalizedPath"
        }
        foreach ($workspacePattern in $workspacePatterns) {
            if ($content -match $workspacePattern) {
                Add-Failure "Absolute checkout path found in: $normalizedPath"
                break
            }
        }
        foreach ($secretPattern in $secretPatterns) {
            if ($content -match $secretPattern) {
                Add-Failure "Potential high-confidence secret found in: $normalizedPath"
                break
            }
        }
    }

    foreach ($ignoredPath in @(
        '.env',
        '.venv/',
        'dist/ProofLayer.exe',
        'apps/launcher/target/',
        'apps/web/node_modules/',
        'apps/web/.next/'
    )) {
        git check-ignore --quiet --no-index -- $ignoredPath
        if ($LASTEXITCODE -ne 0) {
            Add-Failure "Expected ignored path is not protected: $ignoredPath"
        }
    }

    $origin = git remote get-url origin 2>$null
    if ($LASTEXITCODE -eq 0 -and $origin -match 'https?://[^/\s]+@') {
        Add-Failure 'The origin URL appears to contain embedded credentials.'
    }

    docker compose config --quiet
    if ($LASTEXITCODE -ne 0) {
        Add-Failure 'Docker Compose configuration is invalid.'
    } else {
        Add-Pass 'Docker Compose configuration is valid.'
    }

    if (-not $SkipBuildChecks) {
        Push-Location (Join-Path $repositoryRoot 'apps\launcher')
        try {
            cargo fmt --check
            if ($LASTEXITCODE -ne 0) {
                Add-Failure 'Rust launcher formatting check failed.'
            }
            cargo test --locked
            if ($LASTEXITCODE -ne 0) {
                Add-Failure 'Rust launcher tests failed.'
            }
        } finally {
            Pop-Location
        }

        py -3.14 -m uv lock --check
        if ($LASTEXITCODE -ne 0) {
            Add-Failure 'Python lockfile is stale.'
        }
    }

    if ($failures.Count -gt 0) {
        Write-Host ''
        Write-Host "Release audit failed with $($failures.Count) issue(s)." -ForegroundColor Red
        exit 1
    }

    Add-Pass "Release audit passed for $($candidateFiles.Count) publishable files."
} finally {
    Pop-Location
}
