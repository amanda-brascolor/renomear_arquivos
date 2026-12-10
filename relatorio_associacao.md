# Relatório — Associação documento → `_ESPELHO`, etapa 1 (KAN-127)

Data: 10/12/2026
Versão das regras: `2026-12-10.1`
Módulo: `associacao.py` · Testes: `tests/test_associacao.py`
Saída interna (fora do Git): `diagnostico_associacao.csv`

> Somente números agregados. Nada foi renomeado. A decisão usa **apenas o conteúdo** do documento. O nome atual do arquivo (renomeação manual) serve só como gabarito para medir o resultado.

## 1. Regra

Para cada PDF, procuram-se os títulos do `_ESPELHO` do **mesmo lote** (pasta do dia):

1. **Valor abre os candidatos.** Entram os títulos cujo valor aparece no documento, seja:
   - no texto;
   - embutido num código de barras válido (boleto, ou arrecadação com valor real).

   Também vale o **valor pago** (valor + acréscimos − desconto).
2. **Desempate** entre títulos com o mesmo valor:
   - o código de barras pesa mais;
   - depois contam o nº da NF e o nome do fornecedor no texto. O fornecedor é comparado por palavra inteira, ignorando palavras genéricas como "Transportadora" e "Ltda".
3. **Resultado:**
   - **ASSOCIADO:** um único título.
   - **REVISAO_EMPATE:** títulos empatados.
   - **REVISAO_SEM_VALOR:** nenhum valor do lote aparece no documento.

Duas variações foram testadas e descartadas:
- **Exigir uma segunda evidência além do valor:** evitava 2 erros, mas perdia 56 acertos.
- **Tratar NF divergente como conflito:** o nº da NF coincide por acaso com outros números do documento, o que gerava centenas de alarmes falsos.

## 2. Resultado em janeiro/2026

Base: 1.057 documentos com gabarito (sem a cópia `arquivos_pdf`).

| | Documentos | % |
|---|---:|---:|
| Associados corretamente | 791 | 74,8% |
| Associados ao título errado | 19 | 1,8% |
| Para revisão (empate ou sem valor) | 247 | 23,4% |
| **Precisão** quando associa | | **97,7%** |

Por tipo de documento (classificação atual):

| Tipo | Certo | Errado | Revisão |
|---|---:|---:|---:|
| Comprovante de pagamento de boleto | 318 | 5 | 6 |
| Boleto de cobrança | 180 | 5 | 37 |
| Comprovante de transferência | 110 | 2 | 32 |
| Não identificado | 80 | 1 | 53 |
| Nota fiscal | 50 | 6 | 51 |
| Arquivo de faixa (vários títulos) | 3 | 0 | 37 |
| Recibo de autônomo | 1 | 0 | 21 |
| Aviso/recibo de férias | 17 | 0 | 0 |
| Tributo / arrecadação | 28 | 0 | 2 |
| Administrativo interno / fatura | 4 | 0 | 8 |

## 3. Análise dos 19 erros

- **Pelo menos 6 parecem erros do próprio gabarito manual:**
  - num lote, dois arquivos estão nomeados com o contador do título vizinho, e o nº da NF do nome bate com o título escolhido pela regra;
  - noutro lote, dois fretes de mesmo valor estão com os nomes cruzados.
- **Mesmo valor e mesmo fornecedor** (parcelas): o documento cita as duas parcelas, e a regra escolheu a errada.
- **Documento que cita outro valor do lote** (por exemplo, uma tarifa ou outro título) e não traz o valor do próprio título de forma legível.

## 4. Onde está a revisão e como reduzi-la

| Causa | Docs | Próximo passo |
|---|---:|---|
| Arquivo de faixa (transportadora etc.) | 37 | Associar à **soma** de títulos consecutivos do mesmo fornecedor (documento composto) |
| Nota fiscal sem o valor do título (parcelada) | ~50 | Usar NF + fornecedor quando o valor não bate, com verificação na etapa 2 |
| Boleto sem código no texto | ~35 | Usar o código lido da **imagem** (o inventário já lê; o texto acha bem menos boletos) |
| Recibo de autônomo, não identificado | ~75 | Revisar a extração de valor desses leiautes |
| Empates (mesmo valor) | 60 | Etapa 2: o par boleto ↔ comprovante pelo código de barras resolve parte deles |

## 5. Limitações

- Só janeiro foi medido: fevereiro ainda não tem inventário nem OCR. Fevereiro deve servir de **validação independente**, já que as regras foram ajustadas olhando janeiro.
- Ainda não há busca em lotes vizinhos.
- As regras por grupo (Encontro de Contas, Fundo Fixo/cheque) ainda não estão aplicadas: a etapa 1 só liga documento a título.

## 6. Testes

`tests/test_associacao.py`: 15 testes com dados fictícios. Cobrem:
- valor do código (boleto e arrecadação);
- extração de valores;
- valor pago;
- fornecedor por palavra inteira;
- NF com e sem parcela;
- desempate e empate;
- conferência com o gabarito;
- execução ponta a ponta.
