# Especificação inicial do projeto (histórico)

> Documento movido do README em 16/12/2026. É a especificação escrita no início do projeto, com itens que estavam a definir (`[PREENCHER AQUI]`). As decisões tomadas depois estão no README, em `MANUAL_EQUIPE.md`, nos relatórios `relatorio_*.md` e nas tarefas da KAN-85 no Jira. Mantido só como registro.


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
