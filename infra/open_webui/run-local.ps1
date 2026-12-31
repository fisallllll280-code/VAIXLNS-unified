$ErrorActionPreference = "Stop"
$ComposeFile = Join-Path $PSScriptRoot "docker-compose.yml"
$EnvFile = Join-Path $PSScriptRoot ".env"
$DefaultModel = "qwen2.5:3b"

function Status([string]$Name, [string]$State, [string]$Detail = "") {
    if ($Detail) { Write-Host ("[{0}] {1} - {2}" -f $State, $Name, $Detail) }
    else { Write-Host ("[{0}] {1}" -f $State, $Name) }
}
function Save-Env([string]$Key, [string]$Value) {
    $lines = [System.Collections.Generic.List[string]]::new()
    if (Test-Path $EnvFile) { foreach ($line in (Get-Content -LiteralPath $EnvFile)) { $lines.Add($line) } }
    $found = $false
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match ("^" + [regex]::Escape($Key) + "=")) { $lines[$i] = "$Key=$Value"; $found = $true }
    }
    if (-not $found) { $lines.Add("$Key=$Value") }
    [System.IO.File]::WriteAllLines($EnvFile, $lines.ToArray(), (New-Object System.Text.UTF8Encoding($false)))
}
function Read-Env([string]$Key) {
    if (-not (Test-Path $EnvFile)) { return "" }
    $line = Get-Content -LiteralPath $EnvFile | Where-Object { $_ -match ("^" + [regex]::Escape($Key) + "=") } | Select-Object -Last 1
    if ($line) { return $line.Substring($Key.Length + 1) }
    return ""
}
function New-RandomSecret {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return [System.BitConverter]::ToString($bytes).Replace("-", "").ToLowerInvariant()
}
function Docker([string[]]$ArgsList) {
    & docker @ArgsList
    if ($LASTEXITCODE -ne 0) { throw ("Docker failed: docker " + ($ArgsList -join " ")) }
}
function Compose([string[]]$ArgsList) {
    & docker compose --env-file $EnvFile -f $ComposeFile @ArgsList
    if ($LASTEXITCODE -ne 0) { throw ("Compose failed: docker compose " + ($ArgsList -join " ")) }
}
function Pin-Image([string]$Key, [string]$DefaultTag) {
    $image = Read-Env $Key
    if (-not $image -or $image -match "REPLACE_WITH_VERIFIED_DIGEST") { $image = $DefaultTag }
    if ($image -notmatch "@sha256:[0-9a-fA-F]{64}$") {
        Write-Host ("Resolving immutable digest for " + $Key + "...")
        Docker @("pull", $image)
        $digest = (& docker image inspect --format '{{index .RepoDigests 0}}' $image)
        if ($LASTEXITCODE -ne 0 -or -not $digest -or $digest.Trim() -notmatch "@sha256:[0-9a-fA-F]{64}$") {
            throw ("Unable to resolve immutable image digest for " + $image)
        }
        $image = $digest.Trim()
    }
    Save-Env $Key $image
    Status $Key "PINNED" $image
}
function Post-Json([string]$Uri, [hashtable]$Headers, [object]$Data) {
    $body = $Data | ConvertTo-Json -Depth 15 -Compress
    return Invoke-RestMethod -Uri $Uri -Method POST -Headers $Headers -ContentType "application/json" -Body $body -TimeoutSec 180
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Docker CLI is missing. Install and start Docker Desktop first." }
Docker @("info")
if (-not (Test-Path $EnvFile)) {
    Copy-Item (Join-Path $PSScriptRoot ".env.example") $EnvFile
    Status "Local .env" "CREATED" "This file is git-ignored."
}
if ((Read-Env "WEBUI_SECRET_KEY") -match "^$|REPLACE_") { Save-Env "WEBUI_SECRET_KEY" (New-RandomSecret) }
if ((Read-Env "VX_GATEWAY_API_KEY") -match "^$|REPLACE_") { Save-Env "VX_GATEWAY_API_KEY" (New-RandomSecret) }
if ((Read-Env "WEBUI_ADMIN_EMAIL") -match "^$") { Save-Env "WEBUI_ADMIN_EMAIL" "vaixlns-admin@local.invalid" }
if ((Read-Env "WEBUI_ADMIN_PASSWORD") -match "^$|REPLACE_") { Save-Env "WEBUI_ADMIN_PASSWORD" (New-RandomSecret) }
if ((Read-Env "WEBUI_ADMIN_NAME") -match "^$") { Save-Env "WEBUI_ADMIN_NAME" "VAIXLNS Local Admin" }
if ((Read-Env "VX_OLLAMA_MODEL") -match "^$|REPLACE_") { Save-Env "VX_OLLAMA_MODEL" $DefaultModel }
if (-not (Read-Env "OPEN_WEBUI_PORT")) { Save-Env "OPEN_WEBUI_PORT" "3000" }
if (-not (Read-Env "VX_GATEWAY_PORT")) { Save-Env "VX_GATEWAY_PORT" "8001" }
Pin-Image "OPEN_WEBUI_IMAGE" "ghcr.io/open-webui/open-webui:main"
Pin-Image "OLLAMA_IMAGE" "ollama/ollama:latest"

$Model = Read-Env "VX_OLLAMA_MODEL"
$GatewayPort = Read-Env "VX_GATEWAY_PORT"
$WebUIPort = Read-Env "OPEN_WEBUI_PORT"
if (-not $GatewayPort) { $GatewayPort = "8001" }
if (-not $WebUIPort) { $WebUIPort = "3000" }
$Gateway = "http://127.0.0.1:$GatewayPort"
$Headers = @{ Authorization = ("Bearer " + (Read-Env "VX_GATEWAY_API_KEY")) }

Write-Host ""
Write-Host "Starting Open WebUI, VX Gateway, and Ollama..."
Compose @("up", "-d", "--build")
Status "Compose stack" "STARTED"

$ollamaReady = $false
for ($i = 0; $i -lt 45; $i++) {
    & docker compose --env-file $EnvFile -f $ComposeFile exec -T ollama ollama list 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $ollamaReady = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $ollamaReady) { throw "Ollama container did not become ready." }
Write-Host "Downloading the configured local model into the persistent Ollama volume..."
Compose @("exec", "-T", "ollama", "ollama", "pull", $Model)
Compose @("restart", "vx-gateway")

$ready = $false
for ($i = 0; $i -lt 45; $i++) {
    try {
        $health = Invoke-RestMethod -Uri "$Gateway/health" -TimeoutSec 3
        if ($health.status -eq "ok" -and $health.ledger_integrity) { $ready = $true; break }
    } catch { Start-Sleep -Seconds 2 }
}
if (-not $ready) { throw "VX Gateway did not become healthy with a valid ledger." }
Status "VX Gateway health and ledger integrity" "PASS"

$models = Invoke-RestMethod -Uri "$Gateway/v1/models" -Headers $Headers -TimeoutSec 20
if (-not ($models.data | Where-Object { $_.id -eq $Model })) { throw "The configured model is not admitted or is not installed in Ollama." }
Status "Authenticated OpenAI models endpoint" "PASS" $Model

$mcpInit = Post-Json "$Gateway/mcp" $Headers @{
    jsonrpc="2.0"; id=1; method="initialize";
    params=@{protocolVersion="2025-03-26";capabilities=@{};clientInfo=@{name="vx-live-acceptance";version="1.0"}}
}
$mcpTools = Post-Json "$Gateway/mcp" $Headers @{jsonrpc="2.0";id=2;method="tools/list";params=@{}}
if (-not ($mcpTools.result.tools | Where-Object { $_.name -eq "github.read_file" })) { throw "Read-only GitHub MCP tool is not registered." }
Status "MCP initialize and tool registry" "PASS" "github.read_file"

$mcpRead = Post-Json "$Gateway/mcp" $Headers @{
    jsonrpc="2.0";id=3;method="tools/call";
    params=@{name="github.read_file";arguments=@{path="README.md"}}
}
if ($mcpRead.result.isError -or -not $mcpRead.result.content) { throw "GitHub MCP read failed." }
Status "Live read-only GitHub MCP call" "PASS" "README.md"

$unknown = Post-Json "$Gateway/mcp" $Headers @{
    jsonrpc="2.0";id=4;method="tools/call";
    params=@{name="github.delete_repository";arguments=@{path="README.md"}}
}
if (-not $unknown.result.isError) { throw "Unknown MCP tool was not denied." }
Status "Unknown MCP tool rejection" "PASS"

$chatBody = @{model=$Model;messages=@(@{role="user";content="Reply with exactly VX_GATEWAY_LIVE_OK"});stream=$true} | ConvertTo-Json -Depth 10 -Compress
$stream = Invoke-WebRequest -UseBasicParsing -Uri "$Gateway/v1/chat/completions" -Method POST -Headers $Headers -ContentType "application/json" -Body $chatBody -TimeoutSec 240
if ($stream.Content -notmatch "VX_GATEWAY_LIVE_OK" -or $stream.Content -notmatch "data: \[DONE\]") { throw "OpenAI SSE stream did not contain the expected answer." }
Status "Live Ollama streaming through VX Gateway" "PASS"

$webuiReachability = (& docker compose --env-file $EnvFile -f $ComposeFile exec -T open-webui python -c "import os,urllib.request; r=urllib.request.Request('http://vx-gateway:8000/v1/models',headers={'Authorization':'Bearer '+os.environ['OPENAI_API_KEY']}); print(urllib.request.urlopen(r,timeout=10).read().decode())")
if ($LASTEXITCODE -ne 0 -or $webuiReachability -notmatch [regex]::Escape($Model)) { throw "Open WebUI container cannot reach its configured VX Gateway." }
Status "Open WebUI container to VX Gateway route" "PASS"

$uiReady = $false
for ($i = 0; $i -lt 60; $i++) {
    try {
        $uiResponse = Invoke-WebRequest -UseBasicParsing -Uri ("http://127.0.0.1:" + $WebUIPort + "/") -TimeoutSec 5
        if ($uiResponse.StatusCode -ge 200 -and $uiResponse.StatusCode -lt 400) { $uiReady = $true; break }
    } catch { Start-Sleep -Seconds 2 }
}
if (-not $uiReady) { throw "Open WebUI did not become ready." }
$WebUI = "http://127.0.0.1:$WebUIPort"
$adminEmail = Read-Env "WEBUI_ADMIN_EMAIL"
$adminPassword = Read-Env "WEBUI_ADMIN_PASSWORD"
$session = $null
try {
    $session = Post-Json "$WebUI/api/v1/auths/signin" @{} @{email=$adminEmail;password=$adminPassword}
} catch {
    Write-Host "Stored bootstrap credentials did not sign in. Enter the existing local Open WebUI administrator credentials."
    $adminEmail = Read-Host "Open WebUI administrator email"
    $securePassword = Read-Host "Open WebUI administrator password" -AsSecureString
    $ptr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
    try { $adminPassword = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
    $session = Post-Json "$WebUI/api/v1/auths/signin" @{} @{email=$adminEmail;password=$adminPassword}
}
if (-not $session.token) { throw "Open WebUI did not return a bearer session token." }
$UIHeaders = @{ Authorization = ("Bearer " + $session.token) }
$uiModels = Invoke-RestMethod -Uri "$WebUI/api/models" -Headers $UIHeaders -TimeoutSec 30
if (-not ($uiModels.data | Where-Object { $_.id -eq $Model })) { throw "Open WebUI cannot see the model through its configured VX Gateway connection." }
Status "Open WebUI authenticated model discovery" "PASS" $Model

$uiChat = Post-Json "$WebUI/api/chat/completions" $UIHeaders @{
    model=$Model
    messages=@(@{role="user";content="Reply with exactly VX_OPEN_WEBUI_TO_VX_OK"})
    temperature=0
    stream=$false
}
if (-not $uiChat.choices[0].message.content) { throw "Open WebUI chat did not return a model response." }
Status "Live Open WebUI -> VX Gateway -> Ollama completion" "PASS"

$toolBefore = (& docker compose --env-file $EnvFile -f $ComposeFile exec -T vx-gateway python -c "from infra.durable_store import DurableEventStore; s=DurableEventStore('/data/vx-gateway.sqlite3'); print(sum(1 for e in s.events() if e.event_type=='VX_GATEWAY_TOOL_RESULT')); s.close()").Trim()
$toolChat = Post-Json "$WebUI/api/chat/completions" $UIHeaders @{
    model=$Model
    messages=@(@{role="user";content="Call the github_read_file tool with exactly the argument path=README.md. Wait for its result, then summarize the README in one sentence."})
    temperature=0
    stream=$false
}
$toolAfter = (& docker compose --env-file $EnvFile -f $ComposeFile exec -T vx-gateway python -c "from infra.durable_store import DurableEventStore; s=DurableEventStore('/data/vx-gateway.sqlite3'); print(sum(1 for e in s.events() if e.event_type=='VX_GATEWAY_TOOL_RESULT')); s.close()").Trim()
if ($LASTEXITCODE -ne 0 -or [int]$toolAfter -le [int]$toolBefore) { throw "The Open WebUI model did not complete the registered GitHub tool call." }
Status "Open WebUI model -> governed GitHub tool -> evidence ledger" "PASS" ($toolBefore + " -> " + $toolAfter)

$before = (& docker compose --env-file $EnvFile -f $ComposeFile exec -T vx-gateway python -c "from infra.durable_store import DurableEventStore; s=DurableEventStore('/data/vx-gateway.sqlite3'); print(str(s.verify_integrity())+':'+str(len(s.events()))); s.close()").Trim()
if ($LASTEXITCODE -ne 0 -or $before -notmatch "^True:") { throw "Ledger integrity failed before restart." }
Compose @("restart", "vx-gateway")
Start-Sleep -Seconds 5
$after = (& docker compose --env-file $EnvFile -f $ComposeFile exec -T vx-gateway python -c "from infra.durable_store import DurableEventStore; s=DurableEventStore('/data/vx-gateway.sqlite3'); print(str(s.verify_integrity())+':'+str(len(s.events()))); s.close()").Trim()
if ($LASTEXITCODE -ne 0 -or $after -notmatch "^True:") { throw "Ledger did not survive gateway restart." }
$beforeCount = [int]($before.Split(":")[1])
$afterCount = [int]($after.Split(":")[1])
if ($afterCount -lt $beforeCount) { throw "Ledger event count decreased after restart." }
Status "Append-only ledger persistence and restart verification" "PASS" ($before + " -> " + $after)

$tamper = (& docker compose --env-file $EnvFile -f $ComposeFile exec -T vx-gateway python -c "import tempfile; from infra.durable_store import DurableEventStore; p=tempfile.mktemp(suffix='.sqlite3'); s=DurableEventStore(p); s.append(event_id='tamper-test',event_type='TEST',aggregate_id='test',actor_id='acceptance',payload={'v':1}); s._conn.execute('UPDATE events SET payload_json=char(123)||char(125) WHERE event_id=?',('tamper-test',)); s._conn.commit(); print('TAMPER_DETECTED=' + str(not s.verify_integrity()).lower()); s.close()").Trim()
if ($LASTEXITCODE -ne 0 -or $tamper -notmatch "TAMPER_DETECTED=true") { throw "Hash-chain tamper detection failed." }
Status "Hash-chain tamper detection" "PASS"

Write-Host ""
Write-Host "Stopping Ollama to verify a truthful failure response..."
Compose @("stop", "ollama")
$outageDetected = $false
try {
    $body = @{model=$Model;messages=@(@{role="user";content="availability test"})} | ConvertTo-Json -Depth 10 -Compress
    Invoke-RestMethod -Uri "$Gateway/v1/chat/completions" -Method POST -Headers $Headers -ContentType "application/json" -Body $body -TimeoutSec 120 | Out-Null
} catch { $outageDetected = $true }
if (-not $outageDetected) { throw "Gateway reported success while Ollama was stopped." }
Status "Ollama outage response" "PASS" "No false success"

Compose @("start", "ollama")
Write-Host "Waiting for Ollama and the bounded circuit-breaker cooldown..."
Start-Sleep -Seconds 25
$recovered = $false
for ($i = 0; $i -lt 20; $i++) {
    try {
        $body = @{model=$Model;messages=@(@{role="user";content="Reply with VX_RECOVERED"})} | ConvertTo-Json -Depth 10 -Compress
        $result = Invoke-RestMethod -Uri "$Gateway/v1/chat/completions" -Method POST -Headers $Headers -ContentType "application/json" -Body $body -TimeoutSec 180
        if ($result.choices[0].message.content) { $recovered = $true; break }
    } catch { Start-Sleep -Seconds 3 }
}
if (-not $recovered) { throw "Gateway did not recover after Ollama restarted." }
Status "Ollama recovery after restart" "PASS"

Write-Host ""
Write-Host ("Open WebUI: http://127.0.0.1:" + $WebUIPort)
Write-Host "Create the first local administrator account in the browser if this is a fresh volume."
Write-Host "GitHub read-only is invoked by VX Gateway through its internal MCP endpoint; Open WebUI external tools remain disabled."
Write-Host "Cloud fallback remains disabled by policy. The UI and Gateway are bound to loopback only."
Write-Host "Live acceptance run finished. Every PASS above came from the running Docker stack."
