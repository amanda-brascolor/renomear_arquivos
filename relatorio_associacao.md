# Relatório — Associação documento → `_ESPELHO`, etapas 1 (KAN-127) e 2 (KAN-128)

Data: 10/12/2026
Versão das regras: `2026-12-10.3`
Módulos: `associacao.py`, `cache_codigos.py` · Testes: `tests/test_associacao.py`
Saídas internas (fora do Git): `diagnostico_associacao.csv`, `codigos_cache/`
Resumos visuais: `visuais/desempenho_associacao_jan2026.png` e `visuais/desempenho_associacao_fev2026.png` (`python visual_associacao.py`)

> Somente números agregados. Nada foi renomeado. A decisão usa **apenas o conteúdo** do documento. O nome atual do arquivo (renomeação manual) serve só como gabarito para medir o resultado.

## 1. Regra

Para cada PDF, procuram-se os títulos do `_ESPELHO` do **mesmo lote** (pasta do dia).

1. **Lote de comprovantes num PDF** (ex.: folha). Quando o PDF tem 2+ páginas e cada página traz um único valor, só a **soma das páginas** identifica o lançamento, que é único no `_ESPELHO`. Se a soma não bate, o PDF vai para revisão: o valor de um comprovante isolado nunca decide.
2. **Valor abre os candidatos.** Entram os títulos cujo valor aparece no documento, seja:
   - no texto;
   - embutido num código de barras válido, lido do texto ou da **imagem**.

   Também vale o **valor pago** (valor + acréscimos − desconto).
3. **Desempate** entre títulos com o mesmo valor:
   - o código de barras pesa mais;
   - depois contam o nº da NF e o fornecedor (palavra inteira, ignorando termos genéricos).
4. **Documento composto** (ex.: fretes). Se nenhum título isolado bate, procura-se uma **única** sequência de títulos consecutivos do mesmo fornecedor cuja soma aparece no documento.
5. **Resultado:**
   - `ASSOCIADO`;
   - `ASSOCIADO_FAIXA`;
   - `REVISAO_EMPATE`;
   - `REVISAO_SEM_VALOR`;
   - `REVISAO_LOTE_COMPROVANTES`.

Variações testadas e descartadas:
- **Exigir 2ª evidência além do valor:** −56 acertos para evitar 2 erros.
- **NF divergente como conflito:** centenas de alarmes falsos.
- **Faixa para desfazer empates:** nenhum acerto novo e 1 erro.
- **NF + fornecedor sem valor:** acertaria 45, mas erraria 13 (22% de erro), então fica como revisão.

## 2. Resultado em janeiro/2026

Base: 1.057 documentos com gabarito (sem a cópia `arquivos_pdf`).

| | 1ª versão | **Atual** |
|---|---:|---:|
| Associados corretamente | 791 (74,8%) | **834 (78,9%)** |
| Associados ao título errado | 19 (1,8%) | **19 (1,8%)** |
| Para revisão | 247 (23,4%) | **204 (19,3%)** |
| **Precisão** quando associa | 97,7% | **97,8%** |

De onde veio o ganho (+43 acertos, −43 revisões):

| Melhoria | Efeito |
|---|---|
| Código de barras lido da imagem | Boletos de cobrança: 180 → 205 certos; revisão 37 → 11 |
| Documento composto (soma de títulos consecutivos) | Arquivos de faixa: 3 → 18 certos, sem erro novo |
| Lote de comprovantes (folha) | 3 PDFs associados pela soma das páginas; 1 erro virou revisão |

Por tipo de documento:

| Tipo | Certo | Errado | Revisão |
|---|---:|---:|---:|
| Comprovante de pagamento de boleto | 318 | 5 | 6 |
| Boleto de cobrança | 205 | 6 | 11 |
| Comprovante de transferência | 112 | 1 | 31 |
| Não identificado | 81 | 1 | 52 |
| Nota fiscal | 50 | 6 | 51 |
| Arquivo de faixa (vários títulos) | 18 | 0 | 22 |
| Recibo de autônomo | 1 | 0 | 21 |
| Aviso/recibo de férias | 17 | 0 | 0 |
| Tributo / arrecadação | 28 | 0 | 2 |
| Administrativo interno / fatura | 4 | 0 | 8 |

## 2.1. Validação independente — fevereiro/2026

As regras foram ajustadas só olhando janeiro. Em 14/12/2026 foram aplicadas a fevereiro **sem nenhuma mudança**. Antes, fevereiro passou por inventário, OCR, classificação, leitura dos códigos nas imagens e leitura do `_ESPELHO`.

Base: 822 documentos com gabarito. Ficaram de fora os 37 documentos dos dias 24, 25 e 26, cujas pastas não têm `_ESPELHO`.

| | Janeiro (ajuste) | **Fevereiro (teste)** |
|---|---:|---:|
| Associados corretamente | 834 (78,9%) | **691 (84,1%)** |
| Associados ao título errado | 19 (1,8%) | **14 (1,7%)** |
| Para revisão | 204 (19,3%) | **117 (14,2%)** |
| **Precisão** quando associa | 97,8% | **98,0%** |

**Conclusão:** o desempenho se manteve num mês que as regras não "viram", então elas não estão ajustadas demais a janeiro. Em fevereiro a revisão foi até menor.

Por tipo, em fevereiro:

