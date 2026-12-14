# Relatório — Classificação documental (etapa 3)

Data: 08/12/2026
Versão das regras: `2026-12-14.2` (ajustes das seções 12 e 13 sobre a `2026-12-08.4`)
Módulo: `classificacao_documental.py` · Execução: `classificar_amostra.py` · Cache de textos: `cache_textos.py`
Saída interna (fora do Git): `diagnostico_classificacao_documental.csv`

> Sem nomes, valores, códigos ou conteúdo identificável. Esta etapa **não** associa documentos, **não** consulta o `_ESPELHO`, **não** extrai nomes e **não** renomeia arquivos.

## 1. Objetivo

Classificar cada documento da amostra ampliada em um dos 11 tipos aprovados (`relatorio_inventario_documental.md`, seção 10.7), com estado explícito (`IDENTIFICADO`, `INCONCLUSIVO`, `REVISAO_MANUAL`) e evidências rastreáveis.

## 2. Regras aplicadas

1. **O tipo vem da descrição explícita** (título, frase descritiva ou finalidade declarada), nunca de palavra solta no corpo. Exemplo: um aviso de férias que cita "13º salário" continua sendo de férias.
2. Nenhuma assinatura descritiva → `INCONCLUSIVO` (`SEM_ASSINATURA_DESCRITIVA`).
3. Assinaturas de mais de um tipo → `REVISAO_MANUAL` (`CONFLITO_ENTRE_TIPOS`). Subtipos incompatíveis (por exemplo, NF-e e CT-e) → `REVISAO_MANUAL` (`CONFLITO_ENTRE_SUBTIPOS`).
4. Comprovantes de transferência recebem a **finalidade declarada** como atributo. "Pagamento de folha" junto de uma finalidade específica (férias, 13º) é contexto, não conflito. Finalidades incompatíveis → `REVISAO_MANUAL`.
5. **Adiantamento de 13º conta como 13º** (decisão de 08/12/2026).
6. Recibo de 13º → sempre `REVISAO_MANUAL` (`REGRA_13_SEM_EXEMPLOS_VALIDADOS`): não há exemplo real nas amostras.
7. OCR com qualidade não confiável → tipo sugerido registrado, estado `REVISAO_MANUAL` (`OCR_NAO_CONFIAVEL`). Prioriza precisão sobre volume.
8. **"Confirmação de agendamento" nunca é comprovante** → `REVISAO_MANUAL` (`AGENDAMENTO_NAO_COMPROVA_PAGAMENTO`). Esses documentos dizem que o comprovante "poderá ser emitido após o débito"; não provam pagamento.
9. Precedência em "comprovante de transação bancária": a assinatura de boleto prevalece sobre menções genéricas a TED/transferência no rodapé.
10. **PDF composto com boleto: o boleto é o documento principal** (decisão de 08/12/2026). Quando o arquivo traz boleto junto de nota fiscal, fatura, RPA ou documento administrativo, o tipo é `BOLETO_COBRANCA`, as assinaturas dos anexos ficam como evidência (`anexo …`), os tipos encontrados continuam em `tipos_candidatos` e o alerta `ARQUIVO_COMPOSTO:<anexos>` é gravado. Boleto junto de comprovante continua em conflito.
11. **Conta de consumo** (água, luz, telefone e gás) é subtipo `CONTA_CONSUMO` de comprovante de pagamento de boleto, não tipo próprio (decisão de 08/12/2026).
12. Código de pagamento ausente em tipo que deveria tê-lo gera **alerta** (`SEM_CODIGO_PAGAMENTO_VALIDO`), sem mudar o estado; validade estrutural não prova o tipo nem o pagamento.

Cada decisão grava as evidências no formato `regra: trecho` e a versão das regras.

## 3. Escopo

| Indicador | Resultado |
|---|---:|
| PDFs ativos (sem `_ESPELHO`) | 1.136 |
| Conteúdos distintos classificados | 1.048 |
| Cópias idênticas (mesma classificação do original) | 88 |
| Conteúdos sem texto disponível | 0 |
| Erros | 0 |

## 4. Resultado (conteúdos distintos)

| Estado | Docs | % |
|---|---:|---:|
| `IDENTIFICADO` | 768 | 73,3 |
| `REVISAO_MANUAL` | 153 | 14,6 |
| `INCONCLUSIVO` | 127 | 12,1 |

Na versão `.3`: 758 / 160 / 130.

