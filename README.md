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

## Instalacao (uma vez por computador)

Na pasta do projeto, rodar `instalar.ps1` (botao direito -> Executar com o PowerShell, ou `powershell -ExecutionPolicy Bypass -File .\instalar.ps1`). O script:

- usa o Python do computador (desenvolvido e testado com Python 3.15; se faltar, mostra o comando `winget` para instalar);
- cria o ambiente `.venv` e instala `requirements.txt`;
- instala o Tesseract OCR (UB Mannheim, via `winget`) se faltar, e baixa o idioma portugues (`por.traineddata`, tessdata_fast) para a pasta `tessdata`. Caminho padrao: `%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe`; outro caminho pela variavel `TESSERACT_CMD`;
- confere se as bibliotecas carregam e diz o que faltou.

O `pyzbar` usa o ZBar que ja vem no pacote para Windows; o `zxing-cpp` e a alternativa quando o ZBar nao carrega.

## Uso pela equipe de contas a pagar

Dois cliques em **`RENOMEAR.bat`**: escolhe a pasta do mes, pergunta se e para criar as copias (Sim) ou so simular (Nao), roda as 8 etapas e, no fim, abre `_RENOMEADOS` e a planilha de revisao. Passo a passo em [MANUAL_EQUIPE.md](MANUAL_EQUIPE.md).

Pastas: entrada `1) PAGAR/<ano>/<mes>/<dia>` (cada dia com o seu `_ESPELHO`); saida `<mes>/_RENOMEADOS/<dia>`; revisao `<mes>/_RENOMEADOS/<dia>/_REVISAO`; planilha `<mes>/_RENOMEADOS/_RELATORIO_REVISAO.xlsx`.