| Tipo | Certo | Errado | Revisão |
|---|---:|---:|---:|
| Comprovante de pagamento de boleto | 266 | 2 | 6 |
| Boleto de cobrança | 152 | 4 | 2 |
| Não identificado | 113 | 3 | 27 |
| Nota fiscal | 56 | 3 | 42 |
| Comprovante de transferência | 64 | 0 | 10 |
| Arquivo de faixa (vários títulos) | 10 | 2 | 9 |
| Tributo / arrecadação | 19 | 0 | 0 |
| Recibo de autônomo | 5 | 0 | 6 |
| Aviso/recibo de férias | 4 | 0 | 0 |
| Administrativo interno / fatura | 2 | 0 | 15 |

### Análise dos 14 erros de fevereiro (14/12/2026)

Cada erro foi conferido contra o texto do documento e os títulos envolvidos.

| Causa | Erros | Evidência |
|---|---:|---|
| **Provável erro do gabarito manual** | **8** | O documento traz o nº da NF, o código de barras ou o fornecedor e a soma do título **escolhido pela regra**, e nada do título do nome manual |
| Valor coincidente, sem outra evidência | 3 | Valor redondo e baixo (ex.: R$ 50,00, R$ 400,00) que aparece no documento por acaso |
| Imposto retido citado na nota fiscal | 1 | A NF de serviço mostra o ISS retido, que é outro título do `_ESPELHO` |
| Adiantamento de 13º | 1 | O documento cita o valor de outro lançamento de 13º do mesmo lote |
| Valor próximo de outro fornecedor | 1 | Caso isolado, sem padrão claro |

Detalhe dos 8 prováveis erros do gabarito:
- **3 boletos de frete de mesmo valor e mesmo fornecedor:** o nº da NF no texto é o do título escolhido, não o do nome manual.
- **2 comprovantes de depósito de fretes** (arquivos de faixa): os nomes de duas transportadoras parecem trocados. A soma e o fornecedor do texto batem com a faixa escolhida.
- **2 comprovantes:** o código de barras e o fornecedor no texto são de outro título.
- **1 nota fiscal:** o nome e o valor no texto são de outro prestador.

**Conferência da área (14/12/2026):** os 8 PDFs foram abertos.

| Resultado da conferência | Casos |
|---|---:|
| Erro na renomeação manual: a regra estava certa | 5 |
| Arquivo errado anexado na pasta (já substituído pelo correto): a regra estava certa | 2 |
| Nome manual correto: **erro da regra** | 1 |

Os arquivos já foram corrigidos nas pastas de fevereiro. O 1 caso de erro da regra envolve dois boletos de frete de mesmo valor e mesmo fornecedor: o documento cita o nº da NF do outro título.

**Precisão confirmada em fevereiro:** 698 certos e 7 erros da regra em 705 decisões, ou seja, **99,0%**. Sobre os 822 documentos, são 84,9% certos, 0,9% errados e 14,2% em revisão.

**Nova rodada com as pastas corrigidas (14/12/2026).** As regras não mudaram. O inventário reaproveitou os 838 conteúdos já lidos, e só o arquivo substituto foi processado.

- 860 documentos, contra 861 antes: um arquivo saiu da pasta. Base com gabarito: 821.
- Medido: 694 certos (84,5%), 9 errados (1,1%) e 118 em revisão (14,4%), com precisão de **98,7%**.
- Dos 9 erros medidos, 2 são boletos de frete que a área confirmou como erro de nome, mas que ainda não foram renomeados. Os outros 7 são os erros da regra.
- Sem esses 2, a precisão fica em **99,0%**, como na conferência.
- A nota fiscal substituta foi para revisão: nenhum valor do lote foi encontrado nela, então a regra não associa.

**Padrão a observar:** associações decididas **só pelo valor**, quando o valor é redondo e menor que R$ 1.000. Nos dois meses foram 5 acertos e 3 erros. Mandar esses casos para revisão evitaria os 3 erros e custaria 5 acertos. A amostra é pequena, e fevereiro deixaria de ser um teste independente se a regra fosse ajustada com base nele, então a mudança fica como proposta.

## 2.2. Etapa 2 — verificação cruzada pelo código de barras (KAN-128)

Implementada em 14/12/2026 (regras `2026-12-14.1`). Dentro de cada lote, documentos diferentes com o **mesmo código de barras completo** (44 posições), como um boleto e o seu comprovante, têm que estar no mesmo título. Cópias idênticas (mesmo SHA-256) não contam como par.

- **Confirmado pelo par:** o documento e o seu par estão no mesmo título.
- **Divergência:** o par está em outro título. Os dois documentos vão para revisão, com o motivo.
- **Herdado do par:** um documento em empate ou sem valor recebe o título do par. Isso só acontece se o par está associado a um único título e, no caso de empate, se esse título é um dos candidatos.

A herança usa só o resultado da etapa 1 dos pares, sem efeito cascata. Um título herdado também não "confirma" o documento de onde veio.

| | Janeiro | Fevereiro |
|---|---:|---:|
| Associados confirmados pelo par | 357 de 853 (41,9%) | 314 de 703 (44,7%) |
| Divergências entre pares | **0** | **0** |
| Herdados do par | 3 (3 certos) | 5 (1 certo, 4 contra o gabarito) |
| Precisão medida, etapas 1 + 2 | 97,8% | 98,2% |
| Em revisão | 19,0% | 13,8% |

