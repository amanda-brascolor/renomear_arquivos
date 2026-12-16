# Projeto de Renomeacao de Arquivos Brascolor

## Como usar (fluxo completo)

Um comando processa a pasta do mes inteira (subpastas de cada dia, cada uma com o seu `_ESPELHO`):

```powershell
.venv\Scripts\python.exe processar_pasta.py --pasta "<pasta do mes>" --executar
```

- A pasta de saida padrao e `_RENOMEADOS`, dentro da pasta do mes (use `--saida` para outra). Subpastas que comecam com `_` sao ignoradas na leitura.

- Os PDFs originais **nunca** sao alterados: o resultado e uma **copia** renomeada na pasta de saida, na mesma estrutura de subpastas.
- Sem `--executar`, nada e copiado: so o plano (`renomeacao.csv`), para conferir antes.
- Documentos que o sistema nao decidiu com seguranca vao para a subpasta `_REVISAO` de cada dia, com o nome original. O motivo fica na coluna `motivo` do plano.
- Os CSVs de trabalho ficam em `trabalho/<nome da pasta>/` e tem dados reais; ficam fora do Git.
- **Planilha de revisao para a equipe:** com `--executar`, a pasta de saida ganha `_RELATORIO_REVISAO.xlsx`, com duas abas: *Documentos em revisao* (dia, arquivo, link para abrir o PDF, tipo, motivo em frase clara, titulos candidatos) e *Titulos sem comprovante* (dia, contador, fornecedor, NF, valor, vencimento). Sem `--executar`, a mesma planilha fica em `trabalho/<nome da pasta>/relatorio_revisao.xlsx`, com link para o original. Tem dados reais: nao compartilhar fora da rede interna.

**Padrao do nome final** (confirmado com a area em 15/12/2026): contador do `_ESPELHO` + NRO NF + nome do fornecedor. O valor e o codigo de barras nao entram no nome.

```text
07 0001376953 Fornecedor Exemplo.pdf          cobranca (boleto, nota fiscal, fatura, recibo...)
07 COMP. 0001376953 Fornecedor Exemplo.pdf    comprovante de pagamento
03-05 0000001234 Transportadora Exemplo.pdf   um documento para varios titulos
01, 02, 05 COMP. 0000001234 Transportadora Exemplo.pdf   um comprovante para varios titulos (cada contador)
```

O nome do fornecedor e cortado em 30 caracteres, numa fronteira de palavra. Nomes repetidos no mesmo dia ganham ` (2)`, ` (3)`...

**Desempenho na amostra** (janeiro e fevereiro de 2026, comparado com a renomeacao manual corrigida pela area): quando o sistema decide sozinho, acerta o titulo em 98,7% (janeiro) e 99,2% (fevereiro). Cerca de 11% dos documentos vao para revisao. Detalhes em `relatorio_associacao.md`.

**Metricas no resumo do comando** (aparecem na tela ao final de cada etapa):

- Etapa 6, linha `gabarito:` - decisao do sistema contra o nome manual dos arquivos. Taxa de acerto = CERTO / (CERTO + ERRADO). REVISAO = enviados para revisao; SEM_GABARITO = sem nome manual para comparar.
- Etapa 8, linha `comparacao com nome manual:` - nome planejado contra o nome atual. MESMO_TITULO (mesmo contador e mesma marca COMP.), SO_MARCA_COMP (mesmo contador, so a marca de comprovante difere), TITULO_DIFERENTE, SEM_NOME_MANUAL, e o percentual de mesmo titulo.
- Etapa 5 - `OK` por dia; `TOTAL_GRUPO_DIVERGENTE` indica um `_ESPELHO` para conferir.

O nome manual pode ter erros: e uma referencia, nao a verdade. Primeira rodada de um mes demora (OCR, ~2 h em junho); as seguintes reaproveitam o texto em `textos_cache/`. Ao repetir `--executar`, as copias ja existentes nao sao sobrescritas; apague ou renomeie a `_RENOMEADOS` anterior para recriar tudo.

Etapas (cada uma tambem pode ser rodada sozinha): inventario e OCR -> texto -> codigos de barras -> tipo documental -> leitura do `_ESPELHO` -> associacao -> conferencia por titulo -> nome final (`renomear.py`).

## Diagnostico local de candidatos a codigos em PDFs (implementado)

O modulo leitura_codigo.py analisa a pasta amostra/arquivos_pdf sem alterar os PDFs e ignora _ESPELHO. Ele executa extracao textual por pagina com pdfplumber e leitura visual de forma independente, renderizando em memoria com pypdfium2 e pre-processando variantes com Pillow. A decodificacao tenta pyzbar com ZBar quando disponivel e usa zxing-cpp como alternativa compativel com Windows. PyMuPDF nao participa do caminho de execucao; esta apenas em requirements-dev.txt para fixtures sinteticas.

