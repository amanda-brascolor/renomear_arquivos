# Relatório — Leitura estruturada do `_ESPELHO` (KAN-126)

Data: 10/12/2026
Versão do leitor: `2026-12-10.1`
Módulo: `espelho.py` · Testes: `tests/test_espelho.py`
Saída interna (fora do Git): `diagnostico_espelho.csv`

> Sem nomes, valores, códigos ou conteúdo identificável. Esta etapa **não** associa documentos, **não** renomeia arquivos e **não** lê os extratos bancários.

## 1. O que é o `_ESPELHO`

PDF com texto digital (não precisa de OCR), formado por:

1. **Relatório do ERP "Contas a Pagar por Vencimento"**: somente títulos liquidados, agrupados por data e por conta ou meio de pagamento (Bradesco Web, Itaú Web, Santander Web, BNB, Caixa Financeiro, Fundo Fixo, Encontro de Contas, Outros). Cada linha é um título. O ERP imprime um total (quantidade e valor) depois de cada grupo e no fim do relatório.
2. **Extratos bancários** do período, em leiautes diferentes por banco. Ainda não são lidos.

Colunas do relatório: lançamento, emissão, **contador**, **nº da NF**, **fornecedor**, observações, **valor**, vencimento, acréscimos, desconto, adiantamento, conferido, **forma de pagamento**, liquidado, descrição da conta, código do fornecedor, plano de contas, **data de liquidação**, conta, despesa, empresa e classificação.

O leiaute (página 843 × 624 pt, mesmas posições de coluna) é idêntico nos 37 arquivos analisados.

## 2. Como o leitor funciona

- Os campos vizinhos se sobrepõem no PDF: o lançamento invade a emissão e o fornecedor invade as observações. Por isso, o `extract_text` comum mistura os campos (ex.: `NFFO0443510/180/3/2025`).
- O leitor agrupa os caracteres **na ordem do fluxo do PDF**, o que separa cada campo, e atribui cada trecho à coluna pela posição horizontal de início.
- Há correções para campos que o ERP imprime colados:
  - lançamento + emissão;
  - forma de pagamento + "liquidado" (`BoletoSim`);
  - conferido + forma longa (`Sim Pix dinâmicoSim`);
  - despesa + empresa;
  - nº da NF longo encostado no fornecedor.
- Linhas de continuação (observação, fornecedor ou descrição quebrada) são anexadas ao registro anterior.
- O nº da NF é normalizado como aparece nos nomes de arquivo: `000492378/3` → `0004923783`.

## 3. Conferência com os totais do ERP

| Conjunto | `_ESPELHO` | Registros | Totais conferidos |
|---|---:|---:|---|
| Janeiro/2026 (`amostra/`) | 21 + 1 cópia | 861 (+40 da cópia) | 22 de 22 batem (quantidade e valor, por grupo e geral) |
| Fevereiro/2026 | 15 | 612 | 15 de 15 batem |

Em fevereiro, as pastas dos dias 24, 25 e 26 não têm `_ESPELHO`.

Campos vazios que **não** são falhas de leitura:
- `conta` vazia nos grupos "Outros" e "Encontro de Contas": não há conta bancária.
- `forma_pgto` vazia em "Encontro de Contas": não há pagamento.

## 4. Gabarito existente: as pastas já estão renomeadas à mão

As pastas de janeiro e fevereiro já estão renomeadas manualmente no padrão:

```text
<contador> <nº NF> <fornecedor truncado>.pdf          ← cobrança
<contador> COMP. <nº NF> <fornecedor truncado>.pdf    ← comprovante
<início>-<fim> ...                                    ← um documento para vários títulos
<contador> FERIAS Férias GE FÉRIAS - <nome>.pdf       ← férias
```

O `<contador>` é o **contador do `_ESPELHO`**. Isso responde boa parte do padrão de nome final (KAN-131) e dá um gabarito para medir a associação (KAN-127/128). O leitor tem uma conferência opcional (`--conferir-nomes`) que compara os contadores com os prefixos dos arquivos.

| Indicador (sem a cópia de janeiro) | Janeiro | Fevereiro |
|---|---:|---:|
| Registros do `_ESPELHO` | 861 | 612 |
| Registros sem nenhum arquivo com o prefixo | 54 | 82 |
| Registros cobertos por arquivo de faixa (`01-37` etc.) | 286 | 122 |
| Prefixo de arquivo sem registro no `_ESPELHO` | 9 | 3 |
| Nº da NF do nome diferente do `_ESPELHO` (1º título do arquivo) | 15 | 3 |

**O que explica os registros sem arquivo ou sem `COMP.`:**
- **Tarifas e débitos em conta** (`C.Débito`, principalmente no Itaú e no Santander) quase nunca têm documento.
- **Dinheiro / Caixa Financeiro / Fundo Fixo** e **Encontro de Contas** não têm comprovante bancário.
- **Fretes pagos por depósito** são agrupados em arquivos de faixa, às vezes sem a marca `COMP.`.
- Em fevereiro, parte das pastas parece não estar totalmente renomeada (registros de boleto e depósito sem arquivo).

