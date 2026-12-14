$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python server.py
if ($LASTEXITCODE -ne 0) {
    throw "Could not start the VoxBridge server."
}
