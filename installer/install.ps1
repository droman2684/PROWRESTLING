# WRC14.6 Empire Sports Pro Wrestling installer (per-user, no admin rights needed).
#
#   Install.bat                      double-click: installs to %LOCALAPPDATA%\EmpireProWrestling
#   install.ps1 -Dest D:\Games\EPW   somewhere else
#   install.ps1 -Uninstall           removes the program files and shortcuts (saves are kept)
#
# Saves and settings (*_save.json, game_settings.json, controls.json, custom_wrestlers.json,
# roster_overrides.json, exports\) in the install folder are never overwritten or removed.
param(
    [string]$Dest = (Join-Path $env:LOCALAPPDATA "EmpireProWrestling"),
    [switch]$Uninstall,
    [switch]$NoShortcuts,
    [switch]$Quiet
)
$ErrorActionPreference = "Stop"
$App = "Empire Sports Pro Wrestling"
$Exe = "EmpireProWrestling.exe"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Src = Join-Path $Here "EmpireProWrestling"
$StartMenu = Join-Path ([Environment]::GetFolderPath("Programs")) "$App.lnk"
$Desktop = Join-Path ([Environment]::GetFolderPath("Desktop")) "$App.lnk"
$Keep = @("*_save.json", "*_save.json.bak", "career_slot_*.json", "game_settings.json", "controls.json",
          "match_records.json", "custom_wrestlers.json", "custom_titles.json", "custom_arenas.json",
          "roster_overrides.json", "custom_legends.json", "crash_report.log")

function Say($m) { if (-not $Quiet) { Write-Host $m } }

if (Get-Process -Name "EmpireProWrestling" -ErrorAction SilentlyContinue) {
    throw "$App is running. Close it, then run the installer again."
}

if ($Uninstall) {
    foreach ($p in @("_internal", $Exe, "uninstall.ps1", "Uninstall.bat", "VERSION.txt")) {
        $t = Join-Path $Dest $p
        if (Test-Path $t) { Remove-Item -Recurse -Force $t }
    }
    foreach ($l in @($StartMenu, $Desktop)) { if (Test-Path $l) { Remove-Item -Force $l } }
    Say "$App removed from $Dest (your saves and settings were kept)."
    exit 0
}

if (-not (Test-Path (Join-Path $Src $Exe))) { throw "The game files are missing next to the installer ($Src)." }
New-Item -ItemType Directory -Force $Dest | Out-Null
# The program: replace _internal wholly (stale files from an older version must not linger), copy the exe.
$int = Join-Path $Dest "_internal"
if (Test-Path $int) { Remove-Item -Recurse -Force $int }
Copy-Item -Recurse (Join-Path $Src "_internal") $int
Copy-Item -Force (Join-Path $Src $Exe) (Join-Path $Dest $Exe)
Get-ChildItem $Src -File | Where-Object { $_.Name -ne $Exe } | ForEach-Object {
    $target = Join-Path $Dest $_.Name
    $isSave = $false
    foreach ($k in $Keep) { if ($_.Name -like $k) { $isSave = $true } }
    if (-not ($isSave -and (Test-Path $target))) { Copy-Item -Force $_.FullName $target }
}
Copy-Item -Force $MyInvocation.MyCommand.Path (Join-Path $Dest "uninstall.ps1")
Set-Content -Encoding ascii (Join-Path $Dest "Uninstall.bat") "@powershell -NoProfile -ExecutionPolicy Bypass -File `"%~dp0uninstall.ps1`" -Uninstall -Dest `"%~dp0.`""

if (-not $NoShortcuts) {
    $sh = New-Object -ComObject WScript.Shell
    foreach ($l in @($StartMenu, $Desktop)) {
        $s = $sh.CreateShortcut($l)
        $s.TargetPath = Join-Path $Dest $Exe
        $s.WorkingDirectory = $Dest
        $s.Description = $App
        $s.Save()
    }
}
Say "$App installed to $Dest"
