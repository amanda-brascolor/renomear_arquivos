# Atalho da equipe: escolhe a pasta do mes, roda o fluxo completo e abre o resultado.
# Normalmente aberto por RENOMEAR.bat (dois cliques).

Add-Type -AssemblyName System.Windows.Forms
$raiz = $PSScriptRoot
$python = Join-Path $raiz ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    [System.Windows.Forms.MessageBox]::Show("O programa ainda nao foi instalado neste computador.`nRode instalar.ps1 primeiro (veja o MANUAL_EQUIPE.md).", "Renomear documentos") | Out-Null
    exit 1
}

$dialogo = New-Object System.Windows.Forms.FolderBrowserDialog
$dialogo.Description = "Escolha a pasta do MES (ex.: 1) PAGAR\2026\06) JUN), que contem as pastas de cada dia com o _ESPELHO."
if ($dialogo.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { exit 0 }
$pasta = $dialogo.SelectedPath

$resposta = [System.Windows.Forms.MessageBox]::Show(
    "Pasta: $pasta`n`nSIM = criar as copias renomeadas em _RENOMEADOS`nNAO = so simular (nao cria copias)`n`nOs PDFs originais nunca sao alterados.",
    "Renomear documentos", [System.Windows.Forms.MessageBoxButtons]::YesNoCancel)
if ($resposta -eq [System.Windows.Forms.DialogResult]::Cancel) { exit 0 }

$argumentos = @((Join-Path $raiz "processar_pasta.py"), "--pasta", $pasta)
if ($resposta -eq [System.Windows.Forms.DialogResult]::Yes) { $argumentos += "--executar" }

Write-Host "Processando $pasta" -ForegroundColor Cyan
Write-Host "A primeira vez em um mes pode levar mais de 1 hora (leitura dos PDFs digitalizados). Nao feche esta janela.`n"
Push-Location $raiz
try { & $python @argumentos; $codigo = $LASTEXITCODE } finally { Pop-Location }

if ($codigo -ne 0) {
    Write-Host "`nO processamento terminou com erro (codigo $codigo). Envie esta janela para o suporte." -ForegroundColor Red
} elseif ($resposta -eq [System.Windows.Forms.DialogResult]::Yes) {
    $saida = Join-Path $pasta "_RENOMEADOS"
    Write-Host "`nConcluido. Abrindo $saida" -ForegroundColor Green
    Invoke-Item $saida
    $planilha = Join-Path $saida "_RELATORIO_REVISAO.xlsx"
    if (Test-Path $planilha) { Invoke-Item $planilha }
} else {
    Write-Host "`nSimulacao concluida. Nada foi copiado. Rode de novo e escolha SIM para criar as copias." -ForegroundColor Green
}
Read-Host "`nPressione Enter para fechar"
