<#
  e-Himaya : relier Claude (Claude Desktop et Claude Code) au Grafana de la plateforme par MCP, en lecture seule.
  Guide : docs/monitoring/claude-mcp.md (et docs/install-guide.md sec. 11.6.2).

  Quand : apres scripts/install/19-grafana-mcp.sh sur le serveur, et le dossier ehimaya-grafana-mcp copie par scp.
  Ou : sur le PC Windows de l'administrateur, PowerShell normal (pas administrateur).

    scp -r <utilisateur>@<adresse du serveur>:ehimaya-grafana-mcp $env:TEMP\
    powershell -NoProfile -ExecutionPolicy Bypass -File $env:TEMP\ehimaya-grafana-mcp\setup-grafana-mcp.ps1

  Ce que fait le script :
    1. lit le dossier copie : adresse de Grafana, jeton (glsa_...), racine Caddy (si CADDY_TLS=internal) ;
    2. verifie le nom (DNS ou fichier hosts) et le port 443 ;
    3. telecharge mcp-grafana (version fixee, empreinte SHA-256 verifiee) dans %LOCALAPPDATA%\ehimaya\grafana-mcp ;
    4. range le jeton dans ce dossier, lisible par l'utilisateur seul, et l'efface du dossier copie ;
       le jeton n'est jamais affiche, ni ecrit dans la configuration de Claude (elle ne contient que son chemin) ;
    5. essaie la connexion comme le fera Claude (sources de donnees et tableaux de bord) ;
    6. ajoute le serveur "grafana" a Claude Desktop (claude_desktop_config.json, copie de sauvegarde avant) et a
       Claude Code (claude mcp add -s user) s'il est installe.

  -Remove   retire tout (configuration de Claude, binaire, jeton).
  Nouveau jeton (tous les 90 jours) : relancer 19-grafana-mcp.sh puis ce script ; seul le jeton change.
#>
[CmdletBinding()]
param(
  [string]$Bundle = $PSScriptRoot,
  [switch]$Remove,
  [switch]$SkipClaudeCode
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$Version = '2.5.0'
$Sha256 = @{
  'x86_64' = 'd1cf0141fe11c28b89d1c208f41a4e60476d77d09357d8a26d4c5972fc649102'
  'arm64'  = 'e2d437bf3bbcde6a21605fa1d60d27ad68081f197264a12d8c7db18dfef4ef82'
}
$ServerName = 'grafana'
$Dest = Join-Path $env:LOCALAPPDATA 'ehimaya\grafana-mcp'
$Exe = Join-Path $Dest 'mcp-grafana.exe'
$TokenFile = Join-Path $Dest 'token'
$CaFile = Join-Path $Dest 'caddy-root.crt'

function Step($t) { Write-Host "==> $t" -ForegroundColor Cyan }
function Ok($t) { Write-Host "    OK  $t" -ForegroundColor Green }
function Warn($t) { Write-Host "    !!  $t" -ForegroundColor Yellow }
function Fail($t) { Write-Host "    XX  $t" -ForegroundColor Red; exit 1 }

# Claude Desktop : installation classique (%APPDATA%\Claude) ou paquet du Microsoft Store (dossier virtualise).
function Get-DesktopConfigs {
  $list = @(Join-Path $env:APPDATA 'Claude\claude_desktop_config.json')
  $pkgs = Join-Path $env:LOCALAPPDATA 'Packages'
  if (Test-Path $pkgs) {
    Get-ChildItem $pkgs -Directory -Filter 'Claude_*' -ErrorAction SilentlyContinue | ForEach-Object {
      $list += Join-Path $_.FullName 'LocalCache\Roaming\Claude\claude_desktop_config.json'
    }
  }
  $found = @($list | Where-Object { Test-Path (Split-Path $_ -Parent) })
  if ($found.Count -eq 0) { $found = @($list[0]) }
  return $found
}

function Write-Utf8NoBom($path, $text) {
  [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding $false))
}

