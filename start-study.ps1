param([switch]$NoOpen)
$ErrorActionPreference = 'Stop'
$studyRoot = $PSScriptRoot
$studyUrl = 'http://127.0.0.1:8766/'
$studyRunning = $false
try {
    $studyHealth = Invoke-RestMethod -Uri ($studyUrl + 'api/health') -TimeoutSec 2
    $studyRunning = $studyHealth.ok -and $studyHealth.storage -eq 'SQLite'
} catch {}
if (-not $studyRunning) {
    $studyVenvPython = Join-Path $studyRoot '.venv\Scripts\python.exe'
    $studyPython = if (Test-Path -LiteralPath $studyVenvPython) { $studyVenvPython } else { (Get-Command python -ErrorAction Stop).Source }
    Start-Process -FilePath $studyPython -ArgumentList @('"' + (Join-Path $studyRoot 'server.py') + '"') -WorkingDirectory $studyRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $studyRoot 'server.log') -RedirectStandardError (Join-Path $studyRoot 'server-error.log') | Out-Null
    for ($studyAttempt = 0; $studyAttempt -lt 25; $studyAttempt++) {
        Start-Sleep -Milliseconds 200
        try { $studyHealth = Invoke-RestMethod -Uri ($studyUrl + 'api/health') -TimeoutSec 1; if ($studyHealth.ok) { $studyRunning = $true; break } } catch {}
    }
}
if (-not $studyRunning) { throw 'Server did not start. Check server-error.log and whether port 8766 is already in use.' }
if (-not $NoOpen) { Start-Process $studyUrl }
