# Relatório — Avaliação de OCR local (Tesseract) na amostra

Data da execução: 08/12/2026
Script: `avaliacao_ocr.py` (somente leitura)
Saídas internas (fora do Git): `diagnostico_ocr_avaliacao.csv`, `textos_ocr/`

> Este relatório não contém nomes, valores ou conteúdo dos documentos. Os documentos são citados apenas por identificador sequencial (D01…D74), cujo mapeamento para o arquivo está no CSV interno.

## 1. Objetivo

Verificar se um OCR **local** permite ler os PDFs da amostra que não possuem texto extraível pelo `pdfplumber`, como preparação para o inventário dos tipos documentais. Esta etapa **não** classifica documentos, **não** os associa entre si e **não** usa o `_ESPELHO`.

## 2. Ferramenta e método

| Item | Valor |
|---|---|
| OCR | Tesseract 5.4.0 (UB Mannheim), licença Apache 2.0, instalado via winget no perfil do usuário |
| Idioma | `por` (tessdata_fast, Apache 2.0) |
| Renderização | `pypdfium2`, 300 dpi, tons de cinza, em memória (nenhuma imagem gravada em disco) |
| Modo | `--psm 3`; detecção de orientação (`--psm 0`) antes; página girada testada quando a orientação indicada ≠ 0 |
| Processamento | 100% local; nenhum serviço externo; PDFs originais não modificados |

Para medir o acerto **sem leitura humana do conteúdo**, o OCR também foi executado nas páginas que já têm texto digital, comparando o resultado com o texto do `pdfplumber` (calibração).

## 3. Escopo

| Indicador | Resultado |
|---|---:|
| PDFs encontrados | 75 |
| `_ESPELHO` ignorado | 1 |
| PDFs analisados | 74 |
| Páginas analisadas | 99 |
| Páginas com texto digital (calibração) | 58 |
| Páginas sem texto digital (alvo do OCR) | 41 |
| PDFs inteiramente digitalizados (sem texto) | 30 |
| PDFs mistos (parte com texto, parte sem) | 0 |
| Erros de processamento | 0 |

Critério de "página sem texto digital": menos de 20 caracteres não brancos extraídos pelo `pdfplumber`.

## 4. Resultados — calibração (58 páginas com texto digital)

Acerto por palavra, independente da ordem de leitura (multiconjunto de palavras normalizadas sem acento e sem caixa):

| Métrica | Mínimo | P25 | Mediana | P75 | Máximo |
|---|---:|---:|---:|---:|---:|
| Palavras do texto digital encontradas no OCR | 0,173 | 0,509 | 0,929 | 0,951 | 0,993 |
| Números (≥ 2 dígitos) encontrados no OCR | 0,212 | 0,743 | 1,000 | 1,000 | 1,000 |
| Palavras alfabéticas (≥ 3 letras) encontradas | 0,088 | 0,556 | 0,951 | 0,980 | 1,000 |

Relação entre a confiança média informada pelo Tesseract e o acerto real:

| Confiança média da página | Páginas | Acerto mediano | Acerto mínimo |
|---|---:|---:|---:|
| < 80 | 6 | 0,268 | 0,175 |
| 80 a 90 | 20 | 0,575 | 0,173 |
| ≥ 90 | 32 | 0,950 | 0,691 |

Observações:

- O resultado é **bimodal**: cerca de metade das páginas é lida muito bem (≈ 0,95) e cerca de um quarto fica perto de 0,5.
- A confiança média do próprio Tesseract **acompanha** o acerto real, o que a torna um sinal útil de qualidade por página.
- As páginas com confiança < 90 concentram os documentos com termos de nota fiscal (16 das 17 páginas com esses termos). **Hipótese não verificada:** layouts densos e fontes pequenas de documentos fiscais prejudicam o OCR.
- A similaridade por sequência de caracteres (coluna `similaridade_com_texto_digital`, mediana 0,667) é sensível à ordem de leitura e subestima o acerto; por isso foi usada a métrica por palavra.

## 5. Resultados — páginas sem texto digital (41 páginas, 30 PDFs)

| Métrica | Mínimo | Mediana | Máximo |
|---|---:|---:|---:|
| Palavras reconhecidas por página | 47 | 257 | 629 |
| Confiança média por página | 58,0 | 89,4 | 94,9 |

| Confiança média da página | Páginas |
|---|---:|
| < 70 | 2 |
| 70 a 80 | 7 |
| 80 a 90 | 14 |
| ≥ 90 | 18 |

- Nenhuma página ficou sem palavras reconhecidas.
- Nenhuma página digitalizada estava rotacionada (detecção de orientação não indicou giro).
- Tempo médio: ≈ 6,5 s por página (incluindo a detecção de orientação).

