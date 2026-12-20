# 윈도우 실행: llama-server(Qwen) + 앱.   powershell -ExecutionPolicy Bypass -File start.ps1
# 설정은 환경변수로 준다(docs\운영_안내서.md). -AppOnly 를 붙이면 앱만 실행한다.
param(
  [string]$LlamaDir = "C:\ft\dl\llamacpp-b13364\bin",
  [string]$BaseGguf = "C:\ft\dl\qwen3-8b-gguf\Qwen3-8B-Q4_K_M.gguf",
  [string]$LoraGguf = "C:\ft\gguf\lora-full-ep2-f16.gguf",
  [string]$Python   = "C:\ft\webapp-venv\Scripts\python.exe",
  [string]$Poppler  = "C:\ft\dl\poppler\x\poppler-26.09.0\Library\bin",
  [switch]$AppOnly
)
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
if (Test-Path $Poppler) { $env:PATH = "$Poppler;$env:PATH" }
$llama = $null
try {
  if (-not $AppOnly) {
    $llama = Start-Process -PassThru -WindowStyle Minimized -FilePath (Join-Path $LlamaDir "llama-server.exe") -ArgumentList @(
      "-m", "`"$BaseGguf`"", "--lora", "`"$LoraGguf`"", "-c", "4608", "-ngl", "99", "-np", "1", "--host", "127.0.0.1", "--port", "8080")
    Write-Host "llama-server 시작 (PID $($llama.Id)). 모델을 읽는 데 1~2분 걸립니다."
  }
  Push-Location (Split-Path -Parent $MyInvocation.MyCommand.Path)
  & $Python -m opis_web serve
} finally {
  Pop-Location -ErrorAction SilentlyContinue
  if ($llama) { Stop-Process -Id $llama.Id -ErrorAction SilentlyContinue }
}
