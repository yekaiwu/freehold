# Freehold installer — Windows (PowerShell).
$ErrorActionPreference = "Stop"

if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Host "Freehold uses Ollama as its local inference engine (free, open source)."
    $answer = Read-Host "Install Ollama now via winget? [Y/n]"
    if ($answer -notin @("n", "N", "no")) {
        winget install Ollama.Ollama
    } else {
        Write-Host "Skipping. Install it later from https://ollama.com/download"
    }
}

if (Get-Command uvx -ErrorAction SilentlyContinue) {
    uvx freehold @args
} elseif (Get-Command pipx -ErrorAction SilentlyContinue) {
    pipx run freehold @args
} else {
    Write-Host "Tip: install uv (https://docs.astral.sh/uv/) for one-command runs."
    python -m pip install --user freehold
    freehold @args
}