function Update-DesktopConfig($path, $entry) {
  $dir = Split-Path $path -Parent
  if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
  if (Test-Path $path) {
    Copy-Item $path "$path.bak-$(Get-Date -Format yyyyMMdd-HHmmss)"
    $raw = [IO.File]::ReadAllText($path)
    if ($raw.Trim()) { $cfg = $raw | ConvertFrom-Json } else { $cfg = New-Object PSObject }
  } else {
    $cfg = New-Object PSObject
  }
  if (-not ($cfg.PSObject.Properties.Name -contains 'mcpServers')) {
    $cfg | Add-Member -NotePropertyName mcpServers -NotePropertyValue (New-Object PSObject)
  }
  $servers = $cfg.mcpServers
  if ($servers.PSObject.Properties.Name -contains $ServerName) { $servers.PSObject.Properties.Remove($ServerName) }
  if ($null -ne $entry) { $servers | Add-Member -NotePropertyName $ServerName -NotePropertyValue $entry }
  Write-Utf8NoBom $path ($cfg | ConvertTo-Json -Depth 20)
}

function Remove-ClaudeCode {
  if (Get-Command claude -ErrorAction SilentlyContinue) {
    # Windows PowerShell 5.1 turns a native program's stderr into errors under 'Stop': absent server = not an error.
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    & claude mcp remove $ServerName -s user 2>&1 | Out-Null
    $ErrorActionPreference = $old
  }
}

# --- Retrait -----------------------------------------------------------------------------------------------------
if ($Remove) {
  Step 'Retrait du serveur MCP grafana'
  foreach ($c in Get-DesktopConfigs) { if (Test-Path $c) { Update-DesktopConfig $c $null; Ok "Claude Desktop : $c" } }
  Remove-ClaudeCode; Ok 'Claude Code'
  if (Test-Path $Dest) { Remove-Item $Dest -Recurse -Force; Ok "supprime : $Dest" }
  Ok 'Fermez Claude Desktop (icone de la barre des taches : Quitter) puis rouvrez-le.'
  exit 0
}

# --- 1. Dossier copie depuis le serveur --------------------------------------------------------------------------
Step "1/6 Dossier du serveur : $Bundle"
$urlFile = Join-Path $Bundle 'grafana-url.txt'
$tokIn = Join-Path $Bundle 'token'
if (-not (Test-Path $urlFile)) { Fail "grafana-url.txt absent : copiez le dossier avec scp (voir l'en-tete)" }
$GrafanaUrl = ([IO.File]::ReadAllText($urlFile)).Trim().TrimEnd('/')
if ($GrafanaUrl -notmatch '^https://[A-Za-z0-9.-]+$') { Fail "adresse inattendue dans grafana-url.txt : $GrafanaUrl" }
$hostName = ([Uri]$GrafanaUrl).Host
$haveNewToken = Test-Path $tokIn
if ($haveNewToken) {
  if (([IO.File]::ReadAllText($tokIn)).Trim() -notmatch '^glsa_[A-Za-z0-9_]+$') { Fail 'le fichier token ne ressemble pas a un jeton Grafana (glsa_...)' }
} elseif (-not (Test-Path $TokenFile)) {
  Fail 'aucun jeton : relancez scripts/install/19-grafana-mcp.sh sur le serveur, puis copiez le dossier'
}
Ok "Grafana : $GrafanaUrl"

# --- 2. Nom et port ----------------------------------------------------------------------------------------------
Step "2/6 Acces reseau a $hostName"
try { $ip = [Net.Dns]::GetHostAddresses($hostName) | Sort-Object { $_.AddressFamily -ne 'InterNetwork' } | Select-Object -First 1 }
catch { Fail "le nom $hostName ne se resout pas : DNS du serveur AD, ou ligne dans C:\Windows\System32\drivers\etc\hosts (guide sec. 19.4.1)" }
$tcp = New-Object Net.Sockets.TcpClient
$conn = $tcp.BeginConnect($ip, 443, $null, $null)
if (-not $conn.AsyncWaitHandle.WaitOne(5000) -or -not $tcp.Connected) {
  $tcp.Close(); Fail "$hostName ($ip) ne repond pas sur le port 443 : VPN connecte ? pare-feu ? (guide sec. 19.4.3)"
}
$tcp.Close()
Ok "$hostName -> $ip, port 443 ouvert"

