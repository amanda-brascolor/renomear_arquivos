# Relatório — Inventário documental da amostra

Data da execução: 08/12/2026
Script: `inventario_documental.py` (somente leitura)
Saída interna (fora do Git): `diagnostico_inventario_documental.csv`

> Este relatório não contém nomes, valores, códigos ou conteúdo identificável dos documentos. Os documentos são citados por identificador sequencial (D01…D74); o mapeamento para o arquivo está apenas no CSV interno.

## 1. Objetivo

Inventariar os tipos documentais presentes nos 74 PDFs ativos da amostra e as evidências disponíveis em cada um, como base para definir regras de classificação.

**Fora do escopo desta etapa:** classificar documentos de forma definitiva, associar documentos entre si, consultar o `_ESPELHO`, renomear ou mover arquivos. Os grupos abaixo são **famílias de investigação**, não classificações aprovadas.

## 2. Método

Para cada PDF, o script registra:

| Evidência | Origem |
|---|---|
| Texto de cada página | `pdfplumber`; se a página não tiver texto digital (< 20 caracteres), OCR local Tesseract (300 dpi, `--psm 3`, português) |
| Qualidade do OCR | Confiança média da pior página, nas faixas preliminares do `relatorio_avaliacao_ocr.md` (≥ 90 utilizável; 85–90 conferir campos; < 85 não confiável) |
| Códigos | `leitura_codigo.identificar_codigo` (módulo existente, sem alteração), resumidos por tipo e resultado da validação |
| Expressões e linhas descritivas | Linhas com termos como "recibo", "férias", "comprovante", "boleto", "DANFE", "DARF", comparadas sem acento e sem caixa |

As famílias foram formadas a partir da **descrição explícita** presente no documento (título ou linha descritiva), conforme a regra informada pela área de negócio: o tipo do documento é declarado na sua descrição.

## 3. Escopo

| Indicador | Resultado |
|---|---:|
| PDFs encontrados | 75 |
| `_ESPELHO` ignorado | 1 |
| PDFs analisados | 74 |
| Com texto digital | 44 |
| Lidos por OCR (sem texto digital) | 30 |
| Erros de processamento | 0 |
| Documentos atribuídos a uma família | 74 |
| Documentos em mais de uma família | 0 |

Qualidade do OCR nos 30 documentos digitalizados: 16 utilizáveis, 7 para conferir campos, 7 não confiáveis.

## 4. Famílias encontradas

| Família | Docs | Texto | Evidência descritiva | Códigos válidos |
|---|---:|---|---|---|
| A. Aviso e recibo de férias | 11 | OCR (11 utilizáveis) | "Aviso e recibo de férias" / "Aviso prévio de férias" | nenhum |
| B. Comprovante de transação bancária — pagamento de férias | 11 | digital | "Comprovante de transação bancária" + finalidade "pagamento de férias" / "pagamento de folha" | nenhum (só nº de controle) |
| C. Comprovante de transação bancária — pagamento de boleto | 20 | digital | "Comprovante de transação bancária" + "boleto de cobrança" / "código de barras" | código de pagamento (20) |
| D. Comprovante de pagamento de DARF | 6 | digital | "Comprovante de pagamento DARF numerado" | código de pagamento (6) |
| E. Boleto de cobrança | 10 | OCR (3 utilizáveis, 3 conferir, 4 não confiáveis) | "Recibo do pagador/sacado", "Local de pagamento", "Pague … via Pix", "Beneficiário / Nosso número" | código de pagamento (10), Pix (3) |
| F. Nota fiscal (DANFE) | 9 | digital 6, OCR 3 (não confiáveis) | "DANFE", "NF-e", "Dados para faturamento" e/ou chave fiscal válida | chave fiscal (6), URL de consulta (3), código de pagamento (3) |
| G. Documento de arrecadação federal | 6 | OCR (2 utilizáveis, 4 conferir) | "Documento de arrecadação de receitas federais" (2); composição com "contribuição previdenciária" e "salário-educação" (4) | código de pagamento (6), Pix (6) |
| H. Comprovante de transação bancária — outra finalidade | 1 | digital | "Comprovante de transação bancária" sem finalidade de férias nem de boleto | nenhum (só nº de controle) |

