# Installs the plugins in plugins.txt into Claude Code (Windows). Safe to re-run.
# ASCII only: Windows PowerShell 5.1 misreads UTF-8 files without a BOM.
Set-Location $PSScriptRoot
foreach ($tool in 'claude', 'git') {
  if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
    Write-Host "$tool blev ikke fundet. Installer det og start igen."
    exit 1
  }
}

$failed = @()
$added = @{}
foreach ($line in Get-Content plugins.txt) {
  if ($line -notmatch '^(on|off)\s+(\S+)\s+(\S+)') { continue }
  $status, $plugin, $repo = $Matches[1], $Matches[2], $Matches[3]
  Write-Host "==> $plugin ($status)"
  if (-not $added[$repo]) {
    claude plugin marketplace add $repo
    $added[$repo] = $true
  }
  claude plugin install $plugin --scope user
  if ($LASTEXITCODE -ne 0) {
    $failed += $plugin
  } elseif ($status -eq 'off') {
    claude plugin disable $plugin --scope user
    if ($LASTEXITCODE -ne 0) { $failed += "$plugin (kunne ikke deaktiveres)" }
  }
}

Write-Host ''
foreach ($tool in 'node', 'uv', 'bun') {
  if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
    Write-Host "Mangler: $tool (se README.md for hvilke plugins der bruger det)"
  }
}
if ($failed) {
  Write-Host "Fejlede:`n  $($failed -join "`n  ")"
  exit 1
}
Write-Host 'Installationen er slut. Genstart Claude Code.'