**Leitura:**
- **Nenhuma divergência:** em 671 associações com par, o código de barras e a etapa 1 concordaram sempre. É uma confirmação independente da etapa 1.
- **Os associados confirmados que contrariam o gabarito** são 5, todos de janeiro. Quatro são os dois fretes com nomes cruzados já apontados na seção 3. São mais evidência de erro do nome manual.
- **Os 4 herdados de fevereiro que contrariam o gabarito:**
  - 2 são comprovantes cujos boletos a área já confirmou como erro de nome; provavelmente o nome do comprovante está errado também;
  - 1 é comprovante com o mesmo código do boleto de outro título;
  - 1 herda o único erro da regra confirmado (boleto de frete de mesmo valor e mesmo fornecedor).
- **O que a etapa 2 não resolve:** a maioria dos empates restantes (44 em fevereiro, 59 em janeiro) é de títulos do mesmo fornecedor e do mesmo valor, sem código de barras no documento. Datas e nome do fornecedor não os separam.

Lista interna para conferência, fora do Git: `diagnostico_conferir_pares.csv` (9 documentos).

**Conferência da área (14/12/2026) e nova medição.** A área abriu os 9 documentos e corrigiu os nomes. O inventário foi refeito de forma incremental, sem documento novo para processar, e as regras não mudaram.

| | Janeiro | Fevereiro |
|---|---:|---:|
| Certos | 841 (79,6%) | 696 (84,8%) |
| Errados | 14 (1,3%) | 12 (1,5%) |
| Em revisão | 201 (19,0%) | 113 (13,8%) |
| **Precisão medida** | **98,4%** | **98,3%** |

**Fretes da Protran em fevereiro (6 documentos): erro da regra, confirmado pela área.** Os nomes manuais estão corretos. Mesmo assim, cada um dos 3 boletos traz impressa a NF do título vizinho, que tem o mesmo valor e o mesmo fornecedor. A regra usou essa NF para desempatar e errou. Os 3 comprovantes herdaram o erro pelo código de barras.

**Precisão confirmada de fevereiro: 98,3%** (696 certos e 12 erros da regra em 708 decisões).

**Lição:** com títulos de mesmo valor e mesmo fornecedor, a NF impressa no boleto pode não ser a do título no `_ESPELHO`. A herança pelo par repete o erro do boleto no comprovante. Vale reavaliar esse desempate pela NF quando houver mais casos.

**Pendência registrada:** empates entre títulos do mesmo fornecedor e do mesmo valor, sem código de barras no documento. Ficam em revisão por enquanto e serão tratados depois, com extrato bancário ou regra de negócio.

## 2.3. NF parcelada (regras `2026-12-14.2`)

**Problema:** a nota fiscal traz o valor total, mas no `_ESPELHO` o título é uma parcela, como "000024248/2". Nenhum valor do lote aparece no documento, e ele ia para revisão.

**Regra:** se nenhum valor do lote aparece no documento, o sistema procura o número das NFs parceladas do lote. Se encontra **exatamente uma**, associa o documento a essa parcela (`ASSOCIADO_PARCELA`).
- Só conta o formato `NF/parcela`, com NF de 3 ou mais dígitos e parcela de 1 ou 2 dígitos. Competências como "01/2026" ficam de fora.
- A regra é um último recurso. Ela entra depois do valor e da faixa e não muda nenhuma decisão anterior.

**Por que só parceladas:** o mesmo critério aplicado a NFs sem parcela e a comprovantes errava muito. Nos comprovantes de janeiro foram 21 erros e nenhum acerto, porque números parecidos com NF aparecem neles por acaso. Já nas parceladas, a NF acertou 35 de 36 casos em janeiro e 30 de 31 em fevereiro.

| | Janeiro | Fevereiro |
|---|---:|---:|
| Associados pela parcela | 39 certos, 0 errados | 37 certos, 1 errado |
| Certos | 841 → **880 (83,3%)** | 696 → **733 (89,3%)** |
| Errados | 14 (1,3%) | 12 → 13 (1,6%) |
| Em revisão | 19,0% → **15,3%** | 13,8% → **9,1%** |
| Precisão | 98,4% | 98,3% |

O erro de fevereiro é um documento que cita a NF de outra parcela do mesmo fornecedor.

## 2.4. Conferência por título: regras por grupo (`completude.py`)

Depois da associação, cada título do `_ESPELHO` é conferido: ele tem o comprovante que precisa ter? As regras são **por grupo** do `_ESPELHO`, como a área decidiu em 10/12/2026:

| Grupo | Regra | Status sem comprovante |
|---|---|---|
| Encontro de Contas | já foi pago antes; renomeia com os dados do `_ESPELHO` | `DISPENSADO_ENCONTRO` |
| Caixa Financeiro, Fundo Fixo | o cheque conta como comprovante; sem cheque, não é exigido | `DISPENSADO_CAIXA` |
| Qualquer grupo, débito em conta (C.Débito) | comprovante não exigido (decidido em 14/12/2026) | `DEBITO_EM_CONTA` |
| Demais casos | precisa de comprovante | `SEM_COMPROVANTE` |

Com um comprovante associado (ou um cheque, nos caixas), o título fica `COMPROVANTE_OK`.

| Títulos | Janeiro | Fevereiro |
|---|---:|---:|
| Comprovante OK | 659 | 461 |
| Dispensados (Encontro, caixas, débito em conta) | 127 | 85 |
| Sem comprovante | 75 | 66 |
| **Total** | 861 | 612 |