Os resultados sao consolidados em CSV, com uma linha por candidato e campos de auditoria da validacao. A camada independente em validacao_codigos.py valida arrecadacao 48/44, boleto bancario 47/44, chaves DFe de modelos suportados e BR Code Pix; tambem identifica numeros de controle rotulados e preserva QR/formatos desconhecidos. A normalizacao de validacao aceita somente digitos e separadores de apresentacao conhecidos; o valor original permanece disponivel. DV invalido nunca e corrigido nem descartado. QR Pix e URLs nao Pix sao analisados localmente, sem requisicoes externas. O CSV pode conter codigos e payloads completos e deve ser tratado como dado sensivel.

A validade estrutural nao confirma existencia, titularidade, vigencia ou pagamento. Um documento sem candidato recebe LEITURA_INCONCLUSIVA, salvo quando o texto identifica explicitamente categorias administrativas nao financeiras; ausencia de leitura, por si so, nao prova ausencia de codigo. A classificacao do documento distingue codigo identificado, outro identificador, formato desconhecido, ausencia observada com evidencia documental e leitura inconclusiva. Tipos diferentes de identificadores coexistem; o numero de controle explicitamente rotulado nao compete com a linha de boleto.

Dependencias de execucao fixadas: pdfplumber 0.11.11 (MIT), Pillow 13.0.0 (HPND), pypdfium2 5.15.2 (Apache-2.0/BSD-3-Clause; PDFium BSD), pyzbar 0.1.9 (MIT; requer ZBar nativo LGPL-2.1-or-later) e zxing-cpp 3.2.1 (Apache-2.0). PyMuPDF 1.28.2 (AGPL-3.0-or-later ou comercial) e dependencia exclusiva de desenvolvimento. O ambiente local usa Python 3.15.2; a versao minima ainda nao foi definida.

Instalacao e execucao: python -m pip install -r requirements.txt e python leitura_codigo.py. Use --pasta e --saida para outros caminhos. O CSV registra codigos completos, candidatos e payloads QR; mantenha-o em local controlado e nao o compartilhe em logs. Testes: python -m pip install -r requirements-dev.txt e python -m unittest discover -s tests -v.

## OCR local e inventario documental (implementado, em investigacao)

Paginas sem texto digital (menos de 20 caracteres extraidos pelo pdfplumber) sao lidas por OCR local com Tesseract 5.4.0 (Apache-2.0) e o modelo de portugues `por` do repositorio tessdata_fast (Apache-2.0). As paginas sao renderizadas em memoria com pypdfium2 a 300 dpi e enviadas ao `tesseract.exe` por stdin, sem gravar imagens em disco e sem servicos externos. O Tesseract nao e um pacote Python: e um programa instalado no Windows (por exemplo, `winget install --id UB-Mannheim.TesseractOCR --exact`), com o arquivo `por.traineddata` copiado para a pasta `tessdata`. O caminho padrao e `%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe`; outro caminho pode ser informado por `--tesseract` ou pela variavel `TESSERACT_CMD`.

- `avaliacao_ocr.py`: mede a qualidade do OCR por pagina (confianca e, quando ha texto digital, acerto por palavra). Resultado em `relatorio_avaliacao_ocr.md`.
- `experimento_ocr.py`: compara configuracoes do Tesseract (dpi, modo de segmentacao, binarizacao). Nenhuma superou a configuracao padrao (300 dpi, `--psm 3`).
- `inventario_documental.py`: registra, por PDF, origem do texto, qualidade do OCR, codigos encontrados pelo modulo existente, expressoes e linhas descritivas; le subpastas, registra caminho relativo, lote e SHA-256 e processa uma unica vez copias identicas. Nao classifica, nao associa documentos e nao usa o `_ESPELHO`. Resultado em `relatorio_inventario_documental.md`.

Faixas preliminares de confianca do OCR (pior pagina do documento): 90 ou mais, utilizavel; de 85 a 90, conferir os campos decisivos; abaixo de 85, nao confiavel.

Execucao: `python inventario_documental.py --pasta amostra --saida diagnostico_inventario_documental_ampliado.csv`. Os CSVs `diagnostico_*.csv` e as pastas `textos_cache/`, `codigos_cache/` e `textos_ocr/` contem dados sensiveis e sao ignorados pelo Git.

## Leitura do _ESPELHO (implementado)

