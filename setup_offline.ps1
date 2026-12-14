$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    throw "Could not install offline translation dependencies."
}

python setup_offline.py
if ($LASTEXITCODE -ne 0) {
    throw "Could not download offline speech and translation models."
}
