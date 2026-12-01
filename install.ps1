# PowerShell wrapper for Indian Legal Expert Agent installer
$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
python "$ScriptDir\install.py" $args