Observações por família:

- **A (férias):** os 11 documentos mencionam "13º salário" no corpo. Pela regra de negócio, isso **não** os torna documentos de 13º: o tipo vem da descrição "Aviso e recibo de férias".
- **13º salário:** **nenhum documento** da amostra tem descrição de 13º. Não há como validar uma regra de 13º com esta amostra.
- **B:** é a única família de comprovante sem código de pagamento; o identificador presente é o número de controle, que não é código de pagamento.
- **G:** 2 documentos trazem explicitamente "Documento de arrecadação de receitas federais". Os outros 4 foram agrupados pela composição (contribuição previdenciária, salário-educação, período de apuração, número do documento). **Hipótese não verificada:** os 6 são do mesmo tipo; a descrição explícita dos 4 precisa ser confirmada.
- **H:** caso isolado; a finalidade precisa ser examinada.
- **F e E:** os documentos digitalizados destas famílias concentram as leituras de OCR não confiáveis (7 de 7).

## 5. Rótulos de campos presentes (disponibilidade, não extração)

Quantidade de documentos da família em que o rótulo aparece no texto. A presença do rótulo **não** garante que o valor associado foi lido corretamente.

| Rótulo | A (11) | B (11) | C (20) | D (6) | E (10) | F (9) | G (6) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nome | 11 | 0 | 20 | 0 | 2 | 2 | 0 |
| Empregado / funcionário | 11 | 0 | 0 | 0 | 0 | 0 | 5 |
| Favorecido | 0 | 11 | 0 | 0 | 0 | 0 | 0 |
| Beneficiário | 0 | 0 | 20 | 0 | 8 | 2 | 0 |
| Pagador / sacado | 0 | 0 | 20 | 0 | 10 | 2 | 0 |
| CPF | 0 | 11 | 20 | 0 | 8 | 5 | 0 |
| CNPJ | 0 | 11 | 20 | 6 | 10 | 9 | 6 |
| Valor | 0 | 11 | 20 | 6 | 10 | 7 | 6 |
| Vencimento | 0 | 0 | 20 | 0 | 9 | 2 | 6 |
| Data do pagamento | 0 | 0 | 0 | 6 | 0 | 0 | 0 |
| Período aquisitivo / de gozo | 11 | 0 | 0 | 0 | 1 | 0 | 0 |
| Finalidade | 0 | 11 | 0 | 0 | 0 | 0 | 0 |
| Nº de controle | 0 | 11 | 20 | 6 | 0 | 0 | 0 |
| Período de apuração | 0 | 0 | 0 | 0 | 0 | 0 | 6 |
| Número do documento | 0 | 0 | 0 | 6 | 5 | 0 | 6 |

Notas:

- Na família A, o rótulo "Valor" não foi encontrado com essa grafia; os valores aparecem em rubricas ("férias", "1/3 das férias", "abono"). A extração de valor desta família precisa de regra própria.
- Na família B, o funcionário aparece como **favorecido** (com CPF). Na família A, como **nome / empregado**. Isso é relevante para a exceção de férias (seção 4.2 do contexto do projeto), que depende do nome do funcionário nos dois documentos — mas a comparação dos nomes **não foi feita** nesta etapa.
- Na família G, "empregado(s)" aparece no contexto das contribuições (por exemplo, parte dos empregados), e não como nome de pessoa.
- O rótulo de data de pagamento das famílias B e C não foi encontrado pelos padrões usados; a data existe nesses comprovantes com outro rótulo, a ser identificado.

## 6. Contagens que sugerem pares (sem associação)