**Conferência com o gabarito** (o nome manual marca "COMP." no comprovante):
- **Nenhum título dispensado tinha comprovante na pasta,** nos dois meses. As regras por grupo batem com o que a área faz.
- **Débito em conta:** a área decidiu dispensar o comprovante em todos os grupos. Quando o comprovante existe e está associado, o título continua `COMPROVANTE_OK`. No Bradesco Web, a maioria dos débitos em conta tem comprovante na pasta (18 de 20 em fevereiro); só a falta deixa de ser erro.
- **Sem comprovante:** em janeiro, 57 dos 75 títulos têm comprovante na pasta, que a associação ainda não ligou (está em revisão). Em fevereiro, são 19 dos 66. Os demais (18 e 47) não têm arquivo marcado como comprovante: ou falta mesmo o comprovante, ou a marca "COMP." não foi posta no nome.

Saída interna, fora do Git: `diagnostico_titulos.csv`. Ainda não tratado: contrato como comprovante, extrato e tarifa (a confirmar com a área).

## 2.5. Recibos, documentos internos e não identificados: testado e não adotado (14/12/2026)

Foram analisados os documentos que ainda ficam em revisão por **não terem nenhum valor do lote no texto** (72 em janeiro, 24 em fevereiro, com gabarito). Os empates desses tipos são de títulos do mesmo fornecedor e do mesmo valor, que entram na pendência adiada (seção 2.2).

| Hipótese testada | Janeiro | Fevereiro | Decisão |
|---|---|---|---|
| Valor escrito em outro formato (sem milhar, ponto decimal, sem centavos) | 5 casos | 0 | ganho irrelevante |
| Valor do título = soma, diferença, dobro ou metade de valores do documento | 7 casos, sem padrão | 1 | não adotar |
| Parcela igual: valor do título × 2 a 12 aparece no documento, com fornecedor | 4 certos, 2 errados | 1 certo | precisão insuficiente |
| Fornecedor que aparece no texto e tem um único título no lote | 21 certos, 16 errados | 7 certos, 1 errado | precisão insuficiente |

**Por que esses documentos ficam sem valor:**
- em parte deles **não há nenhum valor** legível no texto (10 em janeiro, 6 em fevereiro);
- muitos são **imagens com OCR não confiável** (22 em janeiro, 8 em fevereiro), em que o valor existe no papel mas não foi lido;
- nos demais, o documento traz outro valor (por exemplo, o total de uma nota cujo título é só uma parte), sem uma relação fixa com o valor do título.

**Caminhos possíveis, fora da associação:** melhorar o OCR dessas imagens (é o que mais pode ajudar) ou usar uma fonte externa, como o extrato bancário. Por enquanto, esses documentos continuam indo para revisão.

## 2.6. OCR melhor e regra de fornecedor: medido, nada mudou (14/12/2026, KAN-218)

**OCR.** Foram refeitas as páginas por OCR dos 59 documentos `REVISAO_SEM_VALOR` com gabarito (48 em janeiro, 11 em fevereiro). Nada foi gravado no cache.

| Configuração | Valor do título aparece no texto | Associação: certo / errado / revisão |
|---|---|---|
| Atual (300 DPI, `--psm 3`) | 0 | — |
| 400 DPI, `--psm 3` | 8 | **9 / 1 / 49** |
| 400 DPI, `--psm 6` | — | 8 / 1 / 50 |
| 300 DPI, `--psm 6` (leitura em blocos) | 12 | 6 / 1 / 52 |
| Binarizada (Otsu) | 3 | — |
| Melhor de 4 rotações | 3 | — |
| Rotação pelo Tesseract (OSD) | 0 | — |

- A leitura em blocos acha mais valores, mas eles batem com vários títulos do dia e o documento continua em empate.
- Usar o texto novo no lugar do atual ou somado a ele dá o mesmo resultado.
- O melhor ganho (400 DPI) é de 9 documentos, menos de 1% do total dos dois meses, com 1 erro e OCR mais lento.
- Mudar o padrão exigiria rodar os dois meses inteiros, porque esta medição cobre só a etapa 1 e só os documentos sem valor. **Não adotado por enquanto.**

**O erro e a regra de fornecedor.** A primeira leitura foi que o erro vinha da evidência de fornecedor, que compara uma palavra só do nome (os dois fornecedores têm um primeiro nome em comum). Isso não se confirmou:

- o título escolhido era o **único candidato pelo valor**, e a regra associa esse candidato com ou sem fornecedor;
- dos 19 erros atuais que têm a evidência de fornecedor, 14 tinham um único candidato pelo valor e 5 são empates entre títulos do mesmo fornecedor;
- exigir todas as palavras do nome alteraria só 2 casos, que continuariam associados: **nenhum erro evitado**;
- a contra-evidência (ir para revisão quando outro título do dia tem NF ou fornecedor no documento e o escolhido não tem a NF) derrubaria de 126 a 493 associações certas por mês para evitar de 3 a 8 erros. O nº da NF bate por acaso com números de muitos títulos.

**Conclusão:** esses erros vêm de coincidência de valor quando o título certo não deixa evidência legível no documento. É um limite conhecido da abordagem, já refletido na precisão medida.

## 2.7. Busca em lotes vizinhos: medido, sem caso real (14/12/2026, KAN-217)

A regra 4 do projeto manda procurar o par também nos dias vizinhos. Antes de implementar, medi se isso acontece nos dados.

**Onde estão os títulos.** Para cada arquivo com contador único no nome manual, foi conferido se o título com esse contador no `_ESPELHO` bate com o nº da NF ou o fornecedor do nome:

| Mês | Título no próprio dia | Título só num dia vizinho | Nome sem NF/fornecedor reconhecível | Lote sem `_ESPELHO` |
|---|---|---|---|---|
| Janeiro | 931 | **0** | 85 | 0 |
| Fevereiro | 746 | **0** | 54 | 33 |

