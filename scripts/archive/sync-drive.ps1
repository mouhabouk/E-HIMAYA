<#
ء-حماية / e-Himaya: مزامنة الأرشيف الرسمي مع Google Drive بعد كل دمج (طلب يامن 2026-11-15).

ما يفعله في كل تشغيل:
  1. يجلب آخر main إلى نسخة خاصة به (D:\E-HIMAYA-sync افتراضيا)، لا يلمس مجلد العمل D:\E-HIMAYA.
  2. إن لم يتغير main منذ آخر مزامنة يتوقف دون شيء.
  3. وإلا يعيد بناء الأرشيف بـ scripts/archive/build.py على القرص المحلي ثم ينسخ ما تغيّر إلى مجلد Drive (robocopy)، فيرفعه Google Drive وحده:
     00 الفهرس، 01-11 المراحل، 90 الوثائق والدليل، 99 الشيفرة والسجل. يبقى «80 - مكتبة المشروع» و«95» كما هما.
  4. يكتب بصمة main المزامَنة في .last-sync وسجلا تقنيا في sync.log داخل الأرشيف، ويضيف إلى Log.txt
     (E:\My Drive\MOUHABOUK\Log.txt افتراضيا، -DayLog لتغييره) مدخلا لكل تحيين: اليوم والتاريخ والساعة، طلبات
     الدمج التي دخلت بعناوينها، وعدد الملفات والأسطر المتغيرة والمجالات (apps، services، docs ...).

التثبيت مرة واحدة (PowerShell عادي، دون صلاحيات المدير):
  powershell -ExecutionPolicy Bypass -File D:\E-HIMAYA\scripts\archive\sync-drive.ps1 -Install
ينسخ نفسه إلى %LOCALAPPDATA%\e-himaya ويسجّل مهمة مجدولة «e-Himaya archive sync» تعمل كل 15 دقيقة (-EveryMinutes لتغييرها) وعند فتح الجلسة،
فيُحدَّث الأرشيف خلال ربع ساعة من كل دمج، وتتحدث النسخة المثبتة من main نفسه في كل تشغيل. للإزالة: -Uninstall. لتشغيل يدوي الآن: دون معامل، أو -Force للبناء ولو لم يتغير main.

يحتاج: Git for Windows (موجود)، و Python 3.12 (يثبَّت تلقائيا عبر winget إن غاب)، و Node.js مع Playwright اختياريا
لنسخ PDF (دونهما يُبنى الأرشيف بصيغة HTML فقط). إن كان المستودع خاصا، يستعمل Git بيانات الدخول المحفوظة في Windows.
#>
param(
  [string]$Archive = "E:\My Drive\MOUHABOUK\E-HIMAYA-Archive",
  [string]$Clone = "D:\E-HIMAYA-sync",
  [string]$Repo = "https://github.com/mouhabouk/E-HIMAYA.git",
  [string]$DayLog = "E:\My Drive\MOUHABOUK\Log.txt",
  [int]$EveryMinutes = 15,
  [switch]$Install,
  [switch]$Uninstall,
  [switch]$Force
)
$ErrorActionPreference = "Stop"
$TaskName = "e-Himaya archive sync"
[Console]::OutputEncoding = [Text.Encoding]::UTF8  # git and Python print UTF-8
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

$Installed = Join-Path $env:LOCALAPPDATA "e-himaya\sync-drive.ps1"
if ($Install) {
  # The task runs a stable copy, which every run refreshes from main (so the script follows the repository).
  New-Item -ItemType Directory -Force -Path (Split-Path $Installed) | Out-Null
  Copy-Item -Force $MyInvocation.MyCommand.Path $Installed
  $arg = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Installed`" -Archive `"$Archive`" -Clone `"$Clone`" -Repo `"$Repo`" -DayLog `"$DayLog`""
  # Through conhost --headless: where Windows Terminal is the default console (Windows 11), -WindowStyle Hidden
  # does not hide anything and each run left an empty PowerShell window (30/11, after #333). conhost --headless
  # opens no window at all; Windows 10 before 21H2 lacks the flag and falls back to the hidden PowerShell.
  $conhost = Join-Path $env:SystemRoot "System32\conhost.exe"
  $headless = (Test-Path $conhost) -and ([Environment]::OSVersion.Version.Build -ge 19044)
  $action = if ($headless) {
    New-ScheduledTaskAction -Execute $conhost -Argument "--headless powershell.exe $arg"
  } else {
    New-ScheduledTaskAction -Execute "powershell.exe" -Argument $arg
  }
  $every = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $EveryMinutes)
  $logon = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
  $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
  Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($every, $logon) -Settings $settings -Force | Out-Null
  Write-Host "Installed: '$TaskName' every $EveryMinutes min and at logon -> $Archive"
  exit 0
}
if ($Uninstall) {
  Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
  Write-Host "Removed: '$TaskName'"
  exit 0
}