Pela calibração, **18 de 41 páginas** estão na faixa de leitura confiável (≥ 90); **23 páginas** estão em faixas em que o OCR pode ter perdido parte relevante do texto.

### Expressões encontradas (indício, não classificação)

Contagem de páginas em que a expressão aparece no texto do OCR:

`cnpj` 21 · `vencimento` 19 · `recibo` 17 · `pagamento` 16 · `salario` 14 · `boleto` 13 · `ferias` 12 · `13_salario` 11 · `beneficiario` 10 · `pagador` 10 · `cpf` 8 · `pix` 4 · `comprovante` 3 · `nota_fiscal` 2 · nenhuma expressão: 3 páginas.

Por documento (30 PDFs digitalizados), agrupando pela primeira expressão característica:

| Indício | Documentos |
|---|---:|
| Menciona férias | 12 |
| Menciona boleto / vencimento | 11 |
| Menciona comprovante / transferência / Pix / TED | 7 |

**Achado relevante:** 11 dos 12 documentos digitalizados que mencionam férias também mencionam 13º salário. A simples presença de palavras-chave **não distingue** recibo de férias de recibo de 13º. É necessário definir, com a área de negócio, quais elementos do documento caracterizam cada tipo antes de qualquer regra de classificação.

## 6. Limitações

1. A calibração usa páginas digitais renderizadas, que são mais limpas que digitalizações reais; o acerto nas páginas digitalizadas pode ser **menor** que o medido.
2. A amostra de calibração é pequena (58 páginas) e as faixas de confiança têm poucas páginas abaixo de 80.
3. O acerto por palavra não mede a posição das palavras; um valor ou nome pode ser lido corretamente, mas em contexto errado.
4. A contagem de expressões é um indício para o inventário, **não** uma regra de classificação.
5. Nenhuma conferência humana do texto do OCR foi feita até o momento.
6. O Tesseract está instalado apenas nesta máquina e fora do PATH; o caminho é configurável por `--tesseract` ou pela variável `TESSERACT_CMD`.

## 7. Testes executados

- `tests/test_avaliacao_ocr.py`: 11 testes (normalização, expressões, interpretação de TSV e OSD, similaridade).
- Suíte completa (`python -m unittest discover -s tests`): 57 testes, todos aprovados.
- Após o experimento da seção 10: `tests/test_experimento_ocr.py` com 9 testes (limiar de Otsu, binarização, comparação por palavra e preservação de zeros à esquerda); suíte completa com 66 testes, todos aprovados.

## 8. Conclusão

O OCR local é **viável** para a amostra: leu todas as 41 páginas digitalizadas sem erro, e a confiança por página separa razoavelmente as leituras boas das ruins. Ele **não é suficiente, sozinho,** para decisões automáticas em cerca de metade das páginas digitalizadas.

## 9. Recomendações

1. Usar o texto do OCR no inventário documental somente com a origem marcada (`ocr`) e a confiança da página registrada, nunca misturado ao texto digital.
2. Tratar como preliminar a faixa de confiança ≥ 90 como "leitura utilizável"; abaixo disso, encaminhar campos decisivos para `REVISAO_MANUAL`. O limite deve ser revisado com mais dados.
3. Testar, na mesma métrica, melhorias para as páginas de baixa confiança (300 vs. 400 dpi, `--psm 4`/`6`, binarização) antes de adotar o OCR no fluxo.
4. Fazer a conferência humana de algumas páginas de cada faixa de confiança, comparando `textos_ocr/` com o PDF.
5. Esclarecer com a área de negócio como distinguir recibo de férias de recibo de 13º salário.
6. Registrar o Tesseract como pré-requisito no README quando o OCR for incorporado ao fluxo.

---

## 10. Experimento de melhoria das páginas de baixa confiança

Script: `experimento_ocr.py` (somente leitura; não grava imagens nem texto reconhecido)
Saída interna (fora do Git): `diagnostico_ocr_experimento.csv`

### 10.1. Configurações comparadas (99 páginas, 0 erros)

| Configuração | DPI | Modo (`--psm`) | Pré-processamento |
|---|---:|---:|---|
| `base_300_psm3` (atual) | 300 | 3 | tons de cinza |
| `400_psm3` | 400 | 3 | tons de cinza |
| `300_psm4` | 300 | 4 | tons de cinza |
| `300_psm6` | 300 | 6 | tons de cinza |
| `300_psm3_bin` | 300 | 3 | binarização (Otsu) |

Adicionalmente, nas 26 páginas digitais fracas, foram testados os modos para texto esparso `--psm 11` (300 e 400 dpi) e `--psm 12`.

### 10.2. Acerto nas páginas com texto digital

