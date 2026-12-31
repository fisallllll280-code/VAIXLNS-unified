[CmdletBinding()]
param(
    [switch]$InstallVSCodeExtension,
    [switch]$ConnectCodex
)

$ErrorActionPreference = "Stop"
$MinimumNodeVersion = [version]"22.13.0"
$PackageVersion = "yamori@0.6.0"

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    throw "Node.js $MinimumNodeVersion or later is required. Install Node.js, then rerun this script."
}

$nodeText = (& node --version).Trim()
$nodeVersionText = $nodeText.TrimStart("v").Split("-")[0].Split("+")[0]
try {
    $nodeVersion = [version]$nodeVersionText
} catch {
    throw "Could not parse Node.js version: $nodeText"
}
if ($nodeVersion -lt $MinimumNodeVersion) {
    throw "Node.js $MinimumNodeVersion or later is required; found $nodeText."
}

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "npm was not found in PATH."
}

Write-Host "Installing $PackageVersion ..."
& npm install --global $PackageVersion
if ($LASTEXITCODE -ne 0) {
    throw "Yamori CLI installation failed with exit code $LASTEXITCODE."
}

Write-Host "Checking Yamori installation ..."
& yamori --version
if ($LASTEXITCODE -ne 0) {
    throw "Yamori CLI could not be started."
}

Write-Host "Running the non-mutating Yamori doctor check ..."
& yamori doctor
if ($LASTEXITCODE -ne 0) {
    Write-Warning "Yamori doctor reported an incomplete local setup. Review its output; installation itself completed."
}

if ($InstallVSCodeExtension) {
    if (-not (Get-Command code -ErrorAction SilentlyContinue)) {
        throw "VS Code CLI 'code' was not found. Open VS Code's Command Palette and install the extension manually."
    }
    & code --install-extension cowana-ai.yamori
    if ($LASTEXITCODE -ne 0) {
        throw "VS Code extension installation failed."
    }
}

if ($ConnectCodex) {
    if (-not (Get-Command codex -ErrorAction SilentlyContinue)) {
        throw "Codex CLI was not found. Install/sign in to Codex, then rerun with -ConnectCodex."
    }
    & yamori mcp install codex --no-hooks
    if ($LASTEXITCODE -ne 0) {
        throw "Codex MCP registration failed."
    }
}

Write-Host "Yamori $PackageVersion is installed. No global agent hooks were added."
Write-Host "Claude Code uses this repository's project-scoped .mcp.json after workspace trust."
