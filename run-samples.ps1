# Run the alteryx-doc skill on every sample and save the results to results/.
# Usage: .\run-samples.ps1 [-Tag run1]   (needs Claude Code CLI, logged in, and Python 3)
param([string]$Tag = "latest")
$ErrorActionPreference = 'Stop'
# Read the CLI's UTF-8 output as UTF-8 (Windows PowerShell 5.1 defaults to the ANSI code page).
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-Location $PSScriptRoot
$dir = "results/$Tag"
New-Item -ItemType Directory -Force $dir | Out-Null
foreach ($s in Get-ChildItem samples -Filter *.yxmd) {
    Write-Host "== samples/$($s.Name)"
    claude -p "/alteryx-doc samples/$($s.Name) (Print the result only. Do not write files.)" --allowedTools Read Glob Grep "Bash(python:*)" | Out-File -Encoding utf8 ("$dir/" + $s.BaseName + ".md")
}
Write-Host "DONE -> $dir"
