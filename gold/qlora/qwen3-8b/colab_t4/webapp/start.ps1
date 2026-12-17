# 취약속성 도출 웹 시스템 실행: llama-server(모델) + 웹 서버.
# 사용: powershell -ExecutionPolicy Bypass -File webapp\start.ps1   → 브라우저에서 http://127.0.0.1:8770
param(
  [string]$LlamaDir = "C:\ft\dl\llamacpp-b13364\bin",
  [string]$BaseGguf = "C:\ft\dl\qwen3-8b-gguf\Qwen3-8B-Q4_K_M.gguf",
  [string]$LoraGguf = "C:\ft\gguf\lora-full-ep2-f16.gguf",
  [string]$Python   = "C:\ft\webapp-venv\Scripts\python.exe",
  [string]$Poppler  = "C:\ft\dl\poppler\x\poppler-26.09.0\Library\bin\pdftotext.exe",  # poppler pdftotext (정답셋과 같은 문단 분리)
  [int]$WebPort = 8770,
  [int]$LlamaPort = 8080
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

$llama = Start-Process -PassThru -WindowStyle Minimized -FilePath (Join-Path $LlamaDir "llama-server.exe") -ArgumentList @(
  "-m", $BaseGguf, "--lora", $LoraGguf, "-c", "4608", "-ngl", "99", "-np", "1",
  "--host", "127.0.0.1", "--port", "$LlamaPort")
Write-Host "llama-server 시작 (PID $($llama.Id)) — 모델 적재에 1~2분 걸립니다."

$env:LLAMA_SERVER = "http://127.0.0.1:$LlamaPort"
if ($Poppler) { $env:PDFTOTEXT = $Poppler }
try {
  Push-Location $here
  & $Python -m uvicorn app:app --host 127.0.0.1 --port $WebPort
} finally {
  Pop-Location
  Stop-Process -Id $llama.Id -ErrorAction SilentlyContinue
}