**Consequência para a regra "todo comprovante deve ter par":** a regra vale no sentido comprovante → título. Mas **nem todo título do `_ESPELHO` terá comprovante**: tarifas, dinheiro, fundo fixo e encontro de contas precisam de regra própria.

### 4.1. Regras da área de negócio para títulos sem comprovante (10/12/2026)

| Grupo no `_ESPELHO` | Regra informada | Dados de jan+fev (títulos / com arquivo `COMP.`) |
|---|---|---|
| **Encontro de Contas** | já foi pago antes; não terá comprovante | 45 / 0 |
| **Caixa Financeiro** (caixa Brascolor) | às vezes tem cheque, mas não tem comprovante | 39 / 0 (os 39 têm arquivo com "cheque" no nome) |
| **Fundo Fixo - Brascolor** | idem | 17 / 0 (5 com "cheque" no nome) |

Observação sobre "do Encontro de Contas em diante": os grupos aparecem em **ordem alfabética** no relatório (BNB, Bradesco, Caixa, Encontro, Fundo Fixo, Itaú, Outros, Santander). Depois do Encontro de Contas vêm, portanto, Itaú e Santander, que **às vezes têm comprovante**:

| Grupo após o Encontro de Contas | Títulos | Com arquivo `COMP.` |
|---|---:|---:|
| Itaú Web | 50 | 17 |
| Santander Web | 15 | 4 |
| Fundo Fixo / Outros | 7 | 0 |

**Decisão (10/12/2026, confirmada pela área de negócio):** a regra vale pelo **grupo**, não pela posição.
- Encontro de Contas, Caixa Financeiro e Fundo Fixo: comprovante não exigido.
- Itaú e Santander: comprovante opcional. Quando existir, é associado normalmente. Quando faltar, não é erro se o título for tarifa ou débito em conta.

### 4.2. Regras complementares (10/12/2026)

| Caso | Regra | Situação |
|---|---|---|
| **Encontro de Contas** | Chega sem comprovante, porque já foi pago antes; é preciso uma busca externa. Não entra na regra "renomear só com o par": renomeia-se com os dados do `_ESPELHO` daquele pagamento. | decidido |
| **Fundo Fixo - Brascolor** | O **cheque** é considerado o comprovante. | decidido |
| **Contrato** | Pode ser considerado um tipo de comprovante. | a confirmar |
| **Extrato bancário** | Não é renomeado. | a confirmar |
| **Tarifa** (`C.Débito`) | Não precisa ser renomeada. | a confirmar |
| **Transportadora** | Vários documentos chegam separados e são agrupados em **um único documento composto**, associado ao título correspondente (os arquivos de faixa `01-37 ...` são esse caso). | decidido |

Conferência na pasta `amostra/DIA 10` (95 títulos; os totais do ERP batem):
- A pasta é **idêntica** a `02) FEV/DIA 10`: os 105 arquivos têm o mesmo conteúdo, então os números de fevereiro já a incluíam.
- As duas tarifas do Itaú não têm arquivo, o que é coerente com "tarifa não renomeia".
- O cheque do Fundo Fixo está num arquivo de faixa nomeado `90-83`. Os títulos do Fundo Fixo são de 90 a 93, então provavelmente é um erro de digitação de `90-93`. O leitor **não adivinha** faixas invertidas: elas ficam para conferência.
- Um comprovante foi marcado como `com` em vez de `COMP.`. O leitor passou a aceitar essa variante.

## 5. Limitações

1. Os extratos bancários ainda não são lidos (Bradesco, Itaú, Santander e outros leiautes).
2. As posições de coluna são fixas. Se o ERP mudar o relatório, a conferência de totais acusa a divergência, mas o leitor precisa ser ajustado.
3. A marca `COMP.` e os arquivos de faixa nos nomes manuais têm variações (`COMP`, `comp.`, espaços). O gabarito precisa ser usado com essa tolerância.
4. Um nome manual pode trazer outro nº de NF que não o do `_ESPELHO`. Esses casos precisam de conferência antes de serem usados como gabarito.

## 6. Testes

- `tests/test_espelho.py`: 18 testes com dados fictícios nas posições reais do leiaute. Cobrem:
  - separação de campos sobrepostos;
  - correções de campos colados;
  - continuações;
  - totais e divergências;
  - contador repetido;
  - nomes manuais e faixas;
  - localização de `_ESPELHO` com nomes variados.
- Suíte completa (`python -m unittest discover -s tests`): 149 testes, todos aprovados.

## 7. Próximos passos

1. Ler os extratos bancários (nº do documento e valor) para a etapa 2 da associação.
2. Usar o gabarito dos nomes manuais para medir a associação (KAN-127/128) e propor o padrão de nome (KAN-131).
3. Definir regra para títulos sem comprovante bancário (tarifas, dinheiro, fundo fixo, encontro de contas).
4. Ajustar `leitura_codigo._ignorar_espelho`: hoje só reconhece o nome exato `_ESPELHO`. Variantes como `_ESPELHO _merged (4).pdf` e `Relatório Contas a Pagar por Vencimento.pdf` entram como documento comum no inventário.