As contagens abaixo apenas descrevem a amostra. **Nenhuma associação foi feita** e contagens iguais não comprovam correspondência.

| Documento de origem | Docs | Comprovante correspondente em tipo | Docs |
|---|---:|---|---:|
| Aviso e recibo de férias (A) | 11 | Comprovante — pagamento de férias (B) | 11 |
| Documento de arrecadação federal (G) | 6 | Comprovante de pagamento de DARF (D) | 6 |
| Boleto de cobrança (E) + notas com código de pagamento (F) | 10 + 3 | Comprovante — pagamento de boleto (C) | 20 |

Para C/D × E/F/G, as duas pontas possuem código de pagamento validado, que é candidato a chave objetiva de associação. Para A × B, não há chave: aplica-se a exceção por nome do funcionário.

## 7. Limitações

1. As famílias foram definidas sobre uma amostra de 74 documentos; novos lotes podem trazer tipos não vistos (por exemplo, 13º salário).
2. 7 documentos digitalizados têm OCR não confiável; neles, a família foi reconhecida, mas campos podem estar errados.
3. A presença de rótulos foi contada por expressão regular sobre texto normalizado; não houve extração nem conferência de valores.
4. A família G depende de hipótese para 4 dos 6 documentos.
5. Não houve conferência humana das famílias atribuídas.

## 8. Testes executados

- `tests/test_inventario_documental.py`: 10 testes (faixas de qualidade, origem do texto, seleção de linhas iniciais e descritivas, resumo de códigos).
- Suíte completa (`python -m unittest discover -s tests`): 76 testes, todos aprovados.

## 9. Próximos passos recomendados

1. **Conferência humana das famílias**, usando o CSV interno, especialmente os casos G (4 documentos por hipótese) e H (1 documento).
2. **Aprovar as famílias como tipos documentais** e as evidências descritivas de cada uma, para então implementar o classificador com os estados `IDENTIFICADO`, `INCONCLUSIVO` e `REVISAO_MANUAL`.
3. Definir a regra de **13º salário** com base na descrição explícita, sabendo que ela não pode ser validada nesta amostra; até haver exemplos, documentos com essa descrição devem ir para `REVISAO_MANUAL`.
4. Investigar a **extração de campos** por família (nome do funcionário em A e B, valores, datas, códigos), registrando origem e confiança.
5. Só depois: associação (etapa 4 do processo), com autorização expressa.

---

## 10. Amostra ampliada — janeiro

Saída interna (fora do Git): `diagnostico_inventario_documental_ampliado.csv` (o diagnóstico anterior foi preservado).
Execução: `python inventario_documental.py --pasta amostra --saida diagnostico_inventario_documental_ampliado.csv`.

> As famílias desta seção usam as mesmas evidências descritivas das seções 2 e 4, aplicadas a um conjunto maior. Contagens marcadas como "aprox." vêm do agrupamento das primeiras linhas descritivas e não são exaustivas.

### 10.1. Escopo

| Indicador | Resultado |
|---|---:|
| PDFs encontrados em `amostra/` (com subpastas) | 1.158 |
| `_ESPELHO` ignorados (um por pasta) | 22 |
| PDFs ativos analisados | 1.136 |
| Conteúdos distintos (SHA-256) | 1.048 |
| Cópias idênticas (processadas uma vez) | 88 |
| Páginas (conteúdos distintos) | 1.772 |
| Erros de processamento | 0 |
| Avisos do `pdfplumber` (fonte sem *FontBBox*) | 8; nenhum documento ficou sem texto |

- `amostra/arquivos_pdf` é cópia exata de `01) JAN/Dia 02` (74 de 74 documentos ativos idênticos).
- Outros 14 grupos de cópias idênticas aparecem entre dias diferentes ou na mesma pasta. 76 nomes de arquivo se repetem entre pastas. Isso reforça que o nome do arquivo não identifica o documento e que a futura renomeação precisa tratar duplicatas pelo conteúdo.

