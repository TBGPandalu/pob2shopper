[CmdletBinding()]
param(
    [string]$UvPath,
    [string]$Poe2BrainRepo = "https://github.com/lifan-builds/poe2brain.git",
    [string]$Poe2BrainFallbackRepo = "https://gitcode.com/lifan-builds/poe2brain.git",
    [string]$Poe2BrainRef = "da071b16fae8f45d7f6a83b19c40878617c5b2bc",
    [switch]$SkipPoe2Bootstrap,
    [switch]$RegisterCodex
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$depsDir = Join-Path $root ".deps"
$poe2Dir = Join-Path $depsDir "poe2brain"
$uvCacheDir = Join-Path $root ".uv-cache"

function Get-UvPath {
    param([string]$ExplicitPath)

    if ($ExplicitPath) {
        if (-not (Test-Path -LiteralPath $ExplicitPath -PathType Leaf)) {
            throw "uv was not found: $ExplicitPath"
        }
        return (Resolve-Path -LiteralPath $ExplicitPath).Path
    }

    $command = Get-Command uv -ErrorAction SilentlyContinue
    if ($command) {
        return $command.Source
    }

    $candidates = @(
        (Join-Path $env:USERPROFILE ".local\bin\uv.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\uv\uv.exe")
    )
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return $candidate
        }
    }

    Write-Host "uv was not found. Installing the official uv package..."
    Invoke-RestMethod "https://astral.sh/uv/install.ps1" | Invoke-Expression

    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return $candidate
        }
    }
    throw "uv installation finished, but uv.exe was not found. Reopen the terminal and retry."
}

function Invoke-Checked {
    param(
        [string]$FilePath,
        [string[]]$Arguments
    )

    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed (exit $LASTEXITCODE): $FilePath $($Arguments -join ' ')"
    }
}

function Invoke-Uv {
    param([string[]]$Arguments)

    $allArguments = @("--cache-dir", $uvCacheDir) + $Arguments
    Invoke-Checked $uv $allArguments
}

function Convert-ToMcpPath {
    param([string]$Path)
    return ([System.IO.Path]::GetFullPath($Path)).Replace("\", "/")
}

function Remove-ManagedPoe2Brain {
    $depsPrefix = [System.IO.Path]::GetFullPath($depsDir).TrimEnd("\") + "\"
    $targetFull = [System.IO.Path]::GetFullPath($poe2Dir)
    if (-not $targetFull.StartsWith($depsPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to remove a path outside .deps: $targetFull"
    }
    if (Test-Path -LiteralPath $targetFull) {
        Remove-Item -LiteralPath $targetFull -Recurse -Force
    }
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "Git was not found. Install Git for Windows first."
}

$uv = Get-UvPath -ExplicitPath $UvPath
Write-Host "Using uv: $uv"
Write-Host "Repository: $root"

New-Item -ItemType Directory -Force -Path $depsDir | Out-Null
New-Item -ItemType Directory -Force -Path $uvCacheDir | Out-Null
if (-not (Test-Path -LiteralPath (Join-Path $poe2Dir ".git"))) {
    Write-Host "Cloning poe2brain..."
    try {
        Invoke-Checked git @("clone", $Poe2BrainRepo, $poe2Dir)
    } catch {
        if (-not $Poe2BrainFallbackRepo) {
            throw
        }
        Write-Warning "Primary poe2brain clone failed. Retrying with the fallback mirror..."
        Remove-ManagedPoe2Brain
        Invoke-Checked git @("clone", $Poe2BrainFallbackRepo, $poe2Dir)
    }
} else {
    & git -C $poe2Dir cat-file -e "${Poe2BrainRef}^{commit}" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Refreshing the existing poe2brain checkout..."
        Invoke-Checked git @("-C", $poe2Dir, "fetch", "--all", "--tags")
    }
}

Write-Host "Checking out poe2brain $Poe2BrainRef ..."
Invoke-Checked git @("-C", $poe2Dir, "checkout", "--detach", $Poe2BrainRef)

Write-Host "Installing POB2Shopper dependencies..."
Invoke-Uv @("--directory", $root, "sync", "--no-progress")

Write-Host "Installing poe2brain dependencies..."
Invoke-Uv @("--directory", $poe2Dir, "sync", "--frozen", "--no-progress")

if (-not $SkipPoe2Bootstrap) {
    Write-Host "Installing the PoB2 runtime (the first run can take a while)..."
    Invoke-Uv @("--directory", $poe2Dir, "run", "poe2", "bootstrap", "pob2")
} else {
    Write-Host "Skipping the PoB2 runtime bootstrap."
}

Write-Host "Verifying POB2Shopper..."
Invoke-Uv @("--directory", $root, "run", "pob2shopper", "--help")

Write-Host "Verifying poe2brain..."
Invoke-Uv @("--directory", $poe2Dir, "run", "poe2", "version", "--json")

$mcpConfig = [ordered]@{
    mcpServers = [ordered]@{
        poe2brain = [ordered]@{
            command = $uv
            args = @("--directory", (Convert-ToMcpPath $poe2Dir), "run", "poe2brain-mcp")
        }
        pob2shopper = [ordered]@{
            command = $uv
            args = @("--directory", (Convert-ToMcpPath $root), "run", "pob2shopper-mcp")
        }
    }
}

$mcpJsonPath = Join-Path $root ".mcp.json"
$json = $mcpConfig | ConvertTo-Json -Depth 8
[System.IO.File]::WriteAllText($mcpJsonPath, $json, [System.Text.UTF8Encoding]::new($false))
Write-Host "Generated MCP configuration: $mcpJsonPath"

if ($RegisterCodex) {
    $codex = Get-Command codex -ErrorAction SilentlyContinue
    if (-not $codex) {
        throw "The codex command was not found; cannot apply -RegisterCodex."
    }

    Write-Host "Registering Codex MCP servers (replacing same-name entries)..."
    & $codex.Source mcp remove poe2brain 2>$null
    & $codex.Source mcp remove pob2shopper 2>$null
    Invoke-Checked $codex.Source @(
        "mcp", "add", "poe2brain", "--",
        $uv, "--directory", (Convert-ToMcpPath $poe2Dir), "run", "poe2brain-mcp"
    )
    Invoke-Checked $codex.Source @(
        "mcp", "add", "pob2shopper", "--",
        $uv, "--directory", (Convert-ToMcpPath $root), "run", "pob2shopper-mcp"
    )
}

Write-Host ""
Write-Host "Installation complete." -ForegroundColor Green
Write-Host "POB2Shopper: uv --directory `"$root`" run pob2shopper analyze <pobb.in URL>"
Write-Host "poe2brain:   uv --directory `"$poe2Dir`" run poe2 --help"
Write-Host "Restart the MCP client to load the new tools."

