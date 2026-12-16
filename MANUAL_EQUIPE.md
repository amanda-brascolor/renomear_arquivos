# Manual da equipe — Renomear documentos do contas a pagar

Este programa lê os PDFs de cada dia, encontra o título do `_ESPELHO` de cada documento e cria uma **cópia** com o nome no padrão da área. **Os PDFs originais nunca são alterados.**

## Antes de começar (uma vez por computador)

1. Copie a pasta do programa para o computador (ou use a pasta compartilhada).
2. Clique com o botão direito em `instalar.ps1` → **Executar com o PowerShell**.
   - Ele instala as bibliotecas e o leitor de texto (Tesseract, em português). Se o Python não estiver instalado, ele mostra o comando para instalar.
   - No fim deve aparecer **"Instalacao concluida"**. Se aparecer **FALTA**, siga a instrução da linha ou chame o suporte.

## Uso no dia a dia

### 1. Organize a pasta do mês

```text
1) PAGAR\2026\06) JUN\
    DIA 01\   _ESPELHO.pdf + os PDFs do dia
    DIA 02\   _ESPELHO.pdf + os PDFs do dia
    ...
```

Cada pasta de dia precisa ter o seu `_ESPELHO`. Um dia sem `_ESPELHO` vai inteiro para revisão.

**`_ESPELHO` sem texto.** Quando o relatório é salvo pela impressora **"Microsoft Print to PDF"**, as letras viram desenho (o Ctrl+F não encontra nada no PDF). O programa então lê o `_ESPELHO` por OCR: é mais lento (cerca de 1 minuto por `_ESPELHO`) e o resultado é conferido com os totais impressos do relatório. Na janela, a etapa 5 mostra **"(lido por OCR) -> OK"** quando tudo confere. Se aparecer outra coisa no lugar de OK, confira esse dia com atenção ou salve o relatório do ERP como PDF com texto, como nos meses anteriores.

### 2. Rode o programa

1. Dê dois cliques em **`RENOMEAR.bat`**.
2. Escolha a **pasta do mês** (ex.: `06) JUN`), não a pasta de um dia.
3. Responda:
   - **Sim:** cria as cópias renomeadas.
   - **Não:** só simula, sem criar nada (útil para conferir antes).
4. Aguarde. **Na primeira vez em um mês pode levar mais de 1 hora**, por causa dos PDFs digitalizados. Rodar de novo o mesmo mês é rápido.
5. No fim, a pasta `_RENOMEADOS` e a planilha de revisão abrem sozinhas.

### 3. Confira o resultado

Tudo fica em `<pasta do mês>\_RENOMEADOS\`:

| O quê | Onde |
|---|---|
| Cópias renomeadas | `_RENOMEADOS\DIA xx\` |
| Documentos que o sistema não decidiu | `_RENOMEADOS\DIA xx\_REVISAO\` (com o nome original) |
| Planilha de revisão | `_RENOMEADOS\_RELATORIO_REVISAO.xlsx` |

**Padrão dos nomes**

```text
07 0001376953 Fornecedor.pdf              cobrança do título 07
07 COMP. 0001376953 Fornecedor.pdf        comprovante do título 07
03-05 0000001234 Transportadora.pdf       um documento para os títulos 03 a 05
01, 02, 05 COMP. 0000001234 Fornec.pdf    um comprovante para os títulos 01, 02 e 05
```

### 4. Trate a revisão

Abra `_RELATORIO_REVISAO.xlsx`:

- **Aba "Documentos em revisão":** cada linha é um PDF que precisa de nome manual. A coluna **Motivo** explica o porquê; **Títulos candidatos** mostra os contadores possíveis; o link **Abrir PDF** abre o arquivo. Renomeie a cópia em `_REVISAO` à mão e anote na coluna de observação.
- **Aba "Títulos sem comprovante":** títulos do `_ESPELHO` que exigem comprovante e não têm nenhum. Verifique se o comprovante está na revisão, em outro dia ou se faltou digitalizar.

## Rodar de novo

- Corrigiu algo (ex.: colocou um `_ESPELHO` que faltava)? Rode de novo.
- Para recriar todas as cópias, **apague ou renomeie a pasta `_RENOMEADOS`** antes. O programa nunca sobrescreve um arquivo que já existe.

## Cuidados

- A planilha e as cópias têm dados financeiros reais: mantenha-as na rede interna.
- Não renomeie nem mova os PDFs originais enquanto o programa está rodando.
- Erro na janela preta? Tire um print e envie ao suporte (Inovação).