Origem do texto (conteúdos distintos): 681 digitais, 365 por OCR, 2 mistos.
Qualidade do OCR (365 + 2): 82 utilizáveis, 110 para conferir campos, **175 não confiáveis (48%)** — proporção muito pior que a da amostra inicial (7 de 30).

### 10.2. Famílias na amostra ampliada (conteúdos distintos)

| Família | Inicial (74) | Ampliada (1.048) | Observação |
|---|---:|---:|---|
| A. Aviso e recibo de férias | 11 | 17 | todos por OCR utilizável |
| B. Comprovante — pagamento de férias | 11 | 18 | digital |
| C. Comprovante — pagamento de boleto | 20 | 338 | digital; todos com código de pagamento válido |
| D. Comprovante de pagamento de DARF | 6 | 7 | digital |
| E. Boleto de cobrança | 10 | 154 | 148 por OCR, 56 não confiáveis; 14 sem código válido |
| F. Nota fiscal (DANFE / NF-e) | 9 | 153 | 134 pela descrição + 19 só pela chave fiscal; 45 de 53 por OCR não confiáveis |
| G. Documento de arrecadação federal | 6 | 15 | OCR |
| H. Comprovante — outra finalidade | 1 | 140 | ver 10.3 |
| Sem família | 0 | 207 | ver 10.4 |

Dois documentos casaram ao mesmo tempo com E e F (boleto impresso junto da nota). As famílias A–G da amostra inicial **se confirmaram** no conjunto maior, com as mesmas evidências.

### 10.3. Subdivisão da família H (140)

A finalidade ou operação declarada no comprovante separa grupos com naturezas diferentes:

| Finalidade / operação | Docs |
|---|---:|
| Pix (transferência / pagamento) | 63 |
| TED — pagamento de fornecedor | 39 |
| Transferência entre contas do mesmo banco (layout Bradesco) | 11 |
| Pensão alimentícia (TED) | 7 |
| Pagamento de folha (sem finalidade detalhada) | 5 |
| Transferência entre contas de mesma titularidade | 4 |
| Adiantamento de salário | 2 |
| **Adiantamento de 13º salário** | **2** |
| **13º salário** | **1** |
| Sem finalidade identificada | 6 |

H, portanto, não é um tipo: é um **comprovante de transferência** cuja finalidade precisa ser registrada como atributo.

### 10.4. Padrões sem família (207)

Grupos observados (aprox.):

| Padrão descritivo | Docs (aprox.) |
|---|---:|
| Boleto DDA ("Boleto DDA", "Documento não compensável", "Dados do boleto") | 46 |
| Comprovantes em layout de outros bancos (Bradesco, Itaú/SISPAG, "pagamento realizado") | 30 |
| Recibo de pagamento a autônomo (RPA) / recibo de prestação de serviços | 11 a 20 |
| Nota fiscal de serviços eletrônica (NFS-e / DANFSE / RPS) | 10 a 15 |
| Faturas (relatório de faturas, fatura de serviços, importação, telecom, protocolo de entrega) | 8 |
| Visualização de cheque | 4 |
| Guia do FGTS Digital (GFD) | 2 |
| Conhecimento de transporte (DACTE) | 1 |
| Documentos administrativos internos (orçamento, adiantamento de viagem, mensagens, relações) | vários, casos isolados |
| Só sequências numéricas ou OCR ilegível nas primeiras linhas | vários |

### 10.5. 13º salário

- A única correspondência de descrição com "13º" encontrada pelas expressões (1 documento) é **falso positivo**: um texto jurídico-administrativo que cita "férias, décimo terceiro salário e verbas trabalhistas" em uma lista. Continua **sem nenhum recibo de 13º** na amostra.
- Há **3 comprovantes de transferência** cuja finalidade declarada é "13º salário" (1) ou "adiantamento de 13º salário" (2).
- 28 documentos mencionam 13º no corpo: 17 avisos de férias, 1 falso positivo e 10 sem família.
- Confirma-se que a menção a 13º no corpo não determina o tipo; vale a descrição ou a finalidade declarada.