**Simulação.** Os documentos em revisão (sem valor ou em empate) e os sem `_ESPELHO` foram associados contra os lotes vizinhos:

| Janela | Certo | Só o contador bate | Errado | Mais de um vizinho | Nada |
|---|---|---|---|---|---|
| 1 lote para cada lado | 1 | 3 | 29 | 3 | 230 |
| 2 lotes para cada lado | 1 | 2 | 22 | 19 | 222 |

**Conclusão:** em janeiro e fevereiro o documento sempre está no dia do título. A busca nos vizinhos só encontra coincidências de valor. **Não implementada.**

Os 33 documentos dos dias 24 a 26 de fevereiro ficam sem associação porque esses dias **não têm `_ESPELHO`** na pasta. A solução é obter esses arquivos, não procurar nos vizinhos.

## 2.8. Camada de texto ilegível: OCR somado ao texto (14/12/2026, KAN-218, adotado)

**Problema.** Alguns scanners gravam no PDF uma camada de texto que existe mas não se lê. Como a página "tem texto", o projeto a tratava como digital e não aplicava o OCR. Isso escondia sobretudo notas fiscais.

**Regra adotada** (`inventario_documental.py`):

- `camada_ilegivel` aponta a página com pelo menos 15 palavras em que menos da metade é bem formada, ou que tem menos de 3 palavras comuns ("de", "valor", "nota", "cnpj"...).
- Essas páginas também passam pelo OCR (300 DPI). O texto do OCR é **somado** ao original, e a origem da página fica `digital_ocr`.
- A confiança desse OCR não entra na `qualidade_ocr` do documento.
- Caches antigos são atualizados com `cache_textos.py --atualizar-camada-ilegivel`.

**Por que somar.** No experimento, substituir o texto perdia valores ainda legíveis na camada original: +8 certos, mas 8 certos iam para revisão.

| Variante (experimento, só etapa 1) | Classificação | Associação |
|---|---|---|
| OCR substitui o texto | +17 NF reconhecidas; 8 vão para revisão | +8 certos; 8 certos → revisão; 1 → errado |
| OCR somado ao texto | +17 NF reconhecidas; 5 vão para revisão | +9 certos; 1 → errado |

**Resultado no fluxo completo** (71 documentos únicos atualizados no cache: 55 de janeiro e 16 de fevereiro; os demais repetem arquivos de janeiro):

| | Janeiro | Fevereiro |
|---|---|---|
| NF antes sem tipo, agora reconhecidas | 18 | 2 |
| NF que vão para revisão (o OCR revelou DACTE junto de DANFE) | 2 | 3 |
| Associação: revisão → certo | 8 | 1 |
| Associação: certo → errado | 0 | 1 |
| Gabarito (certo / errado / revisão) | 957 / 15 / 158 (antes 949 / 15 / 166) | 733 / 14 / 111 (antes 733 / 13 / 112) |

O erro novo de fevereiro: o OCR leu um valor que bate com outro título do lote, e esse único candidato tomou o lugar da associação certa por parcela de NF. A conferência por título mudou em 1 título de janeiro (Encontro de Contas passou a ter comprovante).

## 2.9. Um arquivo para vários títulos (fretes): medido, sem regra segura (15/12/2026)

São os documentos cujo nome manual tem vários contadores: 40 em janeiro e 21 em fevereiro, fora os dias sem `_ESPELHO`. **Nenhum foi associado errado.** O que falta é só revisão.

| Situação | Jan | Fev | Leitura |
|---|---|---|---|
| Certo pela soma da faixa (comprovante com o total) | 15 | 12 | a regra atual funciona |
| Certo por outra regra | 3 | 0 | — |
| Listagem de faturas de portal da transportadora | 8 | 6 | ver abaixo |
| Pacote de vários CT-e (vários fornecedores, 19 a 52 páginas) | 4 | 1 | o número do CT-e aparece só em parte dos títulos |
| Sem nenhum valor legível (imagem) | 4 | 1 | — |
| Outros | 6 | 1 | casos isolados |

**Listagem de faturas.** Página única do portal da transportadora, com a lista "Fatura / Emissão / Vencimento" e os valores de cada fatura. Ela acompanha o comprovante do mesmo grupo, que já é associado certo pela soma. Não há chave confiável:

- o número da fatura do portal (formato `nnnnnn/aaaa`) não aparece em nenhum campo do `_ESPELHO` (número da NF, lançamento, observações);
- o número da NF/CT-e dos títulos não aparece na listagem;
- a soma da listagem não aparece no documento;
- os valores dos fretes se repetem entre títulos do mesmo fornecedor. Por isso o valor abre candidatos em grupos vizinhos.

**Regras testadas e rejeitadas:**

| Regra testada | Resultado |
|---|---|
| Ligar à maior sequência de títulos do mesmo fornecedor coberta pelo documento | erra dezenas de boletos individuais da mesma transportadora (18 a 41 erros por mês) |
| Ligar à faixa já associada por soma a outro documento do mesmo lote | no melhor ajuste, 3 certos e 3 errados em janeiro |
| Ordem dos arquivos na pasta | descartada: a ordem vem do nome manual e não existirá na produção |

**Decisão da área (15/12/2026), corrigida no mesmo dia; regra adotada (etapa 3, `2026-12-15.2`).** O número da fatura não fica no ERP. A listagem é associada pelo **nome** da transportadora e pelo **valor**. Quando o valor se repete, vale a **ordem de entrada** dos documentos.

