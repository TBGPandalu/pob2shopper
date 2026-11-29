$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$uv = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uv) {
    throw "uv 未安装。请先运行 .\install.ps1"
}

& $uv.Source --directory $root run pob2shopper serve --host 127.0.0.1 --port 8877