| Configuração | Acerto mediano (todas, 58) | Acerto mediano (fracas, 26) | Números (média, fracas) | Páginas com melhora > 5 p.p. | Páginas com piora > 5 p.p. |
|---|---:|---:|---:|---:|---:|
| `base_300_psm3` | 0,929 | 0,481 | 0,749 | — | — |
| `400_psm3` | 0,919 | 0,500 | 0,744 | 0 | 0 |
| `300_psm4` | 0,931 | 0,489 | 0,737 | 0 | 0 |
| `300_psm6` | 0,931 | 0,485 | 0,820 | 7 | 0 |
| `300_psm3_bin` | 0,925 | 0,484 | 0,736 | 0 | 0 |
| `300_psm11` | — | 0,476 | 0,743 | — | — |
| `300_psm12` | — | 0,476 | 0,756 | — | — |
| `400_psm11` | — | 0,486 | 0,729 | — | — |

- Escolher, por página, a configuração de maior confiança não melhora o resultado (acerto mediano 0,927).
- Mesmo escolhendo a melhor configuração por página com o gabarito em mãos (limite teórico), o acerto mediano seria 0,935.

### 10.3. Confiança nas páginas digitalizadas (sem gabarito)

| Configuração | Confiança mediana | Páginas ≥ 90 (de 41) | Fracas que passaram a ≥ 90 (de 23) |
|---|---:|---:|---:|
| `base_300_psm3` | 89,4 | 18 | 0 |
| `400_psm3` | 89,2 | 19 | 2 |
| `300_psm4` | 88,9 | 19 | 3 |
| `300_psm6` | 85,1 | 14 | 0 |
| `300_psm3_bin` | 87,7 | 18 | 0 |

### 10.4. Verificação do texto digital usado como gabarito

Para descartar a hipótese de que o problema estivesse no texto do `pdfplumber` e não no OCR, comparou-se a qualidade do texto digital das páginas fracas e boas: nenhuma página com marcadores `(cid:N)` (fonte sem mapeamento), proporção de palavras com vogais semelhante (0,938 vs. 0,916). As páginas fracas têm **mais caracteres** (mediana 1.942 vs. 1.540) e **mais pontuação** (proporção alfanumérica 0,849 vs. 0,927), o que é compatível com layouts densos e tabelados. O texto digital parece íntegro; a dificuldade está no OCR.

### 10.5. Calibração consolidada (todas as configurações, páginas digitais)

| Confiança média da página | Leituras | Acerto mediano | Acerto no 10º percentil |
|---|---:|---:|---:|
| < 80 | 40 | 0,270 | 0,197 |
| 80 a 85 | 38 | 0,420 | 0,250 |
| 85 a 90 | 79 | 0,916 | 0,372 |
| 90 a 93 | 87 | 0,941 | 0,924 |
| ≥ 93 | 46 | 0,993 | 0,993 |

A confiança ≥ 90 se mostrou um sinal consistente de leitura boa. Entre 85 e 90 o resultado é imprevisível. Abaixo de 85, a leitura é ruim.

### 10.6. Conclusão do experimento

1. **Nenhum ajuste de parâmetro resolve as páginas fracas.** As variações ficam dentro de ±2 p.p. no acerto por palavra.
2. `--psm 6` melhora a leitura de **números** nas páginas digitais fracas (0,749 → 0,820, 7 páginas melhores, nenhuma pior), mas reduz a confiança nas digitalizadas, onde não há gabarito para saber se a leitura melhorou ou piorou. **Não adotado** por falta de evidência nas páginas que realmente precisam de OCR.
3. Fica mantida a configuração `base_300_psm3`. A detecção de orientação pode ser dispensada para esta amostra (nenhuma página digitalizada rotacionada), o que reduz o tempo por página pela metade; deve ser reavaliada com novos lotes.
4. Limites preliminares para o uso do texto do OCR: **≥ 90** utilizável; **85 a 90** utilizável só com conferência dos campos decisivos; **< 85** não confiável (`REVISAO_MANUAL` para campos decisivos).
5. As páginas fracas de calibração são, em sua maioria, documentos fiscais **digitais**, que não precisam de OCR. Não está comprovado que as páginas digitalizadas fracas sofram do mesmo problema.

### 10.7. Próximas opções

- Testar o modelo `tessdata_best` de português (mais preciso e mais lento; arquivo de 8.159.939 bytes, Apache 2.0), com a mesma métrica.
- Conferência humana de algumas páginas digitalizadas fracas, para criar um gabarito real e medir o acerto onde o OCR é de fato necessário.
- Seguir para o inventário documental com a configuração atual, registrando a origem `ocr` e a confiança de cada página.
