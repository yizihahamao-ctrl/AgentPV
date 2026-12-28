$ErrorActionPreference = 'Stop'
$taskManifest = Join-Path $PSScriptRoot '.runtime/services.json'
if (-not (Test-Path -LiteralPath $taskManifest)) { Write-Output 'No local service manifest.'; return }
$taskServices = Get-Content -Raw -LiteralPath $taskManifest | ConvertFrom-Json
foreach ($taskService in $taskServices) {
    $taskParent = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $taskService.launcher_pid)
    if ($taskParent -and $taskParent.ExecutablePath -eq (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') -and [Math]::Abs(($taskParent.CreationDate - [datetime]$taskService.launched_at).TotalSeconds) -lt 15) {
        $taskChildren = Get-CimInstance Win32_Process -Filter ("ParentProcessId=" + $taskParent.ProcessId)
        foreach ($taskChild in $taskChildren) {
            if ($taskChild.Name -match '^python(w)?\.exe$' -and $taskChild.CreationDate -ge $taskParent.CreationDate) { Stop-Process -Id $taskChild.ProcessId -ErrorAction SilentlyContinue }
        }
        Stop-Process -Id $taskParent.ProcessId -ErrorAction SilentlyContinue
        Write-Output ('Stopped ' + $taskService.name)
    } else {
        Write-Output ('Skipped ' + $taskService.name + ': saved process is no longer present or identity changed.')
    }
}