- **Transportadora:** a palavra distintiva do nome de um fornecedor do lote aparece na listagem. Todos os títulos com o mesmo código de fornecedor entram, porque a mesma transportadora aparece no `_ESPELHO` com dois nomes e o mesmo código.
- **Grupo:** sequência de 2 ou mais títulos consecutivos com o mesmo código e o mesmo nome. Títulos isolados não contam.
- **Valor:** se a listagem traz valores que só um dos grupos tem, ela vai para esse grupo → `ASSOCIADO_LISTAGEM`.
- **Valor repetido:** se a listagem traz valores de mais de um grupo, ou se duas listagens apontam o mesmo grupo, as listagens restantes vão para os grupos restantes pela ordem de entrada → `ASSOCIADO_ORDEM`. A ordem de entrada é a data de modificação do arquivo (`associacao.py --pasta`). Só se aplica quando o número de listagens e de grupos bate.
- **Listagem já associada por outra regra:** nada muda.

**Achado.** Nos 7 lotes, as duas "listagens" são o **mesmo arquivo** (conteúdo idêntico), salvo uma vez para cada grupo. A página traz os valores dos dois grupos, então o valor sempre se repete e a decisão cai na ordem de entrada.

**Resultado.** As 14 listagens passaram de revisão para certo, todas por ordem de entrada (8 em janeiro, 6 em fevereiro). Nenhum outro documento mudou. Gabarito: janeiro 965 / 15 / 150 (antes 957 / 15 / 158), fevereiro 739 / 14 / 105 (antes 733 / 14 / 111).

**Cuidado.** Na amostra, a data de modificação segue a ordem em que os arquivos foram renomeados à mão, e o grupo maior vem sempre primeiro. Na produção, a ordem precisa ser a de entrada real. Vale conferir os primeiros lotes.

## 2.10. Nota fiscal sem valor: número da NF pela chave de acesso (15/12/2026, adotado)

A nota fiscal sem valor do lote é o maior grupo em revisão: 46 documentos (33 em janeiro e 13 em fevereiro). O valor não bate por três motivos:

- o título é uma parcela, e a nota traz o total (cerca de 1/3 ou 1/2 do total);
- o título é líquido de retenções;
- o OCR lê mal o valor.

O número da NF do título quase sempre está no documento. Mas muitas vezes ele aparece só **dentro da chave de acesso** de 44 dígitos, nas posições 26 a 34.

**Regra adotada (regra 6, `2026-12-15.3`).** Ela vale quando não há valor, faixa nem parcela. O número da NF é tirado de uma chave de acesso **válida**: 44 posições, UF, mês, modelo de NF-e ou CT-e e DV módulo 11 conferidos (`validar_chave_dfe`). Se esse número identifica um único título do lote, o documento vai para ele → `ASSOCIADO_CHAVE`.

| Variante (só documentos sem valor) | Jan | Fev |
|---|---|---|
| NF da chave de acesso válida (**adotada**) | 6 certos, 0 errados | 2 certos, 0 errados |
| Número da NF solto no texto, 3 ou mais dígitos | 13 certos, 17 errados | 5 certos, 2 errados |
| Número da NF solto no texto, 5 ou mais dígitos | 10 certos, 14 errados | 4 certos, 0 errados |

O número solto no texto coincide com outros números, como recibos, comprovantes e boletos, e foi rejeitado.

**Resultado no fluxo completo:** 8 notas fiscais passaram de revisão para certo, nenhum outro documento mudou e não houve erro novo. Gabarito: janeiro 972 / 15 / 143, fevereiro 741 / 14 / 103.

## 2.11. Empate de mesmo fornecedor e mesmo valor: data e ordem de entrada (15/12/2026, adotado)

**O caso.** Vários títulos do mesmo fornecedor, com o mesmo valor, no mesmo lote, e um documento para cada um. Por exemplo: 9 títulos iguais da mesma pessoa e 9 comprovantes. Nem o valor nem o nome separam um documento do outro.

**Decisão da área (15/12/2026).** Ordenar pela data. Se a data for a mesma, vale a ordem de entrada dos documentos.

**Regra adotada (etapa 4, `2026-12-15.4`):**

- **Grupo:** documentos em `REVISAO_EMPATE` com os mesmos títulos candidatos e o mesmo papel (comprovante ou cobrança). Só vale quando o número de documentos é igual ao de títulos.
- **Data:** o vencimento do título. No documento, conta o vencimento de um único candidato que aparece no texto.
- **Pareamento:** com datas diferentes, títulos e documentos são pareados em ordem de data. Com a mesma data, os documentos seguem a ordem de entrada (data de modificação do arquivo), e os títulos, a ordem de contador. O resultado é `ASSOCIADO_ORDEM`.
- **Quando nada muda:** títulos com datas diferentes e um documento sem data reconhecida, ou número de documentos diferente do de títulos.

**Achado.** Nos empates desta amostra, os títulos têm a mesma emissão, o mesmo vencimento e a mesma liquidação. Só muda o lançamento. Por isso todos foram decididos pela ordem de entrada.

**Resultado.** 27 documentos passaram de revisão para certo: 18 em janeiro (12 comprovantes de transferência, 2 comprovantes de boleto, 2 boletos e 2 não identificados) e 9 em fevereiro (6 recibos de autônomo e 3 comprovantes de transferência). Não houve nenhum erro novo.

- Gabarito: janeiro 990 / 15 / 125 (antes 972 / 15 / 143), fevereiro 750 / 14 / 94 (antes 741 / 14 / 103).
- Conferência por título: em janeiro, 14 títulos saíram de "sem comprovante" para "comprovante OK". Em fevereiro, 3 títulos de débito em conta passaram a ter comprovante.

