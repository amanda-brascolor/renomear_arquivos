# Instalacao do renomeador de documentos do contas a pagar (Brascolor).
# Rodar uma vez em cada computador, a partir da pasta do projeto:
#   powershell -ExecutionPolicy Bypass -File .\instalar.ps1
# O script confere cada pre-requisito, instala o que falta e diz o que nao conseguiu fazer.

$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot
$ok = $true

function Write-Passo($texto) { Write-Host "`n== $texto" -ForegroundColor Cyan }
function Write-Falha($texto) { Write-Host "   FALTA: $texto" -ForegroundColor Yellow; $script:ok = $false }

# 1. Python ------------------------------------------------------------------
Write-Passo "Python"
$python = $null
foreach ($cmd in @("py", "python")) {
    if (Get-Command $cmd -ErrorAction SilentlyContinue) { $python = $cmd; break }
}
if (-not $python) {
    Write-Falha "Python nao encontrado. Instale pelo comando abaixo e rode este script de novo:"
    Write-Host "   winget install --id Python.Python.3.13 --exact"
    exit 1
}
& $python --version

# 2. Ambiente virtual e dependencias -----------------------------------------
Write-Passo "Ambiente virtual (.venv) e dependencias"
$venvPython = Join-Path $raiz ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    & $python -m venv (Join-Path $raiz ".venv")
}
& $venvPython -m pip install --upgrade pip --quiet
& $venvPython -m pip install -r (Join-Path $raiz "requirements.txt") --quiet
if ($LASTEXITCODE -ne 0) { Write-Falha "erro ao instalar as dependencias de requirements.txt" }
else { Write-Host "   dependencias instaladas" }

# 3. Tesseract OCR e idioma portugues ------------------------------------------
Write-Passo "Tesseract OCR"
$tesseract = if ($env:TESSERACT_CMD) { $env:TESSERACT_CMD } else { Join-Path $env:LOCALAPPDATA "Programs\Tesseract-OCR\tesseract.exe" }
if (-not (Test-Path $tesseract)) {
    Write-Host "   instalando Tesseract (UB Mannheim) pelo winget..."
    winget install --id UB-Mannheim.TesseractOCR --exact --accept-package-agreements
}
if (-not (Test-Path $tesseract)) {
    Write-Falha "tesseract.exe nao encontrado em $tesseract. Instale o Tesseract ou defina a variavel TESSERACT_CMD."
} else {
    $tessdata = Join-Path (Split-Path $tesseract) "tessdata"
    $por = Join-Path $tessdata "por.traineddata"
    if (-not (Test-Path $por)) {
        Write-Host "   baixando o idioma portugues (tessdata_fast)..."
        Invoke-WebRequest "https://github.com/tesseract-ocr/tessdata_fast/raw/main/por.traineddata" -OutFile $por
    }
    if (Test-Path $por) { Write-Host "   Tesseract e idioma portugues ok" }
    else { Write-Falha "idioma portugues (por.traineddata) nao encontrado em $tessdata" }
}

# 4. Verificacao final ---------------------------------------------------------
Write-Passo "Verificacao"
Push-Location $raiz
try {
    & $venvPython -c "import pdfplumber, pypdfium2, PIL, zxingcpp; print('   bibliotecas ok')"
    if ($LASTEXITCODE -ne 0) { Write-Falha "alguma biblioteca nao carregou" }
} finally { Pop-Location }

if ($ok) {
    Write-Host "`nInstalacao concluida. Para usar, de dois cliques em RENOMEAR.bat." -ForegroundColor Green
} else {
    Write-Host "`nInstalacao incompleta: resolva os itens marcados com FALTA e rode de novo." -ForegroundColor Yellow
    exit 1
}
