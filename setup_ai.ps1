$ErrorActionPreference = "Stop"

$ollama = Get-Command ollama -ErrorAction SilentlyContinue
$ollamaPath = $null
if ($ollama) {
    $ollamaPath = $ollama.Source
}
if (-not $ollama) {
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"),
        "C:\Program Files\Ollama\ollama.exe"
    )
    $ollamaPath = $candidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
}
if (-not $ollamaPath) {
    throw "Instale o Ollama para Windows em https://ollama.com/download/windows e abra o aplicativo. Depois execute este script novamente."
}

Write-Output "Baixando o modelo local qwen2.5:3b para as sugestões do VoxBridge..."
& $ollamaPath pull qwen2.5:3b
if ($LASTEXITCODE -ne 0) {
    throw "Não foi possível baixar o modelo. Confirme que o aplicativo Ollama está aberto e tente novamente."
}

Write-Output "Modelo pronto. Reinicie o VoxBridge e abra http://127.0.0.1:8000."