**Cuidado.** Na amostra, a data de modificação segue a ordem da renomeação manual, e o acerto de 100% pode ser em parte efeito disso. Na produção, se a ordem de entrada não seguir a ordem dos títulos, o documento continua no fornecedor e no valor certos, mas pode cair no título "irmão" (o contador fica trocado). Vale conferir os primeiros lotes.

## 2.12. Valor com leitura tolerante a erros de OCR (15/12/2026, adotado)

Muitos documentos sem valor são digitalizações com OCR fraco. O valor está lá, mas fora do formato `1.234,56` que a regra 1 exige.

**Regra adotada (regra 7, `2026-12-15.5`, último recurso).** Ela só vale quando não houve valor, faixa, parcela nem chave de acesso. Aceita estes formatos:

- `1234,56` e `1 234,56`;
- ponto como separador decimal: `1.234.56`;
- letras lidas no lugar de dígitos dentro de números: O → 0, l/I → 1, S → 5, B → 8.

Se um único título do lote tem esse valor, o documento vai para ele → `ASSOCIADO_TOLERANTE`.

**Trava.** Valor redondo abaixo de R$ 1.000 sem o fornecedor no texto não decide. É o mesmo padrão de coincidência visto nos erros de fevereiro (§2.1).

| Variante (só documentos sem valor) | Jan | Fev |
|---|---|---|
| Milhar sem ponto ou com espaço | 1 certo | — |
| + ponto decimal | 6 certos, 1 errado | 2 certos |
| + letras por dígitos | 7 certos, 1 errado | 3 certos |
| + trava do valor redondo e baixo (**adotada**) | **6 certos, 0 errados** | **3 certos, 0 errados** |

**Resultado no fluxo completo:** 9 documentos passaram de revisão para certo, sem erro novo nem outra mudança. Gabarito: janeiro 996 / 15 / 119, fevereiro 753 / 14 / 91.

**Limitação.** A trava foi escolhida olhando os dois meses juntos, então não há um mês de teste independente para esta regra.

## 2.13. O gabarito também erra: títulos "irmãos" e código de barras (15/12/2026, adotado)

**Orientação da área (15/12/2026).** Os nomes feitos à mão podem conter erros, e a IA não deve repeti-los. Por isso, cada `ERRADO` passou a ser comparado com as evidências dos dois lados: o título escolhido pelo sistema e o título do nome manual.

**Mudança 1: títulos irmãos separados só pela NF.** Quando o título vencedor e outro do mesmo fornecedor, com o mesmo valor, diferem apenas pela NF encontrada no texto, a NF deixa de decidir. A NF impressa pode ser a do título vizinho, como nos fretes de fevereiro (§2.1). Nesse caso o documento vai para o empate e segue a regra de data e ordem de entrada (§2.11).

- Antes da mudança, a NF decidia esses casos com 4 acertos e 4 erros, o mesmo que tirar a sorte.

**Mudança 2: o código de barras vale mais que a ordem.** Um comprovante decidido pela ordem de entrada passa a seguir o boleto que tem o mesmo código de barras (44 dígitos) → `ASSOCIADO_PAR`.

**Resultado (versão `2026-12-15.6`, contagem do gabarito):**

| Mês | Antes | Depois |
|---|---|---|
| Janeiro | 996 / 15 / 119 | 995 / 18 / 117 |
| Fevereiro | 753 / 14 / 91 | 759 / 8 / 91 |

Em janeiro, os erros novos são todos casos em que o nome manual é **incoerente**: o boleto e o próprio comprovante, com o mesmo código de barras, foram nomeados com títulos diferentes. Nesses casos, nenhuma associação coerente acerta os dois nomes; o sistema mantém boleto e comprovante juntos.

**Os erros que restam (25), por tipo de evidência:**

| Situação | Jan | Fev |
|---|---|---|
| Nome manual incoerente com o par de código de barras (erro comprovado do gabarito) | 4 | 0 |
| Sistema com evidência mais forte que o nome manual (provável erro do gabarito) | 12 | 3 |
| Evidências equivalentes | 1 | 3 |
| Nome manual com evidência mais forte (provável erro do sistema) | 0 | 2 |

**Testado e descartado.** Mandar para revisão os documentos ligados só pelo valor quando outro título tem a NF ou o fornecedor. Isso tiraria 50 a 170 certos para evitar 3 a 8 erros.

**Cuidado.** A ordem de entrada da amostra segue a renomeação manual (§2.11).

## 2.14. Respostas da área na planilha de suspeitas e chave de acesso acima do valor (15/12/2026, adotado)

**Respostas recebidas.** A área preencheu 6 das 25 linhas da planilha:

- **5 com o nome manual certo.** Em todas, o sistema tinha ligado o documento só pelo valor. Esse valor coincidia com um frete, um imposto retido ou outro título do dia. O certo era a NF com o fornecedor emitente.
- **1 respondida como "Sistema",** com uma observação sobre o formato do nome. Falta confirmar o que se quis dizer.

**Formato do nome confirmado pela área:** contador do `_ESPELHO` + NRO NF + nome do fornecedor. O valor e o código de barras não entram no nome. O código de barras só serve para achar documentos correspondentes.

**Regra testada para a NF com fornecedor:** um título com NF e fornecedor no texto passaria a vencer um título ligado só pelo valor.

