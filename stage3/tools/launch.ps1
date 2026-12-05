$ErrorActionPreference='Stop'
$stageRoot=Split-Path $PSScriptRoot -Parent
$codeRoot=Split-Path $stageRoot -Parent
Set-Location -LiteralPath $codeRoot
$runner=Join-Path $codeRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $runner)) {
    python -m venv .venv
    if ($LASTEXITCODE) { throw 'Python environment creation failed.' }
}
& $runner -c "import importlib.util as u,sys;sys.exit(int(any(u.find_spec(x) is None for x in ('flask','dotenv','pyodbc'))))" 2>$null
if ($LASTEXITCODE) {
    & $runner -m pip install -r stage3/requirements.txt
    if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
}
if (-not (Test-Path -LiteralPath (Join-Path $stageRoot '.env'))) {
    $newDatabase='MilkTeaShopV20_Demo_'+[Guid]::NewGuid().ToString('N').Substring(0,8)
    & $runner -m stage3.tools.install --database $newDatabase
    if ($LASTEXITCODE) { throw 'Database setup failed. Check the SQL Server service and ODBC Driver 18.' }
}
$nameLine=Get-Content -LiteralPath (Join-Path $stageRoot '.env') | Where-Object { $_ -like 'DB_NAME=*' }
$dbName=$nameLine.Substring(8)
Write-Host ('Local accounts: '+(Join-Path $codeRoot ('stage2\private\'+$dbName+'_accounts.json')))
if (-not $env:PORT) { $env:PORT='5000' }
Write-Host ('Open http://127.0.0.1:'+$env:PORT)
& $runner -m stage3
exit $LASTEXITCODE