## Testes

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests
```

Os testes usam so dados sinteticos. `requirements-dev.txt` adiciona o PyMuPDF, usado apenas para gerar PDFs de teste.

## Fora do escopo da primeira entrega

Estes casos vao para `_REVISAO` e ficam para depois da entrega (etiqueta `pos-entrega` no Jira): DDA, Pix e TED sem chave objetiva, folha, pensao e intragrupo (KAN-129); rescisao, judicial, pedido de compra e e-mail (KAN-134); extratos bancarios do `_ESPELHO` (KAN-216); busca em lotes vizinhos (KAN-217); OCR melhor (KAN-218).

## Detalhes tecnicos dos modulos

A especificacao escrita no inicio do projeto foi movida para [docs/especificacao_inicial.md](docs/especificacao_inicial.md) (historico).

### Diagnostico local de candidatos a codigos em PDFs (implementado)

O modulo leitura_codigo.py analisa a pasta amostra/arquivos_pdf sem alterar os PDFs e ignora _ESPELHO. Ele executa extracao textual por pagina com pdfplumber e leitura visual de forma independente, renderizando em memoria com pypdfium2 e pre-processando variantes com Pillow. A decodificacao tenta pyzbar com ZBar quando disponivel e usa zxing-cpp como alternativa compativel com Windows. PyMuPDF nao participa do caminho de execucao; esta apenas em requirements-dev.txt para fixtures sinteticas.

Os resultados sao consolidados em CSV, com uma linha por candidato e campos de auditoria da validacao. A camada independente em validacao_codigos.py valida arrecadacao 48/44, boleto bancario 47/44, chaves DFe de modelos suportados e BR Code Pix; tambem identifica numeros de controle rotulados e preserva QR/formatos desconhecidos. A normalizacao de validacao aceita somente digitos e separadores de apresentacao conhecidos; o valor original permanece disponivel. DV invalido nunca e corrigido nem descartado. QR Pix e URLs nao Pix sao analisados localmente, sem requisicoes externas. O CSV pode conter codigos e payloads completos e deve ser tratado como dado sensivel.

A validade estrutural nao confirma existencia, titularidade, vigencia ou pagamento. Um documento sem candidato recebe LEITURA_INCONCLUSIVA, salvo quando o texto identifica explicitamente categorias administrativas nao financeiras; ausencia de leitura, por si so, nao prova ausencia de codigo. A classificacao do documento distingue codigo identificado, outro identificador, formato desconhecido, ausencia observada com evidencia documental e leitura inconclusiva. Tipos diferentes de identificadores coexistem; o numero de controle explicitamente rotulado nao compete com a linha de boleto.

Dependencias de execucao fixadas: pdfplumber 0.11.11 (MIT), Pillow 13.0.0 (HPND), pypdfium2 5.15.2 (Apache-2.0/BSD-3-Clause; PDFium BSD), pyzbar 0.1.9 (MIT; requer ZBar nativo LGPL-2.1-or-later) e zxing-cpp 3.2.1 (Apache-2.0). PyMuPDF 1.28.2 (AGPL-3.0-or-later ou comercial) e dependencia exclusiva de desenvolvimento. O ambiente local usa Python 3.15.2; a versao minima ainda nao foi definida.

Instalacao e execucao: python -m pip install -r requirements.txt e python leitura_codigo.py. Use --pasta e --saida para outros caminhos. O CSV registra codigos completos, candidatos e payloads QR; mantenha-o em local controlado e nao o compartilhe em logs. Testes: python -m pip install -r requirements-dev.txt e python -m unittest discover -s tests -v.

### OCR local e inventario documental (implementado, em investigacao)

Paginas sem texto digital (menos de 20 caracteres extraidos pelo pdfplumber) sao lidas por OCR local com Tesseract 5.4.0 (Apache-2.0) e o modelo de portugues `por` do repositorio tessdata_fast (Apache-2.0). As paginas sao renderizadas em memoria com pypdfium2 a 300 dpi e enviadas ao `tesseract.exe` por stdin, sem gravar imagens em disco e sem servicos externos. O Tesseract nao e um pacote Python: e um programa instalado no Windows (por exemplo, `winget install --id UB-Mannheim.TesseractOCR --exact`), com o arquivo `por.traineddata` copiado para a pasta `tessdata`. O caminho padrao e `%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe`; outro caminho pode ser informado por `--tesseract` ou pela variavel `TESSERACT_CMD`.

- `avaliacao_ocr.py`: mede a qualidade do OCR por pagina (confianca e, quando ha texto digital, acerto por palavra). Resultado em `relatorio_avaliacao_ocr.md`.
- `experimento_ocr.py`: compara configuracoes do Tesseract (dpi, modo de segmentacao, binarizacao). Nenhuma superou a configuracao padrao (300 dpi, `--psm 3`).
- `inventario_documental.py`: registra, por PDF, origem do texto, qualidade do OCR, codigos encontrados pelo modulo existente, expressoes e linhas descritivas; le subpastas, registra caminho relativo, lote e SHA-256 e processa uma unica vez copias identicas. Nao classifica, nao associa documentos e nao usa o `_ESPELHO`. Resultado em `relatorio_inventario_documental.md`.

Faixas preliminares de confianca do OCR (pior pagina do documento): 90 ou mais, utilizavel; de 85 a 90, conferir os campos decisivos; abaixo de 85, nao confiavel.

Execucao: `python inventario_documental.py --pasta amostra --saida diagnostico_inventario_documental_ampliado.csv`. Os CSVs `diagnostico_*.csv` e as pastas `textos_cache/`, `codigos_cache/` e `textos_ocr/` contem dados sensiveis e sao ignorados pelo Git.

### Leitura do _ESPELHO (implementado)

`espelho.py` le o relatorio do ERP "Contas a Pagar por Vencimento" contido no `_ESPELHO` e devolve um registro por titulo (contador, nº da NF, fornecedor, valor, vencimento, forma de pagamento, data de liquidacao, conta, grupo/banco etc.). Os campos sao separados pela posicao dos caracteres na ordem do fluxo do PDF, porque o ERP sobrepoe colunas vizinhas. Cada arquivo e conferido contra os totais impressos pelo ERP (quantidade e valor por grupo e geral): 37 de 37 `_ESPELHO` de janeiro e fevereiro conferem. Os extratos bancarios do mesmo PDF ainda nao sao lidos. `_ESPELHO` sem texto (letras desenhadas, ex.: Microsoft Print to PDF) e lido por OCR: as colunas sao medidas nos rotulos do cabecalho de cada pagina, porque esse leiaute muda (outra largura, coluna "Data inclusao", colunas cortadas), e o resultado e conferido com os totais impressos. Em 12/2026 (DIA 01): 58 de 58 titulos, todos os totais conferidos.

Execucao: `python espelho.py --pasta amostra [--conferir-nomes]`. A opcao `--conferir-nomes` compara os contadores com os prefixos dos PDFs ja renomeados manualmente na pasta (`<contador> [COMP.] <nº NF> <fornecedor>`), que servem de gabarito. Resultado em `relatorio_espelho.md`; saida interna em `diagnostico_espelho.csv`.

### Associacao documento -> _ESPELHO, etapa 1 (implementado, em avaliacao)

`associacao.py` liga cada PDF a um titulo do `_ESPELHO` do mesmo lote usando so o conteudo do documento: o valor (no texto, no codigo de barras ou o valor pago) abre os candidatos e codigo de barras, nº da NF e fornecedor desempatam. Tambem associa um PDF com varios comprovantes (ex.: folha) pela soma das paginas e um documento composto (ex.: fretes) a titulos consecutivos cuja soma aparece nele. Nota fiscal parcelada: sem nenhum valor do lote no documento, associa a unica parcela ("NF/parcela" no `_ESPELHO`) cujo numero de NF aparece nele. Empates e documentos sem valor do lote vao para revisao. Etapa 2: documentos do mesmo lote com o mesmo codigo de barras completo (ex.: boleto e comprovante) precisam estar no mesmo titulo; divergencia vai para revisao e um documento em empate ou sem valor herda o titulo do par (coluna `verificacao_par`). Nao renomeia nada; o nome manual atual e usado so como gabarito. Em janeiro: 78,9% associados corretamente, 1,8% errados (precisao de 97,8%) e 19,3% para revisao. Em fevereiro, com as mesmas regras e sem ajustes (validacao independente): 84,1% corretos, 1,7% errados (precisao de 98,0%) e 14,2% para revisao. Detalhes em `relatorio_associacao.md`.

Execucao (depois do inventario, da classificacao e de `espelho.py`): `python cache_codigos.py --inventario <inventario.csv>` (le os codigos de barras das imagens; demorado) e depois `python associacao.py`. Saida interna em `diagnostico_associacao.csv`.
Conferencia por titulo (`python completude.py`, depois de `associacao.py`): diz se cada titulo do `_ESPELHO` tem o comprovante exigido pelo seu grupo. Encontro de Contas e caixas (Caixa Financeiro, Fundo Fixo) nao exigem comprovante, e nos caixas o cheque conta como comprovante. Debito em conta (C.Debito) nao exige comprovante em nenhum grupo. Saida interna em `diagnostico_titulos.csv`.
Resumo visual para leigos (so agregados): `python visual_associacao.py` gera `visuais/desempenho_associacao_jan2026.png`.