# Git never asks anything: with the repository private and no saved sign-in, git and its credential manager waited
# for an answer in a window nobody sees; each run stayed open until the 2-hour limit and the windows piled up
# (30/11: about ten PowerShell windows). Now the fetch fails at once, the log says why, and the next run tries again.
$env:GIT_TERMINAL_PROMPT = "0"
$env:GCM_INTERACTIVE = "never"
$env:GIT_ASKPASS = ""
$env:SSH_ASKPASS = ""

New-Item -ItemType Directory -Force -Path $Archive | Out-Null
$log =Join-Path $Archive "sync.log"
function Log($m) { $line = "{0}  {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m; Add-Content -Path $log -Value $line -Encoding UTF8; Write-Host $line }

# One entry per update in the owner's Log.txt: the day and date, the merges it brings and what changed.
function Write-DayLog($from, $to) {
  $days = @("الأحد", "الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت")
  $now = Get-Date
  $range = if ($from) { "$from..$to" } else { "$to~1..$to" }
  $raw = (git -C $Clone log --first-parent --merges --format="%s%x1f%b%x1e" $range) -join "`n"
  $prs = foreach ($m in ($raw -split [char]0x1e | Where-Object { $_.Trim() })) {
    $subject, $body = $m.Trim() -split [char]0x1f, 2
    $n = if ($subject -match "#(\d+)") { "#$($Matches[1]) " } else { "" }
    $first = ("$body" -split "`n" | Where-Object { $_.Trim() } | Select-Object -First 1)
    $title = if ($first) { $first.Trim() } else { $subject }
    "   - $n$title"
  }
  $stat = (git -C $Clone diff --shortstat $range).Trim()
  $areas = git -C $Clone diff --name-only $range | ForEach-Object { ($_ -split "/")[0] } | Group-Object |
    Sort-Object Count -Descending | ForEach-Object { "$($_.Name) ($($_.Count))" }
  $lines = @(
    "",
    "==== $($days[[int]$now.DayOfWeek]) $($now.ToString('yyyy-MM-dd HH:mm')) ====",
    $(if ($from) { "تحيين الأرشيف: main من $($from.Substring(0,8)) إلى $($to.Substring(0,8))" } else { "أول مزامنة للأرشيف: main عند $($to.Substring(0,8))" }),
    "ما دُمج:"
  )
  $lines += if ($prs) { $prs } else { "   - (إيداعات مباشرة دون طلب دمج)" }
  $lines += "ما تغيّر: $(if ($stat) { $stat } else { 'لا ملفات' })"
  if ($areas) { $lines += "المجالات: $($areas -join '، ')" }
  [IO.File]::AppendAllText($DayLog, ($lines -join "`r`n") + "`r`n", (New-Object Text.UTF8Encoding $false))
}

try {
  # Python: needed by build.py; installed once if missing. A command that exists is not enough: the py launcher can
  # be present with no Python behind it (29/11: "No installed Python found!", exit 112), and the WindowsApps alias
  # only opens the Store. Each candidate must answer --version before it is used.
  function Find-Python {
    $ErrorActionPreference = "Continue"
    $cands = @()
    foreach ($n in @("py", "python", "python3")) {
      foreach ($c in @(Get-Command $n -All -ErrorAction SilentlyContinue)) { $cands += $c.Source }
    }
    $cands += @(Get-ChildItem -ErrorAction SilentlyContinue -Path @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python3*\python.exe"),
        (Join-Path $env:ProgramFiles "Python3*\python.exe")) | Sort-Object FullName -Descending | ForEach-Object FullName)
    foreach ($src in ($cands | Where-Object { $_ -and ($_ -notlike "*WindowsApps*") } | Select-Object -Unique)) {
      $a = if ((Split-Path $src -Leaf) -like "py.exe") { @("-3") } else { @() }
      $null = & $src @a --version 2>&1
      if ($LASTEXITCODE -eq 0) { return @{ Source = $src; Args = $a } }
    }
    return $null
  }
  $py = Find-Python
  if (-not $py) {
    Log "Python missing: installing Python 3.12 with winget"
    $ErrorActionPreference = "Continue"
    winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements 2>&1 | Out-Null
    $ErrorActionPreference = "Stop"
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
    $py = Find-Python
    if (-not $py) { throw "Python 3.12 is not usable after winget: install it from python.org, then run the task again" }
  }
  Log "Python: $($py.Source) $($py.Args -join ' ')"
  $pyArgs = $py.Args

  # The sync's own clone of main: never the working folder.
  if (-not (Test-Path (Join-Path $Clone ".git"))) {
    Log "Cloning $Repo into $Clone"
    git clone --quiet $Repo $Clone
    if ($LASTEXITCODE) { throw "git clone failed ($LASTEXITCODE)" }
  }
  git -C $Clone fetch --quiet --prune origin "+refs/heads/*:refs/remotes/origin/*"
  if ($LASTEXITCODE) { throw "git fetch failed ($LASTEXITCODE): the repository is private and this computer has no saved GitHub sign-in (run 'git -C `"$Clone`" fetch' once by hand and sign in), or there is no network" }
  $head = (git -C $Clone rev-parse origin/main).Trim()
  $stamp = Join-Path $Archive ".last-sync"
  $last = if (Test-Path $stamp) { (Get-Content $stamp -Raw).Trim() } else { "" }
  if ($head -eq $last -and -not $Force) { exit 0 }  # nothing merged since the last sync

  git -C $Clone checkout --quiet --force --detach origin/main
  if ($LASTEXITCODE) { throw "git checkout failed ($LASTEXITCODE)" }
  $fresh = Join-Path $Clone "scripts\archive\sync-drive.ps1"
  if (-not (Test-Path (Join-Path $Clone "scripts\archive\build.py"))) { throw "scripts/archive/build.py is not on main yet: merge the pull request that adds it" }
  if ((Test-Path $fresh) -and (Test-Path $Installed)) { Copy-Item -Force $fresh $Installed }
  $short = $head.Substring(0, 8)
  Log "main moved to ${short}: rebuilding the archive"

  # Windows PowerShell 5.1 turns a native command's stderr into an error record, and under "Stop" the first
  # stderr line ends the run (15/11: "ERROR: node:internal/modules/cjs/loader" when Playwright is missing).
  # Node and Python report through their exit codes, checked below.
  $ErrorActionPreference = "Continue"
  # Build on the local disk, then mirror into Drive: Google Drive's G: refuses files in a folder deleted and recreated
  # a moment earlier (29/11: WinError 3 on "90 - .../README.md"), and only the changed files get uploaded.
  $stage = "$Clone-build"
  if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
  $build = @((Join-Path $Clone "scripts\archive\build.py"), $stage)
  $node = Get-Command node -ErrorAction SilentlyContinue
  if ($node) {
    Push-Location $env:TEMP; node -e "require('playwright')" 2>$null; $hasPw = ($LASTEXITCODE -eq 0); Pop-Location
    if ($hasPw) { $build += "--pdf" } else { Log "Playwright not found: HTML only, no PDF this time" }
  }
  & $py.Source @pyArgs @build 2>&1 | ForEach-Object { Log "  $_" }
  if ($LASTEXITCODE) { throw "build.py failed ($LASTEXITCODE)" }
  # Mirror; "80 - مكتبة المشروع", "95 - الخيوط والمتابعة" and the sync's own files stay as they are in Drive.
  robocopy $stage $Archive /MIR /R:3 /W:5 /NP /NFL /NDL /NJH /XD "80 - مكتبة المشروع" "95 - الخيوط والمتابعة" /XF ".last-sync" "sync.log" "desktop.ini" 2>&1 |
    Where-Object { "$_".Trim() } | ForEach-Object { Log "  $_" }
  if ($LASTEXITCODE -ge 8) { throw "robocopy to Drive failed ($LASTEXITCODE): is Google Drive for desktop running and signed in?" }
  $ErrorActionPreference = "Stop"
  Set-Content -Path $stamp -Value $head -Encoding ASCII
  Write-DayLog $last $head
  Log "Done: archive at $short, Google Drive uploads the changes"
}
catch {
  Log "ERROR: $($_.Exception.Message)"
  exit 1
}