`espelho.py` le o relatorio do ERP "Contas a Pagar por Vencimento" contido no `_ESPELHO` e devolve um registro por titulo (contador, nº da NF, fornecedor, valor, vencimento, forma de pagamento, data de liquidacao, conta, grupo/banco etc.). Os campos sao separados pela posicao dos caracteres na ordem do fluxo do PDF, porque o ERP sobrepoe colunas vizinhas. Cada arquivo e conferido contra os totais impressos pelo ERP (quantidade e valor por grupo e geral): 37 de 37 `_ESPELHO` de janeiro e fevereiro conferem. Os extratos bancarios do mesmo PDF ainda nao sao lidos.

Execucao: `python espelho.py --pasta amostra [--conferir-nomes]`. A opcao `--conferir-nomes` compara os contadores com os prefixos dos PDFs ja renomeados manualmente na pasta (`<contador> [COMP.] <nº NF> <fornecedor>`), que servem de gabarito. Resultado em `relatorio_espelho.md`; saida interna em `diagnostico_espelho.csv`.

## Associacao documento -> _ESPELHO, etapa 1 (implementado, em avaliacao)

`associacao.py` liga cada PDF a um titulo do `_ESPELHO` do mesmo lote usando so o conteudo do documento: o valor (no texto, no codigo de barras ou o valor pago) abre os candidatos e codigo de barras, nº da NF e fornecedor desempatam. Tambem associa um PDF com varios comprovantes (ex.: folha) pela soma das paginas e um documento composto (ex.: fretes) a titulos consecutivos cuja soma aparece nele. Nota fiscal parcelada: sem nenhum valor do lote no documento, associa a unica parcela ("NF/parcela" no `_ESPELHO`) cujo numero de NF aparece nele. Empates e documentos sem valor do lote vao para revisao. Etapa 2: documentos do mesmo lote com o mesmo codigo de barras completo (ex.: boleto e comprovante) precisam estar no mesmo titulo; divergencia vai para revisao e um documento em empate ou sem valor herda o titulo do par (coluna `verificacao_par`). Nao renomeia nada; o nome manual atual e usado so como gabarito. Em janeiro: 78,9% associados corretamente, 1,8% errados (precisao de 97,8%) e 19,3% para revisao. Em fevereiro, com as mesmas regras e sem ajustes (validacao independente): 84,1% corretos, 1,7% errados (precisao de 98,0%) e 14,2% para revisao. Detalhes em `relatorio_associacao.md`.

Execucao (depois do inventario, da classificacao e de `espelho.py`): `python cache_codigos.py --inventario <inventario.csv>` (le os codigos de barras das imagens; demorado) e depois `python associacao.py`. Saida interna em `diagnostico_associacao.csv`.
Conferencia por titulo (`python completude.py`, depois de `associacao.py`): diz se cada titulo do `_ESPELHO` tem o comprovante exigido pelo seu grupo. Encontro de Contas e caixas (Caixa Financeiro, Fundo Fixo) nao exigem comprovante, e nos caixas o cheque conta como comprovante. Debito em conta (C.Debito) nao exige comprovante em nenhum grupo. Saida interna em `diagnostico_titulos.csv`.
Resumo visual para leigos (so agregados): `python visual_associacao.py` gera `visuais/desempenho_associacao_jan2026.png`.

> A documentacao conceitual abaixo registra o escopo futuro; o estado efetivamente implementado esta descrito acima.

---

# Projeto de Renomeação de Arquivos Brascolor

