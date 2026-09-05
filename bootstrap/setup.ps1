[CmdletBinding()]
param(
    # The first optional argument selects uv directly:
    #   .\bootstrap\setup.ps1 uv
    # Conda remains accepted only so callers receive a clear disabled message.
    [Parameter(Position = 0)]
    [ValidateSet("uv", "conda")]
    [string]$Manager = "uv"
)

# Stop when a command or PowerShell operation fails.
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

# $PSScriptRoot is the directory containing this setup.ps1 file.
# Split-Path moves one directory up, from bootstrap/ to the project root.
$BootstrapDir = $PSScriptRoot
$ProjectRoot = Split-Path -Parent $BootstrapDir
$StateDir = Join-Path $ProjectRoot ".odia"

if ($env:OS -ne "Windows_NT") {
    throw "setup.ps1 supports Windows only."
}

# Run a program and stop setup when that program reports an error.
function Invoke-Program {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string[]]$Arguments
    )

    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed: $FilePath $($Arguments -join ' ')"
    }
}

# Install uv under .odia/tools/bin when it is not already there.
function Install-Uv {
    $InstallDir = Join-Path $StateDir "tools\bin"
    $UvCommand = Join-Path $InstallDir "uv.exe"

    if (Test-Path $UvCommand) {
        return $UvCommand
    }

    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
    $Installer = Join-Path ([IO.Path]::GetTempPath()) "odia-uv-install.ps1"

    try {
        Write-Host "uv was not found; installing it into $InstallDir..."
        Invoke-WebRequest -UseBasicParsing -Uri "https://astral.sh/uv/install.ps1" -OutFile $Installer

        # These settings apply only while this setup process is running.
        $env:UV_UNMANAGED_INSTALL = $InstallDir
        $env:UV_NO_MODIFY_PATH = "1"

        Invoke-Program "powershell.exe" @(
            "-NoProfile",
            "-ExecutionPolicy", "Bypass",
            "-File", $Installer
        ) | Out-Host
    }
    finally {
        Remove-Item $Installer -Force -ErrorAction SilentlyContinue
        Remove-Item Env:UV_UNMANAGED_INSTALL -ErrorAction SilentlyContinue
        Remove-Item Env:UV_NO_MODIFY_PATH -ErrorAction SilentlyContinue
    }

    if (-not (Test-Path $UvCommand)) {
        throw "uv installation did not create $UvCommand."
    }

    return $UvCommand
}

# Prepare the project with uv, then launch ODIA.
function Start-WithUv {
    $UvCommand = Install-Uv
    $UvEnvironment = Join-Path $StateDir "envs\uv"

    # These variables keep uv's environment, Python, and cache inside .odia/.
    $env:UV_PROJECT_ENVIRONMENT = $UvEnvironment
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $StateDir "tools\python"
    $env:UV_CACHE_DIR = Join-Path $StateDir "caches\uv"

    Write-Host "Preparing the Python environment..."
    Invoke-Program $UvCommand @("sync", "--locked", "--no-dev")

    Write-Host "Downloading required models..."
    Invoke-Program $UvCommand @(
        "run", "--no-dev", "python", "bootstrap/tools/download_models.py"
    )

    Write-Host "Verifying the environment..."
    Invoke-Program $UvCommand @(
        "run", "--no-dev", "python", "bootstrap/tools/verify_environment.py"
    )

    Write-Host
    Write-Host "Environment ready. Starting ODIA..."
    & $UvCommand run --no-dev detect_obj
    exit $LASTEXITCODE
}

# ----- Main program starts here -----

Set-Location $ProjectRoot

if ($Manager -eq "conda") {
    [Console]::Error.WriteLine(
        "Conda setup is temporarily disabled because the uv workflow is verified and working reliably."
    )
    [Console]::Error.WriteLine("Use uv while Conda support is reviewed.")
    exit 2
}

Write-Host
Write-Host "Selected: uv"
Write-Host "Preparing the project-local environment..."
Write-Host

Start-WithUv