| Tipo | Identificado | Revisão manual |
|---|---:|---:|
| Comprovante de pagamento de boleto | 333 | 0 |
| Comprovante de transferência | 153 | 1 |
| Boleto de cobrança | 147 | 76 |
| Nota fiscal | 64 | 48 |
| Recibo de pagamento a autônomo | 20 | 0 |
| Aviso e recibo de férias | 17 | 0 |
| Comprovante de pagamento de tributo | 16 | 0 |
| Documento de arrecadação | 11 | 5 |
| Administrativo interno | 4 | 7 |
| Fatura | 3 | 3 |
| Recibo de 13º salário | 0 | 0 |
| Não identificado | — | 13 (+127 inconclusivos) |

Subtipos: comprovante de boleto — conta de consumo 3; nota fiscal — NF-e 45, NFS-e 47, CT-e 5, combinações conflitantes 15; boleto — DDA 52; arrecadação — DARF 8, DAE estadual 5, FGTS Digital 3; administrativo — relação de folha 5, cheque 4, orçamento 1, adiantamento de viagem 1.

Finalidades dos 154 comprovantes de transferência: não informada (Pix) 76, fornecedor 39, férias 17, pensão alimentícia 7, outra 5, entre contas 4, 13º 3, adiantamento de salário 2, conflito 1.

Motivos de `REVISAO_MANUAL` (um documento pode ter mais de um): OCR não confiável 171, conflito entre tipos 7 (comprovante de transferência + nota fiscal 5; fatura + nota fiscal 2), conflito entre subtipos 15, agendamento 6, conflito de finalidade 1.

Alertas: OCR não confiável 175; tipo que deveria ter código de pagamento sem código válido 62; arquivo composto com boleto principal 9 (anexo nota fiscal 6, fatura 3).

## 5. Coerência com o inventário

Comparação com as famílias do inventário (heurística independente, não gabarito). Números da versão `.3`; a `.4` só muda arquivos compostos e contas de consumo:

| Família do inventário | Docs | Mesmo tipo no classificador |
|---|---:|---:|
| A. Aviso e recibo de férias | 17 | 17 |
| B. Comprovante — pagamento de férias | 18 | 18 (finalidade FÉRIAS) |
| C. Comprovante — pagamento de boleto | 338 | 330 (+1 tributo, 7 sem tipo) |
| D. Comprovante de DARF | 7 | 7 |
| E. Boleto de cobrança | 154 | 144 |
| G. Arrecadação federal | 15 | 13 |
| H. Comprovante — outra finalidade | 140 | 134 transferência + 4 tributo |

Além disso, 136 dos 207 documentos "sem família" do inventário passaram a ter tipo (boletos DDA, NFS-e, RPA, faturas, administrativos, tributos).

**Limitação:** concordância com o inventário mostra coerência entre duas heurísticas, não acerto. Ainda não há conferência humana.

## 6. Ajustes feitos durante a execução

| Versão | Ajuste | Motivo observado |
|---|---|---|
| .2 | DANFE sem exigir palavra isolada | o OCR cola palavras ("danfedocumentoauxiliar") |
| .2 | "transação banc.ria" tolerante | o OCR trocou "á" por dígito |
| .3 | guarda de "confirmação de agendamento" | 6 documentos de agendamento não provam pagamento |
| .3 | comprovante de "imposto/taxas" → tributo | 5 comprovantes sem tipo |
| .3 | DAE estadual → documento de arrecadação | 5 documentos sem tipo |
| .3 | rodapé "consulta de autenticidade … NF-e" → NF-e | DANFEs com cabeçalho ilegível no OCR |
| .3 | "RPA" isolado deixou de valer | aparecia em resumos de folha |
| .3 | relação geral dos líquidos → administrativo/relação de folha | 5 documentos sem tipo |
| .4 | boleto principal em PDF composto (alerta `ARQUIVO_COMPOSTO`) | decisão 1 de 08/12/2026; 9 conflitos resolvidos |
| .4 | conta de consumo → subtipo de comprovante de boleto | decisão 3 de 08/12/2026; 3 inconclusivos |

## 7. Pendências que dependem da área de negócio

1. **PDFs com vários documentos.** Muitos arquivos juntam nota fiscal, boleto, pedido de compra e e-mail impresso (o pedido de compra aparece em 86 documentos e e-mails do Outlook em 53). Hoje, quando há assinaturas de tipos diferentes, o arquivo vai para revisão; quando o anexo não tem assinatura, o tipo principal prevalece. É preciso definir qual é o documento principal de um arquivo composto.
2. **Confirmação de agendamento** (6): deve ser um tipo próprio? Pode ser associada ou renomeada sem o comprovante efetivo?
3. **Conta de consumo** (água, luz, telefone e gás; 3 comprovantes): é um tipo próprio ou subtipo de comprovante de pagamento?
4. **Termo de rescisão** (2) e **documentos judiciais** (5): entram em algum tipo? A rescisão é um pagamento a funcionário fora da exceção de férias/13º.
5. **Pedido de compra e e-mails** isolados: confirmar como subtipos de administrativo interno.
6. Os 3 comprovantes de 13º não têm recibo de 13º correspondente na amostra (pergunta 2 da seção 10.8 do inventário).

