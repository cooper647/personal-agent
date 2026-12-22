param(
    [int]$Port = 8010,
    [string]$Bind = "127.0.0.1"
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
python -m uvicorn app.main:app --host $Bind --port $Port