![Status](https://img.shields.io/badge/status-em%20desenvolvimento-yellow)
![Linguagem](https://img.shields.io/badge/Python-em%20desenvolvimento-blue)
![Documentos](https://img.shields.io/badge/entrada-PDF-red)
![OCR](https://img.shields.io/badge/OCR-Tesseract%20local%20(em%20avalia%C3%A7%C3%A3o)-lightgrey)
![Licença](https://img.shields.io/badge/licen%C3%A7a-a%20definir-lightgrey)

Automação para identificar, associar e renomear arquivos PDF
relacionados a documentos de cobrança e seus respectivos comprovantes de
pagamento.\
O processo utiliza informações extraídas dos PDFs e do arquivo
`_ESPELHO` para relacionar os documentos e determinar os nomes de
destino.\
Documentos que não puderem ser associados com segurança --- incluindo
documentos internacionais fora do padrão brasileiro previsto --- devem
ser encaminhados para tratamento humano.

> **Estado do projeto:** em desenvolvimento. Este README registra o
> fluxo e as regras já discutidos. Recursos ainda não implementados ou
> detalhes não confirmados estão identificados com `[PREENCHER AQUI]`.

------------------------------------------------------------------------

## 1. Funcionalidades

### Escopo definido

-   Receber arquivos PDF com nomes originais gerados no processo de
    digitalização.
-   Extrair texto dos PDFs que possuam uma camada textual legível.
-   Ler o arquivo `_ESPELHO`, cujo texto é extraível, sem necessidade de
    OCR para esse arquivo.
-   Identificar documentos de cobrança e comprovantes de pagamento.
-   Obter o código de barras ou a linha digitável a partir do texto
    extraível ou da imagem do PDF.
-   Utilizar o código de barras como identificador principal (*Primary
    Key*) para associar uma cobrança ao respectivo comprovante.
-   Consultar os registros do `_ESPELHO` para obter parte das
    informações necessárias à renomeação.
-   Diferenciar o documento de cobrança do comprovante correspondente ao
    gerar os nomes finais.
-   Encaminhar documentos internacionais e casos sem associação segura
    para tratamento humano.
-   Preservar a relação entre os dois PDFs associados durante o processo
    de renomeação.

### Itens ainda não confirmados

-   Interface de operação: `[PREENCHER AQUI]`.
-   Formato exato do nome final de cada arquivo: `[PREENCHER AQUI]`.
-   Local definitivo das pastas de entrada, saída e revisão humana:
    `[PREENCHER AQUI]`.
-   Geração de relatórios ou logs: `[PREENCHER AQUI]`.

------------------------------------------------------------------------

## 2. Regras de negócio

1.  **Uma associação representa uma dupla de documentos.** A dupla é
    composta por um documento de cobrança e pelo comprovante de
    pagamento correspondente.
2.  **O `_ESPELHO` contém um registro por dupla.** Portanto, o registro
    do espelho não representa dois documentos independentes.
3.  **Os nomes originais dos PDFs não identificam a dupla.** Os arquivos
    chegam com nomes gerados automaticamente pelo processo de
    digitalização, por exemplo, `2025-06-26 (61).pdf`. Não se deve
    presumir que os arquivos relacionados tenham nomes semelhantes ou
    números consecutivos.
4.  **O código de barras é a chave principal de associação.** A cobrança
    e o comprovante devem ser relacionados pelo código de barras
    correspondente.
5.  **A informação pode estar em formatos diferentes.** Um PDF pode
    conter o código de barras em texto extraível, enquanto o outro pode
    apresentar o código somente como imagem.
6.  **A leitura deve considerar texto e imagem.** Quando o código não
    estiver disponível no texto, será necessário tentar identificá-lo na
    imagem do PDF.
7.  **O `_ESPELHO` é uma fonte de referência para a renomeação.** Ele
    contém parte das informações necessárias para identificar o registro
    e formar os nomes finais.
8.  **Os dois arquivos devem receber identificações distintas.** O nome
    final deve diferenciar o documento de cobrança do comprovante de
    pagamento.
9.  **Documentos internacionais ficam fora do fluxo automático.** Como
    são raros e podem utilizar padrões diferentes, devem ser
    encaminhados para tratamento humano.
10. **Não realizar associação por aproximação sem validação.** Nome do
    arquivo, ordem de digitalização, proximidade numérica, fornecedor ou
    valor, isoladamente, não substituem o código de barras como chave
    principal.
11. **Casos não resolvidos devem ser tratados por uma pessoa.**
    Exemplos: código ausente, ilegível, incompatível ou documento fora
    do padrão contemplado.
12. **Não sobrescrever arquivos silenciosamente.** A estratégia para
    colisões de nomes deve ser definida antes da implementação:
    `[PREENCHER AQUI]`.

### Política de associação

A associação automática somente deve ser concluída quando a
identificação do código de barras for suficientemente confiável e
corresponder entre os documentos. Critérios complementares de validação,
como dígitos verificadores e normalização entre código de barras e linha
digitável, devem ser especificados e testados na implementação:
`[PREENCHER AQUI]`.

------------------------------------------------------------------------

## 3. Fluxo da aplicação

### Fluxo conceitual

``` mermaid
flowchart TD
    A[Receber PDFs com nomes originais] --> B[Localizar e ler o _ESPELHO]
    B --> C[Extrair texto do _ESPELHO]
    A --> D[Inventariar e classificar os PDFs]
    D --> E[Extrair texto disponível]
    E --> F{Código de barras encontrado no texto?}
    F -- Sim --> I[Normalizar e registrar o código]
    F -- Não --> G[Renderizar páginas como imagem]
    G --> H[Tentar ler o código na imagem]
    H --> J{Código identificado?}
    J -- Sim --> I
    J -- Não --> K[Encaminhar para tratamento humano]
    I --> L[Identificar cobrança e comprovante]
    C --> M[Disponibilizar registros do espelho]
    L --> N[Associar os documentos pelo código de barras]
    M --> O[Relacionar a dupla ao registro do espelho]
    N --> O
    O --> P{Associação validada?}
    P -- Não --> K
    P -- Sim --> Q[Gerar nomes distintos para os dois PDFs]
    Q --> R[Renomear os arquivos]
```

### Etapas

1.  **Recebimento:** os PDFs são disponibilizados na pasta de entrada
    com os nomes originais gerados pelo scanner.
2.  **Leitura do espelho:** o sistema localiza o arquivo `_ESPELHO` e
    extrai seu texto. O espelho contém um registro para cada dupla de
    documentos.
3.  **Leitura dos PDFs:** o sistema tenta obter o conteúdo textual de
    cada PDF.
4.  **Leitura visual do código:** quando o código de barras não estiver
    no texto extraível, o PDF poderá ser renderizado como imagem para
    uma tentativa de leitura visual.
5.  **Identificação do tipo:** os documentos são classificados como
    documento de cobrança ou comprovante de pagamento.
6.  **Associação:** os PDFs são relacionados pelo código de barras
    correspondente, independentemente dos nomes originais ou da ordem em
    que aparecem na pasta.
7.  **Correspondência com o espelho:** a dupla identificada é
    relacionada ao registro correspondente do `_ESPELHO`.
8.  **Renomeação:** os dois arquivos recebem nomes diferentes,
    distinguindo cobrança e comprovante e utilizando as informações
    disponíveis no espelho.
9.  **Tratamento humano:** documentos internacionais ou casos sem
    identificação/associação confiável são separados para análise
    humana.

> A ordem exata de execução e a política de reprocessamento ainda
> precisam ser definidas: `[PREENCHER AQUI]`.

------------------------------------------------------------------------

## 4. Tecnologias utilizadas

  -----------------------------------------------------------------------
  Tecnologia              Uso previsto ou         Situação
                          conhecido               
  ----------------------- ----------------------- -----------------------
  Python                  Linguagem principal da  Definida
                          automação               

  `pdfplumber`            Extração de texto de    Utilizado em protótipo
                          PDFs no código já       
                          apresentado             

  `pdfminer`              Tratamento de exceções  Utilizado em protótipo
                          de leitura de PDF no    
                          código já apresentado   

  `pypdfium2`             Renderização de         Utilizado
                          páginas para leitura    
                          visual e OCR            

  PyMuPDF (`fitz`)        Geração de fixtures de  Somente desenvolvimento;
                          teste                   proibido na execução
                                                  (AGPL-3.0)

  Tesseract 5.4.0         OCR local de páginas    Avaliado na amostra;
                          sem texto digital       usado no inventário

  `zxing-cpp`             Leitura de códigos de   Utilizado
                          barras e QR em imagens  

  `pyzbar` / ZBar         Leitura de códigos de   Opcional; usado quando
                          barras em imagens       a DLL ZBar existe

  Regex (`re`)            Identificação e         Previsto
                          validação de padrões    
                          textuais                

  LLM                     Apoio a novas           Não adotado: o
                          tentativas de extração  processamento deve ser
                          em casos não resolvidos local, sem serviços ou
                          por regras              modelos externos
                          convencionais           
  -----------------------------------------------------------------------

**Importante:** a tabela diferencia o que já apareceu no protótipo do
que foi discutido como possibilidade técnica. Não significa que todas as
bibliotecas estejam instaladas ou integradas ao projeto.

### Dependências definitivas

Execução (`requirements.txt`): `pdfplumber==0.11.11`, `Pillow==13.0.0`,
`pypdfium2==5.15.2`, `pyzbar==0.1.9`, `zxing-cpp==3.2.1`.

Desenvolvimento (`requirements-dev.txt`): o conteúdo de `requirements.txt`
mais `PyMuPDF==1.28.2`, somente para gerar fixtures de teste.

Programa externo: Tesseract OCR 5.4.0 com o modelo `por` (não é pacote
Python; ver seção 5).

------------------------------------------------------------------------

## 5. Pré-requisitos

Os pré-requisitos confirmados ou esperados para o ambiente de
desenvolvimento são:

-   Python instalado. Versão usada no desenvolvimento: 3.15.2. Versão
    mínima: `[PREENCHER AQUI]`.
-   Acesso aos arquivos PDF de entrada e ao `_ESPELHO`.
-   Ambiente Windows, conforme o caminho local utilizado no protótipo
    (`C:\rename_file`).
-   Dependências Python listadas em `requirements.txt` (execução) e
    `requirements-dev.txt` (testes).

Dependências externas de OCR e leitura de código de barras:

-   Tesseract OCR 5.4.0 (UB Mannheim), instalado com
    `winget install --id UB-Mannheim.TesseractOCR --exact`, e o modelo
    `por.traineddata` do repositório `tesseract-ocr/tessdata_fast`
    copiado para a pasta `tessdata` da instalação. Caminho padrão:
    `%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe`
    (configurável por `--tesseract` ou `TESSERACT_CMD`).
-   ZBar, caso seja utilizado `pyzbar`: instalação e versão
    `[PREENCHER AQUI]`.

------------------------------------------------------------------------

## 6. Instalação e configuração

> Os comandos abaixo são um modelo de configuração para um projeto
> Python. Ajuste o endereço do repositório, a versão do Python e os
> arquivos de dependências aos valores reais do projeto.

### 6.1. Clonar o repositório

``` bash
git clone https://github.com/amanda-brascolor/renomear_arquivos.git
cd renomear_arquivos
```

### 6.2. Criar e ativar o ambiente virtual

No Windows, usando `cmd.exe`:

``` bash
python -m venv .venv
.venv\Scripts\activate
```

No PowerShell:

``` powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 6.3. Instalar as dependências

Se o projeto possuir `requirements.txt`:

``` bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Se o arquivo ainda não existir, registre nele somente as dependências
efetivamente utilizadas e suas versões: `[PREENCHER AQUI]`.

### 6.4. Configurar caminhos e variáveis

Os caminhos conhecidos no protótipo foram:

-   Pasta de entrada de PDFs: `C:\rename_file\amostra`.
-   Caminho informado para a saída de texto:
    `C:\rename_file\extrair_texto.txt`.

Esses caminhos apareceram no código de desenvolvimento e não devem ser
considerados configuração definitiva.

Caminhos finais:

``` env
PASTA_ENTRADA=[PREENCHER AQUI]
PASTA_SAIDA=[PREENCHER AQUI]
PASTA_REVISAO_HUMANA=[PREENCHER AQUI]
ARQUIVO_ESPELHO=[PREENCHER AQUI]
```

As variáveis acima são sugestões de organização, não nomes de variáveis
já implementados. O projeto ainda precisa definir se utilizará `.env`,
arquivo de configuração ou constantes Python.

Se for adotado um arquivo `.env`, não versionar credenciais ou
informações sensíveis. Incluir `.env` no `.gitignore` e disponibilizar
um `.env.example` sem segredos.

### 6.5. Integrações externas

Nenhuma. Por se tratar de documentos financeiros e pessoais, o
processamento é exclusivamente local: não são usados OCR em nuvem, APIs
de terceiros para processar PDFs nem modelos de linguagem externos para
interpretar documentos. A validação de QR Codes e URLs também é local,
sem acessar os endereços.

A única variável opcional é `TESSERACT_CMD`, com o caminho do
`tesseract.exe` quando ele não estiver no local padrão.

------------------------------------------------------------------------

## 7. Como usar / exemplos

O comando de execução é `processar_pasta.py` (ver "Como usar" no início
deste README). Cada etapa também tem o seu script.

### Executar as etapas atuais

``` bash
python inventario_documental.py --pasta amostra --saida diagnostico_inventario_documental_ampliado.csv
python classificar_amostra.py --inventario diagnostico_inventario_documental_ampliado.csv
python espelho.py --pasta amostra --conferir-nomes
```

### Exemplo de nomes recebidos

Os PDFs podem chegar com nomes automáticos do scanner, sem relação com o
`_ESPELHO`:

``` text
entrada/
├── 2025-06-26 (61).pdf
├── 2025-06-26 (60).pdf
├── 2025-06-26 (48).pdf
├── 2025-06-26 (46).pdf
└── _ESPELHO.pdf
```

Os nomes e números acima são ilustrativos, baseados no padrão observado.
Não indicam a ordem ou a relação entre os documentos.

### Exemplo conceitual de associação

``` json
{
  "codigo_barras": "[CÓDIGO IDENTIFICADO]",
  "documento_cobranca": "[ARQUIVO PDF DE COBRANÇA]",
  "comprovante_pagamento": "[ARQUIVO PDF DO COMPROVANTE]",
  "registro_espelho": "[REGISTRO CORRESPONDENTE]",
  "status": "[PREENCHER AQUI]"
}
```

O JSON acima representa uma estrutura conceitual para documentar a
associação. O formato real de dados e os nomes dos campos ainda precisam
ser definidos na implementação.

### Padrão dos nomes finais

O sistema deverá gerar nomes diferentes para o documento de cobrança e
para o comprovante, usando informações do registro correspondente do
`_ESPELHO`.

``` text
<contador> <NRO NF> <fornecedor>.pdf          documento de cobrança
<contador> COMP. <NRO NF> <fornecedor>.pdf    comprovante de pagamento
```

### Casos encaminhados para tratamento humano

Devem ser encaminhados para análise humana, no mínimo:

-   Documentos internacionais.
-   Código de barras ausente ou ilegível após as tentativas previstas.
-   Código de barras divergente entre os documentos.
-   Ausência de correspondência confiável com o `_ESPELHO`.
-   Situações em que não seja possível determinar com segurança se o PDF
    é cobrança ou comprovante.

O mecanismo de armazenamento, identificação e retomada desses casos
ainda precisa ser definido: `[PREENCHER AQUI]`.

------------------------------------------------------------------------

## 8. Estrutura de pastas

A estrutura abaixo é uma sugestão modular coerente com as
responsabilidades discutidas. Ela não representa uma árvore já
confirmada no repositório.

``` text
projeto-renomeacao-brascolor/
├── main.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
│
├── src/
│   ├── extracao.py
│   ├── extracao_espelho.py
│   ├── leitura_codigo.py
│   ├── classificacao.py
│   ├── associacao.py
│   ├── validacao.py
│   ├── renomeacao.py
│   └── llm.py
│
├── entrada/
│   └── [PDFs recebidos e arquivo _ESPELHO]
│
├── processados/
│   └── [PREENCHER AQUI]
│
├── revisao_humana/
│   └── [Documentos que exigem análise manual]
│
└── tests/
    └── [PREENCHER AQUI]
```

  -----------------------------------------------------------------------
  Arquivo ou diretório                Responsabilidade prevista
  ----------------------------------- -----------------------------------
  `main.py`                           Coordenar a execução do processo

  `extracao.py`                       Extrair texto dos PDFs

  `extracao_espelho.py`               Extrair e organizar os registros do
                                      `_ESPELHO`

  `leitura_codigo.py`                 Obter o código de barras do texto
                                      ou da imagem

  `classificacao.py`                  Identificar cobrança e comprovante

  `associacao.py`                     Relacionar os dois documentos pelo
                                      código

  `validacao.py`                      Validar a associação e os dados
                                      necessários

  `renomeacao.py`                     Gerar e aplicar os nomes finais

  `llm.py`                            Apoiar novas tentativas de
                                      extração, se integrado

  `entrada/`                          Receber PDFs e o `_ESPELHO`

  `processados/`                      Destino dos arquivos processados,
                                      se adotado

  `revisao_humana/`                   Separar documentos que exigem
                                      intervenção manual

  `tests/`                            Suíte de testes automatizados
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 9. Testes

A suíte usa `unittest`, da biblioteca padrão. Os testes de leitura
geram fixtures com PyMuPDF, por isso instale antes `requirements-dev.txt`.

Comandos:

``` powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

### Cenários que devem ser cobertos

-   Extração de texto de PDFs que possuam camada textual.
-   Leitura do texto do `_ESPELHO`.
-   Leitura de código de barras presente no texto extraível.
-   Leitura de código de barras presente somente na imagem.
-   Correspondência entre código de barras e linha digitável, conforme a
    normalização implementada.
-   Associação de uma cobrança ao comprovante correspondente.
-   Diferenciação entre cobrança e comprovante.
-   Correspondência da dupla com um único registro do `_ESPELHO`.
-   Encaminhamento de documentos internacionais para tratamento humano.
-   Tratamento de códigos ausentes, ilegíveis ou divergentes.
-   Proteção contra sobrescrita de arquivos durante a renomeação.

Os cenários acima são recomendações de cobertura de testes, não testes
já existentes ou aprovados.

------------------------------------------------------------------------

## 10. Contribuição e licença

### Contribuição

Antes de contribuir:

1.  Verifique as regras de negócio descritas neste README.
2.  Crie uma branch específica para a alteração.
3.  Implemente a mudança sem alterar o comportamento de associação pelo
    código de barras sem discussão prévia.
4.  Adicione ou atualize testes para o comportamento modificado.
5.  Atualize a documentação quando houver mudança no fluxo ou na
    configuração.
6.  Abra um Pull Request descrevendo o problema, a solução e os testes
    executados.

Exemplo de comandos:

``` bash
git checkout -b feature/nome-da-alteracao
git add .
git commit -m "Descreve a alteração"
git push origin feature/nome-da-alteracao
```

Abra o Pull Request em:
`[PREENCHER AQUI: plataforma e URL do repositório]`.

### Licença

Licença do projeto: **\[PREENCHER AQUI\]**.

Até que a licença seja definida, não presumir que o código esteja
liberado para uso, modificação ou redistribuição.

------------------------------------------------------------------------

## 11. Decisões e informações pendentes

Os itens abaixo precisam ser confirmados antes de considerar a
documentação e a implementação completas.

  -----------------------------------------------------------------------
  Item                                Situação
  ----------------------------------- -----------------------------------
  Nome do projeto                     Projeto de Renomeação de Arquivos
                                      Brascolor

  Linguagem principal                 Python

  Formato de entrada                  PDF

  Arquivo de referência               `_ESPELHO`, com texto extraível

  Composição da associação            Um documento de cobrança e seu
                                      comprovante

  Chave principal                     Código de barras

  Código no PDF                       Pode estar no texto ou somente na
                                      imagem

  Registros do espelho                Um registro por dupla

  Documentos internacionais           Tratamento humano

  Padrão dos nomes finais             `<contador> [COMP.] <NRO NF> <fornecedor>`

  Critérios completos de validação    `[PREENCHER AQUI]`

  Versão mínima do Python             `[PREENCHER AQUI]` (desenvolvido
                                      em 3.15.2)

  Dependências e versões definitivas  Ver seção 4

  Configuração de pastas              `[PREENCHER AQUI]`

  Comando oficial de execução         `processar_pasta.py`

  Comando e framework de testes       `unittest`:
                                      `python -m unittest discover -s tests`

  URL do repositório                  https://github.com/amanda-brascolor/renomear_arquivos

  Licença                             `[PREENCHER AQUI]`
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 12. Resumo das decisões de negócio

-   O sistema recebe PDFs com nomes originais gerados pelo scanner.
-   Cada associação é formada por um documento de cobrança e seu
    comprovante de pagamento.
-   Os documentos não precisam ser consecutivos na sequência de
    digitalização.
-   O código de barras é a chave principal para identificar a relação
    entre os dois documentos.
-   O código pode ser obtido do texto extraível ou diretamente da
    imagem.
-   O `_ESPELHO` contém um registro por dupla e fornece parte das
    informações usadas na renomeação.
-   Os arquivos da dupla devem ser renomeados individualmente, com
    identificação distinta para cobrança e comprovante.
-   Documentos internacionais e associações sem segurança suficiente
    devem ser encaminhados para tratamento humano.

## Resultados do reprocessamento da amostra local

> Registro histórico, anterior à implementação dos validadores. Resultados
> mais recentes: `relatorio_correcao_pix.md`, `relatorio_avaliacao_ocr.md` e
> `relatorio_inventario_documental.md`.

74 PDFs financeiros foram processados (mais _ESPELHO ignorado) em 251,03 segundos.

| Metrica | Resultado |
|---|---:|
| Documentos com algum candidato | 50 |
| Candidatos textuais | 46 |
| Candidatos visuais | 38 |
| Candidatos confirmados pelas duas estrategias | 0 |
| Candidatos com formato reconhecido | 19 |
| Formatos desconhecidos preservados | 65 |
| Candidatos com validacao pendente | 84 |
| Documentos ambiguos | 32 |
| Documentos sem candidato | 24 |
| Candidatos invalidos | 0 |
| Erros de processamento | 0 |

As metricas de candidatos contam ocorrencias, nao documentos unicos. Os 50 documentos com candidatos se dividiram em 32 ambiguos, 9 com um candidato de formato reconhecido e 9 com candidato desconhecido. Nenhum candidato foi validado. O diagnostico anterior registrava 39 documentos com candidato unico, 29 sem candidato e 6 com formato nao contemplado, zero ambiguidades e zero erros. A cobertura aparente aumentou, mas a ambiguidade impede concluir que a precisao aumentou. Nenhuma associacao entre documentos foi inferida.

Nos seis comprovantes de INSS, o texto trouxe uma sequencia de 48 digitos em cada PDF; todas foram preservadas como formato desconhecido e validacao pendente. Em documentos de cobranca da amostra sem texto extraivel, seis codigos visuais de 44 digitos foram reconhecidos como ITF; isso nao confirma associacao com os comprovantes. Outros identificadores visuais tambem foram preservados como desconhecidos. O leiaute de arrecadacao precisa de investigacao antes de implementar validadores.

O CSV detalhado foi gerado em diretorio temporario local durante o reprocessamento e removido apos consolidacao, por conter codigos financeiros reais.