# --- 3. mcp-grafana ----------------------------------------------------------------------------------------------
Step "3/6 mcp-grafana $Version"
New-Item -ItemType Directory -Path $Dest -Force | Out-Null
$arch = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'arm64' } else { 'x86_64' }
$verFile = Join-Path $Dest 'version.txt'
$installed = if (Test-Path $verFile) { ([IO.File]::ReadAllText($verFile)).Trim() } else { '' }
if ((Test-Path $Exe) -and $installed -eq "$Version $arch") {
  Ok "deja installe : $Exe"
} else {
  [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
  $zip = Join-Path $env:TEMP "mcp-grafana_Windows_$arch.zip"
  $src = "https://github.com/grafana/mcp-grafana/releases/download/v$Version/mcp-grafana_Windows_$arch.zip"
  try { Invoke-WebRequest -Uri $src -OutFile $zip -UseBasicParsing }
  catch { Fail "telechargement impossible ($src) : ce PC a-t-il Internet ? Sinon copiez le zip dans $env:TEMP et relancez" }
  $h = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
  if ($h -ne $Sha256[$arch]) { Remove-Item $zip -Force; Fail "empreinte SHA-256 differente ($h) : fichier refuse" }
  $tmp = Join-Path $env:TEMP "mcp-grafana-$Version"
  if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
  Expand-Archive -Path $zip -DestinationPath $tmp -Force
  $bin = Get-ChildItem $tmp -Recurse -Filter 'mcp-grafana.exe' | Select-Object -First 1
  if (-not $bin) { Fail 'mcp-grafana.exe absent du zip' }
  Copy-Item $bin.FullName $Exe -Force
  Remove-Item $tmp -Recurse -Force; Remove-Item $zip -Force
  Write-Utf8NoBom $verFile "$Version $arch"
  Ok "installe : $Exe (SHA-256 verifie)"
}

# --- 4. Jeton et certificat --------------------------------------------------------------------------------------
Step '4/6 Jeton et certificat'
$me = "*" + [Security.Principal.WindowsIdentity]::GetCurrent().User.Value   # icacls by SID (local, AD or Entra account)
if ($haveNewToken) {
  if (Test-Path $TokenFile) { & icacls $TokenFile /grant:r "${me}:(F)" | Out-Null }
  Write-Utf8NoBom $TokenFile (([IO.File]::ReadAllText($tokIn)).Trim())
  Remove-Item $tokIn -Force
  Ok 'nouveau jeton range ; efface du dossier copie'
} else {
  Ok 'jeton deja en place (garde)'
}
# The token file: this user alone (no inherited rights for other accounts of the PC).
& icacls $TokenFile /inheritance:r /grant:r "${me}:(F)" | Out-Null
if ($LASTEXITCODE -ne 0) { Fail "icacls n'a pas pu proteger $TokenFile" }
Ok "$TokenFile lisible par $env:USERNAME seul"
$caIn = Join-Path $Bundle 'caddy-root.crt'
if (Test-Path $caIn) { Copy-Item $caIn $CaFile -Force }
$useCa = Test-Path $CaFile
if ($useCa) { Ok "racine Caddy : $CaFile (passee a mcp-grafana, --tls-ca-file)" } else { Ok 'certificat public : magasin Windows' }

# Read-only: no write tool, no anonymous statistics, only the categories this Grafana has (Prometheus, Loki, alerts).
$McpArgs = @('-t', 'stdio', '--disable-write', '--usage-stats=disabled', '--disable-oncall', '--disable-incident',
  '--disable-pyroscope', '--disable-asserts', '--disable-tempo', '--disable-provisioning', '--disable-rendering')
if ($useCa) { $McpArgs += @('--tls-ca-file', $CaFile) }

# --- 5. Essai, comme Claude ---------------------------------------------------------------------------------------
Step '5/6 Essai de la connexion (sources de donnees et tableaux de bord)'
$psi = New-Object Diagnostics.ProcessStartInfo
$psi.FileName = $Exe
$psi.Arguments = ($McpArgs | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' '
$psi.UseShellExecute = $false
$psi.RedirectStandardInput = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.StandardOutputEncoding = [Text.Encoding]::UTF8
$psi.EnvironmentVariables['GRAFANA_URL'] = $GrafanaUrl
$psi.EnvironmentVariables['GRAFANA_SERVICE_ACCOUNT_TOKEN_FILE'] = $TokenFile
$proc = [Diagnostics.Process]::Start($psi)
$errTask = $proc.StandardError.ReadToEndAsync()
$in = New-Object IO.StreamWriter($proc.StandardInput.BaseStream, (New-Object Text.UTF8Encoding $false))
$in.AutoFlush = $true
function Send($o) { $in.WriteLine(($o | ConvertTo-Json -Compress -Depth 8)) }
function Receive($id) {
  while ($true) {
    $t = $proc.StandardOutput.ReadLineAsync()
    if (-not $t.Wait(30000) -or $null -eq $t.Result) { return $null }
    $m = $t.Result | ConvertFrom-Json
    if ($m.id -eq $id) { return $m }
  }
}
function Call-Tool($id, $name, $arguments) {
  Send @{ jsonrpc = '2.0'; id = $id; method = 'tools/call'; params = @{ name = $name; arguments = $arguments } }
  $r = Receive $id
  if ($null -eq $r) { return @{ error = 'pas de reponse en 30 s' } }
  if ($r.error) { return @{ error = $r.error.message } }
  $text = $r.result.content[0].text
  if ($r.result.isError) { return @{ error = $text } }
  return @{ data = ($text | ConvertFrom-Json) }
}
try {
  Send @{ jsonrpc = '2.0'; id = 1; method = 'initialize'; params = @{ protocolVersion = '2025-06-18'; capabilities = @{}; clientInfo = @{ name = 'ehimaya-setup'; version = '1' } } }
  if ($null -eq (Receive 1)) { throw 'mcp-grafana ne demarre pas' }
  Send @{ jsonrpc = '2.0'; method = 'notifications/initialized' }
  $ds = Call-Tool 2 'list_datasources' @{}
  $db = Call-Tool 3 'search_dashboards' @{ query = '' }
} finally {
  $in.Close()
  if (-not $proc.WaitForExit(5000)) { $proc.Kill() }
}
if ($ds.error) {
  $e = "$($ds.error)"
  if ($e -match '401') { Fail "Grafana refuse le jeton (401) : expire, ou compte desactive (GRAFANA_MCP=off). Sur le serveur : 19-grafana-mcp.sh status" }
  if ($e -match '403') { Fail "403 : ce PC n'est pas dans KEYCLOAK_ADMIN_ALLOW (reseaux d'administration, Caddy) ; voir guide sec. 11.6.2" }
  if ($e -match 'x509|certificate') { Fail "certificat non reconnu : recopiez le dossier (caddy-root.crt) ; voir guide sec. 19.6" }
  if ($e -match 'timeout|EOF|reset') { Fail "connexion coupee ($e) : VPN, MTU 1350 (guide sec. 19.4.3)" }
  Warn ($errTask.Result -split "`n" | Select-Object -Last 3 | Out-String)
  Fail "echec : $e"
}
$names = ($ds.data.datasources | ForEach-Object { $_.name }) -join ', '
Ok "sources de donnees : $names"
if ($db.error) { Warn "tableaux de bord : $($db.error)" } else { Ok "tableaux de bord visibles : $($db.data.total)" }

# --- 6. Claude Desktop et Claude Code ----------------------------------------------------------------------------
Step '6/6 Configuration de Claude'
$entry = [PSCustomObject]@{
  command = $Exe
  args    = $McpArgs
  env     = [PSCustomObject]@{ GRAFANA_URL = $GrafanaUrl; GRAFANA_SERVICE_ACCOUNT_TOKEN_FILE = $TokenFile }
}
foreach ($c in Get-DesktopConfigs) { Update-DesktopConfig $c $entry; Ok "Claude Desktop : $c (sauvegarde .bak a cote)" }
if ($SkipClaudeCode) {
  Ok 'Claude Code : ignore (-SkipClaudeCode)'
} elseif (Get-Command claude -ErrorAction SilentlyContinue) {
  Remove-ClaudeCode
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  & claude mcp add $ServerName -s user -e "GRAFANA_URL=$GrafanaUrl" -e "GRAFANA_SERVICE_ACCOUNT_TOKEN_FILE=$TokenFile" -- $Exe @McpArgs
  $rc = $LASTEXITCODE; $ErrorActionPreference = $old
  if ($rc -eq 0) { Ok 'Claude Code : serveur "grafana" (portee utilisateur) ; verifier avec : claude mcp list' }
  else { Warn 'Claude Code : claude mcp add a echoue ; voir docs/monitoring/claude-mcp.md' }
} else {
  Ok 'Claude Code non installe : seulement Claude Desktop'
}

Write-Host ''
Write-Host 'Termine. Fermez Claude Desktop completement (barre des taches : Quitter), rouvrez-le,' -ForegroundColor Green
Write-Host 'puis dans une conversation : "Liste les tableaux de bord Grafana d''e-Himaya".' -ForegroundColor Green
Write-Host 'Sur le serveur, effacez la copie : rm -rf ~/ehimaya-grafana-mcp' -ForegroundColor Yellow