- Em todos os tipos de documento, a regra quebraria 55 acertos e corrigiria 4.
- Só em notas fiscais, corrigiria 3 e quebraria 2.

O número de NF "solto" no texto coincide demais com outros números, e por isso essa regra foi descartada.

**Regra adotada (`2026-12-15.7`).** A NF tirada de uma chave de acesso válida vence um título ligado só pelo valor (sem NF nem código de barras), desde que aponte um único título. O resultado é `ASSOCIADO_CHAVE`.

- Ela corrige 3 documentos (2 cópias da mesma NF em janeiro e 1 em fevereiro), todos confirmados pela área, sem quebrar nenhum acerto.
- Gabarito: janeiro 997 / 16 / 117, fevereiro 760 / 7 / 91.
- As outras 3 respostas "nome manual certo" não têm chave de acesso legível e continuam como erro.

## 2.15. Correções do gabarito confirmadas pela área (15/12/2026)

**Respostas da área:**

- A nota que o nome manual ligava a um prestador de serviço pertence ao título da prefeitura (ISS retido). Houve troca de nomes, e o sistema estava certo.
- Nos 4 comprovantes cujo nome contradiz o código de barras, deve-se considerar que a pessoa errou a nomeação ou anexou o arquivo errado.

**Como entram na medição.** As correções ficam num CSV local, `diagnostico_correcoes_gabarito.csv`, fora do Git porque tem nomes de arquivos reais. O arquivo tem as colunas `caminho_relativo`, `contadores_corretos` e `fonte`.

- `associacao.py --correcoes <csv>` usa essas correções no lugar do nome manual, só para a conferência; a associação não muda.
- A saída ganhou a coluna `gabarito_corrigido`.

**Resultado com as 5 correções (gabarito):**

| Mês | Certos | Errados | Em revisão |
|---|---|---|---|
| Janeiro | 1.001 | 12 | 117 |
| Fevereiro | 761 | 6 | 91 |

Acerto quando o sistema decide (sem o lote `arquivos_pdf` de janeiro): 98,7% em janeiro e 99,2% em fevereiro.

**Os erros que restam (18):**

| Situação | Jan | Fev |
|---|---|---|
| Erro do sistema confirmado pela área (valor coincidente, sem chave de acesso) | 0 | 3 |
| Sistema com evidência mais forte que o nome manual (sem resposta) | 12 | 3 |

## 2.16. NF curta escrita com rótulo no comprovante (16/12/2026, adotado)

**O caso.** Um comprovante de transferência de dezembro empatou entre dois títulos de mesmo valor e mesma data, de fornecedores diferentes. O nome do favorecido no banco é a razão social, que não bate com o nome do `_ESPELHO`. O comprovante traz "Descrição: NF 07", e o título certo tem NF `000000007`. Só que a regra só comparava NFs com 3 ou mais dígitos, porque número curto solto no texto coincide com qualquer coisa.

**Regra adotada (`2026-12-16.1`).** A NF de qualquer tamanho conta como evidência "nf" quando o documento a escreve com rótulo: "NF 07", "NF-e 55", "NFS-e 12", "Nota fiscal nº 1234". Como "nf" só desempata títulos que já batem no valor, uma NF curta sozinha não associa nada.

**Resultado:** o comprovante passou de revisão para o título certo. Nenhum outro documento mudou em janeiro, fevereiro, junho e dezembro (DIA 01). Gabarito: janeiro 1001 / 12 / 117, fevereiro 761 / 6 / 91, junho 1067 / 15 / 57.

## 3. Análise dos erros (janeiro)

- **Pelo menos 6 parecem erros do próprio gabarito manual:**
  - num lote, dois arquivos estão com o contador do título vizinho, e o nº da NF do nome bate com o título escolhido pela regra;
  - noutro lote, dois fretes de mesmo valor estão com os nomes cruzados.
- **Mesmo valor e mesmo fornecedor** (parcelas): o documento cita as duas parcelas, e a regra escolheu a errada.
- **Documento que cita outro valor do lote** e não traz o valor do próprio título de forma legível.

## 4. Onde está a revisão restante (204)

| Causa | Docs | Próximo passo |
|---|---:|---|
| Não identificado / recibo de autônomo | ~73 | Revisar a extração de valor desses leiautes |
| Nota fiscal sem o valor do título (parcelada) | ~51 | NF + fornecedor como sugestão para quem revisa, com confirmação na etapa 2 (KAN-128) |
| Empates (mesmo valor) | ~56 | Etapa 2: par boleto ↔ comprovante pelo código de barras |
| Comprovante de transferência sem valor do lote | ~31 | Investigar: transferências entre empresas do grupo, adiantamentos, folha parcial |
| Arquivos de faixa restantes | 22 | Faixas com vários fornecedores, ou sem a soma no texto |

## 5. Limitações

- As regras foram ajustadas com janeiro e validadas em fevereiro. Os dias 24 a 26 de fevereiro não têm `_ESPELHO` e não puderam ser associados.
- Ainda não há busca em lotes vizinhos.
- As regras por grupo (Encontro de Contas, Fundo Fixo/cheque) ainda não estão aplicadas: a etapa 1 só liga documento a título.

## 6. Testes

`tests/test_associacao.py`: 24 testes com dados fictícios. Cobrem:
- valor do código (boleto, arrecadação, imagem);
- extração de valores;
- valor pago;
- fornecedor por palavra inteira;
- NF com e sem parcela;
- desempate e empate;
- documento composto;
- lote de comprovantes (folha);
- conferência com o gabarito;
- execução ponta a ponta.
