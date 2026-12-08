# Relatório — Classificação documental (etapa 3)

Data: 08/12/2026
Versão das regras: `2026-12-08.3`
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
9. Precedência única: em "comprovante de transação bancária", a assinatura de boleto prevalece sobre menções genéricas a TED/transferência no rodapé.
10. Código de pagamento ausente em tipo que deveria tê-lo gera **alerta** (`SEM_CODIGO_PAGAMENTO_VALIDO`), sem mudar o estado; validade estrutural não prova o tipo nem o pagamento.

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
| `IDENTIFICADO` | 758 | 72,3 |
| `REVISAO_MANUAL` | 160 | 15,3 |
| `INCONCLUSIVO` | 130 | 12,4 |

| Tipo | Identificado | Revisão manual |
|---|---:|---:|
| Comprovante de pagamento de boleto | 330 | 0 |
| Comprovante de transferência | 153 | 1 |
| Boleto de cobrança | 140 | 74 |
| Nota fiscal | 64 | 48 |
| Recibo de pagamento a autônomo | 20 | 0 |
| Aviso e recibo de férias | 17 | 0 |
| Comprovante de pagamento de tributo | 16 | 0 |
| Documento de arrecadação | 11 | 5 |
| Administrativo interno | 4 | 7 |
| Fatura | 3 | 3 |
| Recibo de 13º salário | 0 | 0 |
| Não identificado | — | 22 (+130 inconclusivos) |

Subtipos: nota fiscal — NF-e 45, NFS-e 47, CT-e 5, combinações conflitantes 15; boleto — DDA 52; arrecadação — DARF 8, DAE estadual 5, FGTS Digital 3; administrativo — relação de folha 5, cheque 4, orçamento 1, adiantamento de viagem 1.

Finalidades dos 154 comprovantes de transferência: não informada (Pix) 76, fornecedor 39, férias 17, pensão alimentícia 7, outra 5, entre contas 4, 13º 3, adiantamento de salário 2, conflito 1.

Motivos de `REVISAO_MANUAL` (um documento pode ter mais de um): OCR não confiável 169, conflito entre tipos 16, conflito entre subtipos 15, agendamento 6, conflito de finalidade 1.

Alertas: OCR não confiável 175; tipo que deveria ter código de pagamento sem código válido 62.

## 5. Coerência com o inventário

Comparação com as famílias do inventário (heurística independente, não gabarito):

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

## 7. Pendências que dependem da área de negócio

1. **PDFs com vários documentos.** Muitos arquivos juntam nota fiscal, boleto, pedido de compra e e-mail impresso (o pedido de compra aparece em 86 documentos e e-mails do Outlook em 53). Hoje, quando há assinaturas de tipos diferentes, o arquivo vai para revisão; quando o anexo não tem assinatura, o tipo principal prevalece. É preciso definir qual é o documento principal de um arquivo composto.
2. **Confirmação de agendamento** (6): deve ser um tipo próprio? Pode ser associada ou renomeada sem o comprovante efetivo?
3. **Conta de consumo** (água, luz, telefone e gás; 3 comprovantes): é um tipo próprio ou subtipo de comprovante de pagamento?
4. **Termo de rescisão** (2) e **documentos judiciais** (5): entram em algum tipo? A rescisão é um pagamento a funcionário fora da exceção de férias/13º.
5. **Pedido de compra e e-mails** isolados: confirmar como subtipos de administrativo interno.
6. Os 3 comprovantes de 13º não têm recibo de 13º correspondente na amostra (pergunta 2 da seção 10.8 do inventário).

## 8. Limitações

1. Sem conferência humana; a concordância da seção 5 não mede acerto.
2. 16% dos documentos (169) foram para revisão por OCR não confiável; o tipo sugerido existe, mas o texto é fraco.
3. Os 130 inconclusivos incluem documentos com OCR ilegível no cabeçalho e tipos fora da lista aprovada (seção 7).
4. Assinaturas foram construídas sobre a amostra de janeiro; layouts novos de bancos ou emissores podem cair em `INCONCLUSIVO` até serem incluídos.
5. A regra de recibo de 13º não foi exercitada com documentos reais.

## 9. Testes executados

- `tests/test_classificacao_documental.py`: 39 testes com textos sintéticos (tipos, estados, finalidades, tolerância a OCR, agendamento, conflitos).
- `tests/test_classificar_amostra.py`: 2 testes (cache de textos, cópias, texto indisponível).
- Suíte completa (`python -m unittest discover -s tests`): 120 testes, todos aprovados.

## 10. Próximos passos recomendados

1. **Conferência humana por amostragem** do CSV interno: por exemplo, 5 documentos de cada tipo identificado e 10 de cada motivo de revisão, para medir o acerto real.
2. Decisões da seção 7, principalmente o tratamento de PDFs com vários documentos.
3. Extração de campos por tipo (nome do funcionário em férias/13º, finalidade, códigos, datas e valores), com origem e confiança.
4. Só depois, com autorização: associação (etapa 4).
