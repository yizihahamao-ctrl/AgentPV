$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$taskPython = Join-Path $taskRoot '.venv\Scripts\python.exe'
$taskRuntime = Join-Path $taskRoot '.runtime'
if (-not (Test-Path -LiteralPath $taskPython)) { throw 'Project .venv is missing.' }
foreach ($taskRequired in @('models/model.onnx','models/model.onnx.data','data/processed/metadata.json','data/processed/X_test.npy','data/processed/y_test.npy')) {
    if (-not (Test-Path -LiteralPath (Join-Path $taskRoot $taskRequired))) { throw "Missing runtime file: $taskRequired" }
}
New-Item -ItemType Directory -Force -Path $taskRuntime | Out-Null
$env:PYTHONPATH = $taskRoot
$env:PYTHONIOENCODING = 'utf-8'
$taskServices = @(
    @{Name='agent'; Port=8002; Args=@('-m','uvicorn','cloud.agent_service:app','--host','127.0.0.1','--port','8002')},
    @{Name='edge'; Port=8001; Args=@('-m','uvicorn','edge.edge_service:app','--host','127.0.0.1','--port','8001')},
    @{Name='dashboard'; Port=8501; Args=@('-m','streamlit','run','dashboard/app.py','--server.address','127.0.0.1','--server.port','8501','--server.headless','true','--browser.gatherUsageStats','false')}
)
foreach ($taskService in $taskServices) {
    if (Get-NetTCPConnection -State Listen -LocalPort $taskService.Port -ErrorAction SilentlyContinue) {
        throw ("Port " + $taskService.Port + " is already in use. Check the running service before starting another copy.")
    }
}
$taskStarted = @()
foreach ($taskService in $taskServices) {
    $taskProcess = Start-Process -FilePath $taskPython -ArgumentList $taskService.Args -WorkingDirectory $taskRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $taskRuntime ($taskService.Name + '.out.log')) -RedirectStandardError (Join-Path $taskRuntime ($taskService.Name + '.err.log'))
    $taskStarted += @{name=$taskService.Name; launcher_pid=$taskProcess.Id; port=$taskService.Port; launched_at=(Get-Date).ToString('o')}
}
$taskStarted | ConvertTo-Json | Set-Content -Encoding UTF8 -LiteralPath (Join-Path $taskRuntime 'services.json')
Write-Output 'Services starting. Dashboard: http://127.0.0.1:8501'
Write-Output ('Logs: ' + $taskRuntime)