### 10.6. Conclusões

1. As famílias da amostra inicial se mantêm, mas **não cobrem** a variedade de janeiro: 20% dos conteúdos distintos (207) ficaram sem família.
2. As evidências descritivas dependem do **layout do banco ou emissor**. Um mesmo tipo (comprovante de pagamento de boleto, de transferência) aparece com descrições diferentes conforme o banco; cada tipo precisa de um conjunto de assinaturas, não de uma frase única.
3. "Comprovante de transação bancária" sozinho não define o tipo; a **finalidade** é que distingue férias, 13º, folha, fornecedor e pensão.
4. A qualidade do OCR é o principal risco: quase metade dos documentos digitalizados ficou na faixa não confiável, concentrada em boletos e notas fiscais.

### 10.7. Proposta de tipos documentais (para aprovação)

| Tipo proposto | Cobre | Atributos a registrar |
|---|---|---|
| Aviso e recibo de férias | A | funcionário, período aquisitivo/gozo |
| Recibo de 13º salário | sem exemplo | funcionário; regra não validável nesta amostra |
| Comprovante de pagamento de boleto | C + layouts de outros bancos | código de pagamento, banco |
| Comprovante de transferência (Pix/TED/entre contas) | B + H | **finalidade** (férias, 13º, adiantamento de 13º, folha, salário, fornecedor, pensão, entre contas), favorecido, banco |
| Comprovante de pagamento de tributo | D | código de pagamento |
| Boleto de cobrança | E + DDA | código de pagamento, beneficiário |
| Nota fiscal | F + NFS-e + CT-e (subtipo) | chave fiscal quando houver |
| Documento de arrecadação | G + FGTS Digital | código de pagamento |
| Recibo de pagamento a autônomo | RPA | — |
| Fatura | faturas | — |
| Administrativo interno | orçamentos, adiantamentos de viagem, mensagens, relações, protocolos, cheques | subtipo quando reconhecível; sem padrão → `REVISAO_MANUAL` |

### 10.8. Decisões necessárias da área de negócio

1. ~~**Adiantamento de 13º salário** conta como "13°" para a exceção de associação por nome?~~ **Decidido em 08/12/2026: sim.** Comprovantes com finalidade "adiantamento de 13º salário" recebem a classificação "13° + NOME DO FUNCIONÁRIO", como os de 13º salário.
2. Os comprovantes com finalidade "13º salário" devem ter um recibo correspondente? Nenhum recibo de 13º foi encontrado.
3. ~~**Pagamento de folha, adiantamento de salário e pensão alimentícia** estão no escopo da renomeação?~~ **Decidido em 08/12/2026: sim, entram.** Serão classificados como comprovantes de transferência com a finalidade registrada.
   - **Pendente:** como associá-los. A exceção por nome do funcionário vale somente para férias e 13º e não foi estendida a esses casos. Até haver regra definida (chave, documento par ou consulta ao `_ESPELHO`), eles irão para `REVISAO_MANUAL` na etapa de associação.
4. ~~Os documentos administrativos internos (orçamentos, adiantamentos de viagem, mensagens) fazem parte do processo ou devem ser apenas sinalizados?~~ **Decidido em 08/12/2026: entram no processo.** São classificados como "administrativo interno", com subtipo quando houver padrão reconhecível. Como aparecem em casos isolados e sem padrão comum, os sem subtipo vão para `REVISAO_MANUAL`; regras de associação e de nome final para eles ainda não estão definidas.

### 10.9. Testes executados

- `tests/test_inventario_documental.py`: 13 testes (3 novos: listagem com subpastas ignorando `_ESPELHO`, hash por conteúdo e processamento único de cópias).
- Suíte completa: 79 testes, todos aprovados.