### Respostas da área de negócio (08/12/2026)

| Pendência | Decisão |
|---|---|
| 1. PDF com vários documentos | O **boleto** é o documento mais importante do arquivo |
| 2. Confirmação de agendamento | **Nada pode ser renomeado sem o comprovante de pagamento** |
| 3. Conta de consumo | Não é tipo próprio (subtipo de comprovante de pagamento) |
| 4. Termo de rescisão e documentos judiciais | Será definido depois |
| 5. Pedido de compra e e-mail isolados | Será definido depois |
| 6. Comprovantes de 13º sem recibo | Continuam em aberto |

As decisões 1 a 3 foram aplicadas na versão `2026-12-08.4` (seção 2, regras 8, 10 e 11). A decisão 2 já era atendida pela guarda de agendamento e vale também para a renomeação futura: nada é renomeado sem comprovante de pagamento efetivo.

## 8. Limitações

1. Sem conferência humana; a concordância da seção 5 não mede acerto.
2. 16% dos documentos (171) foram para revisão por OCR não confiável; o tipo sugerido existe, mas o texto é fraco.
3. Os 127 inconclusivos incluem documentos com OCR ilegível no cabeçalho e tipos fora da lista aprovada (seção 7).
4. Assinaturas foram construídas sobre a amostra de janeiro; layouts novos de bancos ou emissores podem cair em `INCONCLUSIVO` até serem incluídos.
5. A regra de recibo de 13º não foi exercitada com documentos reais.

## 9. Testes executados

- `tests/test_classificacao_documental.py`: 43 testes com textos sintéticos (tipos, estados, finalidades, tolerância a OCR, agendamento, conflitos, arquivo composto, conta de consumo).
- `tests/test_classificar_amostra.py`: 2 testes (cache de textos, cópias, texto indisponível).
- `tests/test_gerar_conferencia.py`: 7 testes (cotas por estrato, sem repetição nem cópias, semente fixa, links, pacote .xlsx bem formado).
- Suíte completa (`python -m unittest discover -s tests`): 131 testes, todos aprovados.

## 10. Conferência humana por amostragem

Gerador: `gerar_conferencia.py` → `diagnostico_conferencia_classificacao.xlsx` (interno, fora do Git). Só lê o CSV de classificação; os PDFs não são alterados.

Amostra (conteúdos distintos, semente fixa `20261208`, sem repetir documento):

| Estrato | Cota | Na planilha |
|---|---|---:|
| Identificado, por tipo | 10 se o tipo tem ≥ 50 documentos; 5 (ou todos) nos demais | 67 |
| Identificado, arquivo composto | 5 | 5 |
| Revisão manual, por motivo (do mais raro ao mais comum) | 10 (ou todos) | 34 |
| Inconclusivo | 10 | 10 |
| **Total** | | **116** |

Colunas a preencher (em amarelo): `tipo_correto` (Sim/Não), `tipo_real` (lista dos 11 tipos + OUTRO/NAO_SEI), `finalidade_correta`, `revisao_necessaria` e `observacao`. A aba `instrucoes` explica cada uma. O link `abrir_pdf` é relativo: a planilha precisa ficar na pasta do projeto, ao lado de `amostra`.

Com a planilha preenchida, o próximo passo é medir o acerto por tipo e por estado, com intervalo de confiança (amostras pequenas dão faixas largas).

## 11. Próximos passos recomendados

1. **Preencher a planilha de conferência** (seção 10) e medir o acerto real.
2. Decisões ainda em aberto da seção 7 (rescisão, documentos judiciais, pedido de compra e e-mail, 13º).
3. Extração de campos por tipo (nome do funcionário em férias/13º, finalidade, códigos, datas e valores), com origem e confiança.
4. Só depois, com autorização: associação (etapa 4).

## 12. Conferência cobrança × comprovante e ajuste `2026-12-14.1` (KAN-123)

**Objetivo da conferência (confirmado pela área em 14/12/2026):** o tipo do documento indica qual chave primária usar para associá-lo ao seu correspondente.

**Medição automática.** Os nomes das pastas já renomeadas à mão marcam os comprovantes com `COMP.`. Isso confere a distinção cobrança × comprovante, mas não o tipo detalhado (ex.: boleto × nota fiscal). Entre os documentos com tipo atribuído, antes do ajuste:

| Mês | Concordam com o nome | Divergem | Comprovantes (`COMP.`) sem tipo |
|---|---|---|---|
| Janeiro | 898 de 914 (98,2%) | 16 | 6 |
| Fevereiro | 688 de 703 (97,9%) | 15 | 33 |

**Causa dos 33 comprovantes de fevereiro sem tipo.** Todos têm texto digital; não é problema de OCR.

| Leiaute | Docs | Causa | Ajuste |
|---|---|---|---|
| "Comprovante de Transação Bancária – Boletos de Cobrança" | 12 | a regra pedia "boleto" no singular | aceitar `boletos?` |
| "Comprovante de Pagamento – Crédito em Conta Salário" | 20 | nenhuma regra para o leiaute | nova regra → comprovante de transferência |
| E-mail de reembolso | 1 | não é comprovante bancário | nenhum |

No leiaute de crédito de salário, o campo "Finalidade" vem vazio e o leitor de PDF cola o rótulo vizinho ("Valor (R$)"). Antes isso virava finalidade "outra". Agora o rótulo é ignorado e a finalidade fica **não informada**. A finalidade "folha" **não** é presumida pelo nome do produto: a regra continua sendo a finalidade declarada.

**Resultado após o ajuste**

- Fevereiro: os 32 documentos passaram a ter tipo, todos coerentes com a marca `COMP.` do nome. Nenhum outro documento mudou.
- Janeiro: nenhuma mudança (sem regressão).
- Associação: sem mudança (o tipo não entra na associação).
- Conferência por título em fevereiro: comprovante reconhecido em 488 títulos (antes 461). Sem comprovante: 54 (antes 66).
- Testes: 4 novos casos sintéticos; suíte completa com 196 testes aprovados.

**Ainda falta (KAN-123):** analisar os comprovantes de transferência com nome sem `COMP.` (9 por mês) e conferir o tipo detalhado com a planilha da seção 10.

## 13. Divergências restantes e decisões de 14/12/2026 (`2026-12-14.2`)

Depois do ajuste da seção 12, sobraram 31 documentos em que o tipo e a marca `COMP.` do nome discordam:

| Grupo | Jan | Fev | Leitura |
|---|---|---|---|
| Comprovante evidente (Pix, transferência, boleto) com nome sem `COMP.` | 11 | 14 | classificador certo; o nome manual não marcou `COMP.` (muitas vezes é o nome de uma pessoa) |
| PDF com cobrança e comprovante juntos | 3 | 1 | decisão 1 abaixo |
| Tela "Boleto DDA" nomeada como comprovante | 2 | 0 | decisão 2 abaixo |

**Decisões da área (14/12/2026)**

1. **PDF com cobrança e comprovante juntos vale como os dois.** O tipo é o da cobrança, que é como 10 dos 12 casos foram nomeados à mão. O alerta `CONTEM_COMPROVANTE` faz o título contar como comprovado na conferência por título. Antes esses arquivos ficavam em conflito de tipos. Se o arquivo junta comprovante e um documento que não é cobrança (ex.: aviso de férias), o conflito continua.
2. **A tela "Boleto DDA" vale como comprovante quando não há outro.** Ela continua classificada como cobrança: 82 de 84 telas foram nomeadas assim. Na conferência por título, o título sem outro comprovante e com tela DDA recebe o status próprio `COMPROVADO_DDA`, para ficar visível.

**Resultado**

- Classificação: 10 documentos saíram do conflito para o tipo da cobrança (5 em janeiro, 5 em fevereiro), todos coerentes com o nome manual. Nenhuma outra mudança.
- Conferência por título: 7 títulos de Encontro de Contas passaram a ter comprovante reconhecido (4 em janeiro, 3 em fevereiro). Nenhum título caiu em `COMPROVADO_DDA` nesses meses: quem tem tela DDA também tem outro comprovante.
- Associação: sem mudança.
- Testes: 200 aprovados.

**Achado para o OCR (KAN-218).** Em 2 PDFs compostos, a nota fiscal não foi reconhecida porque a página tem uma camada de texto do scanner ilegível. O projeto trata essa camada como texto digital e não aplica o OCR. Contagem aproximada: 62 páginas (55 documentos) em janeiro e 30 páginas (21 documentos) em fevereiro, quase todas notas fiscais.
