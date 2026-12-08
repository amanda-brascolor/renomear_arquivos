# Auditoria técnica dos resultados atuais

Data da auditoria: 2026-12-07

## 1. Resumo executivo

A auditoria examinou os arquivos efetivamente existentes, o CSV validado, o código de validação e os testes disponíveis. Foram encontrados **75 PDFs físicos**, **101 registros de candidatos** e **57 candidatos classificados como VALIDOs**.

O achado mais relevante é que seis payloads originalmente descritos como Pix dinâmicos não foram confirmados por diferença de caixa na identificação do GUI: os payloads usam `BR.GOV.BCB.PIX`, enquanto o parser procura exatamente `br.gov.bcb.pix`. Os seis têm TLV completo, modo dinâmico, campos Pix esperados e CRC16 correto. Portanto, a classificação atual é um falso negativo do parser, não um truncamento ou erro de CRC.

Conclusão para a próxima fase: **BLOQUEADO** até corrigir o reconhecimento do GUI do Pix e ampliar o teste dessa variante. Os candidatos não-Pix validados são estruturalmente consistentes, mas os Pix precisam ser reavaliados após a correção.

## 2. Escopo e metodologia

Inspecionados:

- `leitura_codigo.py`
- `validacao_codigos.py`
- `diagnostico_codigos_validado.csv`
- `relatorio_investigacao_formatos_arrecadacao.md`
- testes existentes
- 75 PDFs da pasta `amostra/arquivos_pdf`

Não houve alteração dos PDFs, dos arquivos de produção ou dos diagnósticos anteriores.

Métodos:

- reconciliação das contagens físicas com o CSV;
- reexecução independente dos validadores sobre os registros do CSV;
- inspeção TLV local dos seis casos não confirmados;
- cálculo CRC16/CCITT-FALSE dos mesmos payloads;
- inspeção das regras de DVs bancários, arrecadação e DFe;
- execução da suíte `unittest` existente.

Nenhuma URL foi acessada e nenhum payload completo foi usado neste relatório.

## 3. Situação dos seis QR Codes Pix

O relatório anterior cita nove QR Codes Pix. O CSV atual confirma três como dinâmicos válidos e mantém seis como `INCONCLUSIVO`, todos no formato `QR_CODE_DESCONHECIDO`.

| Caso | Documento | Extração | TLV | GUI | Modo | URL | CRC16 | Causa | Conclusão |
|---|---|---|---|---|---|---|---|---|---|
| PIX-01 | 22 000002672 Mega Produtos Graficos.pdf | Visual, página 1 | Estrutura válida; tags raiz consistentes | `BR.GOV.BCB.PIX`, não reconhecida por busca sensível a caixa | 12/dinâmico | Presente no template | Informado confere | GUI_NAO_RECONHECIDA | Falso negativo; revalidar após normalizar GUI |
| PIX-02 | 31 000000272 RL CONTABILIDA.pdf | Visual, página 1 | Estrutura válida; tags raiz consistentes | `BR.GOV.BCB.PIX`, não reconhecida por busca sensível a caixa | 12/dinâmico | Presente no template | Informado confere | GUI_NAO_RECONHECIDA | Falso negativo; revalidar após normalizar GUI |
| PIX-03 | 32 INSS052025 SefazPe DARF PARA PAGAMENTO D.pdf | Visual, página 1 | Estrutura válida; tags raiz consistentes | `BR.GOV.BCB.PIX`, não reconhecida por busca sensível a caixa | 12/dinâmico | Presente no template | Informado confere | GUI_NAO_RECONHECIDA | Falso negativo; revalidar após normalizar GUI |
| PIX-04 | 34 INSS052025 SefazPe.pdf | Visual, página 1 | Estrutura válida; tags raiz consistentes | `BR.GOV.BCB.PIX`, não reconhecida por busca sensível a caixa | 12/dinâmico | Presente no template | Informado confere | GUI_NAO_RECONHECIDA | Falso negativo; revalidar após normalizar GUI |
| PIX-05 | 35 INSS072025 SefazPe.pdf | Visual, página 1 | Estrutura válida; tags raiz consistentes | `BR.GOV.BCB.PIX`, não reconhecida por busca sensível a caixa | 12/dinâmico | Presente no template | Informado confere | GUI_NAO_RECONHECIDA | Falso negativo; revalidar após normalizar GUI |
| PIX-06 | 37 INSS052025 SefazP.pdf | Visual, página 1 | Estrutura válida; tags raiz consistentes | `BR.GOV.BCB.PIX`, não reconhecida por busca sensível a caixa | 12/dinâmico | Presente no template | Informado confere | GUI_NAO_RECONHECIDA | Falso negativo; revalidar após normalizar GUI |

Os três casos confirmados são:

- 29 000009145 Real Mangueiras.pdf
- 33 INSS042025 SefazP.pdf
- 36 INSS072025 SefazPe DARF PARA PAGAMENTO DE INSS.pdf

Os seis casos não confirmados são preservados integralmente no CSV. Não há evidência de truncamento, perda de caracteres ou divergência textual/visual nesses registros. Todo conteúdo visual foi decodificado diretamente sem acesso externo.

## 4. Auditoria dos candidatos válidos

Revalidação independente de todos os candidatos do CSV reproduziu exatamente os formatos e estados registrados.

| Categoria | Quantidade atual |
|---|---:|
| Arrecadação de 48 dígitos | 6 |
| Arrecadação de 44 dígitos | 7 |
| Boleto bancário de 47 dígitos | 20 |
| Código de barras bancário de 44 dígitos | 12 |
| Chaves DFe de 44 dígitos | 6 |
| QR Pix confirmados | 3 |
| URLs fiscais reconhecidas | 3 |
| Total estruturalmente válido | 57 |

Observações:

- Arrecadação 44/48: os DVs locais e o DV geral estão implementados pelos algoritmos módulo 10 ou módulo 11 conforme o identificador. A amostra atual não apresentou divergência na revalidação.
- Boleto 47/44: DVs locais módulo 10, reconstrução de 44 posições e DV geral módulo 11 conferiram na revalidação.
- Chave DFe: UF, mês, modelo e DV módulo 11 são verificados. Os casos validados pertencem aos modelos fiscais suportados.
- Pix: o cálculo CRC foi verificado localmente nos casos válidos e nos seis casos pendentes.
- URLs fiscais: a classificação está limitada ao domínio paulista previsto pelo validador e não envolve acesso externo.
- Os validadores não confirmam existência, beneficiário, vencimento ou liquidação.

## 5. Auditoria dos números de controle

Há 32 registros do tipo `NUMERO_CONTROLE_18`.

- Todos são preservados como identificadores distintos.
- Não são promovidos a código de pagamento.
- A coexistência com linha digitável não cria conflito no algoritmo `_ha_conflito`, que exclui números de controle dos grupos de divergência.
- Os casos sem linha digitável permanecem como outros identificadores ou candidatos não aplicáveis.
- A classificação não depende apenas do comprimento: há exigência explícita do rótulo contextual.

## 6. Auditoria dos documentos sem candidatos

O conjunto atual contém 11 PDFs sem registro candidato:

1. 08 FERIAS Férias G.pdf
2. 09 FERIAS Férias GE FERIAS EDILENE GOMES DA SILVA.pdf
3. 10  FERIAS Férias GE FERIAS JEMESON RODRIGUES.pdf
4. 11 FERIAS Férias GE FERIAS JOÃO GOMES DA MOTA NETO (2).pdf
5. 12 FERIAS Férias GE FERIAS JOAQUIM SOARES BARBOSA.pdf
6. 13 FERIAS Férias GE FERIAS LEANDRO CAMPOS DA SILV.pdf
7. 14 FERIAS Férias GE FERIAS MARCOS MATEUS MILANEZ.pdf
8. 15 FERIAS Férias GE FERIAS MICHAEL GONÇALVE.pdf
9. 16 FERIAS Férias GE FERIAS NATHALINE FERNANDA DE.pdf
10. 17 FERIAS Férias GE FERIAS RICARDO HENRIQUE SILVAD.pdf
11. 18 FERIAS Férias GE FERIAS SUNAMITA PATRICIO PINHEIRO.pdf

Classificação atual: `LEITURA_INCONCLUSIVA` no CSV. Nos nomes, conteúdo e tipos documentais conhecidos, esses arquivos são predominantemente digitalizações de férias. Portanto, a classificação mais adequada é `AUSENCIA_REAL_DE_CANDIDATO` ou `REVISÃO_MANUAL_NECESSARIA` apenas em caso de dúvida visual. O relatório antigo tratava 24 documentos desse estado, mas o CSV atual tem 11; essa diferença precisa ser corrigida.

## 7. Auditoria das métricas

Contagens conciliadas:

| Medida | Resultado atual |
|---|---:|
| PDFs físicos | 75 |
| Registros no CSV | 101 candidatos mais 11 linhas sem candidato |
| Candidatos textuais | 58 |
| Candidatos visuais | 43 |
| Confirmações cruzadas texto/imagem | 0 |
| Estruturalmente válidos | 57 |
| Inválidos | 0 |
| Não aplicáveis | 32 |
| Inconclusivos | 12 |
| PDFs com múltiplos candidatos | 35 |
| PDFs sem candidatos | 11 |

Não foram encontrados candidatos contabilizados em duplicidade entre texto e imagem no CSV atual. O relatório anterior apresentava métricas de uma execução diferente ou anterior e não corresponde ao conjunto atual:

- informava 74 PDFs, mas há 75 físicos;
- informava 24 PDFs sem candidato, mas há 11;
- informava 19 reconhecimentos estruturais, mas há 57 válidos;
- afirmava que nove Pix estavam validados, mas apenas três estão confirmados.

O `_ESPELHO` está ignorado pelo código e não entra como documento ativo.

## 8. Resultado dos testes

Execução: `python -m unittest discover -s tests -p "test_*.py" -v`

- 28 testes de validação executaram e passaram;
- o módulo `test_leitura_codigo` não carregou porque `zxingcpp` não está instalado no ambiente;
- portanto, a carga da suíte ficou incompleta.

Cobertura existente:

- Pix válido estático/dinâmico;
- CRC incorreto;
- TLV malformado;
- campos obrigatórios;
- GUI não Pix;
- URL fiscal;
- DVs de arrecadação;
- DVs de boleto;
- chave DFe;
- números de controle;
- coexistência de candidatos;
- preservação no CSV.

Cobertura ausente ou insuficiente:

- variante GUI em caixa alta;
- campos adicionais em ordem diferente;
- mais casos para TLV malformado por comprimento;
- comparação direta contra todos os seis Pix pendentes.

## 9. Problemas encontrados

### ACHADO-01 — GUI Pix não é normalizado

- Evidência: seis payloads usam `BR.GOV.BCB.PIX`; `validacao_codigos.py` compara com `br.gov.bcb.pix` sem normalização.
- Impacto: seis Pix dinâmicos são classificados como desconhecidos.
- Gravidade: ALTA
- Recomendação: comparar o GUI em caixa normalizada e cobrir caixa alta/baixa por testes.
- Alteração: exige alteração de código.

### ACHADO-02 — Métricas do relatório anterior estão obsoletas

- Evidência: divergências entre o relatório antigo e o CSV atual em quantidade de PDFs, ausência de candidatos e confirmação Pix.
- Impacto: pode induzir decisões a partir de uma linha de base incorreta.
- Gravidade: ALTA
- Recomendação: usar o CSV como resultado operacional atual e regenerar ou retirar conclusões antigas divergentes.
- Alteração: acompanhamento/documentação; não sobrescrever nem excluir o relatório antigo.

### ACHADO-03 — Suíte de testes incompleta no ambiente

- Evidência: `test_leitura_codigo.py` não importa `zxingcpp`, impedindo o carregamento dos testes de leitura.
- Impacto: leitura visual e regressões de PDF não foram validadas nesta execução.
- Gravidade: MÉDIA
- Recomendação: avaliar a instalação da dependência já declarada como necessária, sem adicionar novas dependências, ou ajustar o ambiente antes da próxima validação.
- Alteração: configuração/ambiente; não alterar testes para mascarar a falha.

### ACHADO-04 — Conteúdo sensível em CSV

- Evidência: o CSV contém payloads, URLs e códigos completos.
- Impacto: o arquivo pode expor dados operacionais sensíveis em relatórios ou compartilhamentos.
- Gravidade: ALTA
- Recomendação: manter o dado bruto apenas em armazenamento local restrito; usar identificadores e hashes em relatórios gerais.
- Alteração: exige alteração futura de registros/logs, não deste relatório.

## 10. Riscos técnicos

- Falso negativo de Pix pode subestimar opções de pagamento válidas.
- Relatório antigo pode ser confundido com diagnóstico atual.
- A ausência de execução dos testes de leitura visual deixa a qualidade da extração visual menos demonstrada.
- A validação estrutural não confirma cobrança real, titularidade ou pagamento.
- Outros códigos/URLs desconhecidos devem permanecer inconclusivos até haver regra documentada.

## 11. Recomendações priorizadas

1. Corrigir o reconhecimento do GUI Pix por comparação case-insensitive.
2. Adicionar testes positivos para GUI em caixa alta e manter testes negativos de GUI diferente.
3. Reprocessar os seis casos com o mesmo validador corrigido e atualizar apenas um novo diagnóstico.
4. Corrigir ou complementar o relatório antigo sem sobrescrever o arquivo existente.
5. Restaurar o ambiente com `zxingcpp` para completar a suíte de leitura visual.
6. Não promover códigos inconclusivos ou não aplicáveis para associações futuras.
7. Guardar payloads sensíveis fora de relatórios gerais.

## 12. Conclusão sobre a prontidão

Recomendação: **BLOQUEADO**.

Os 57 candidatos válidos atuais apresentam consistência estrutural independente, e os números de controle estão corretamente separados dos meios de pagamento. Entretanto, os seis Pix dinâmicos de caixa alta não foram confirmados por uma falha clara e verificável do parser. Como o erro é relevante para a confiabilidade da identificação Pix, a próxima fase de associação não deve começar até que a correção seja feita, os seis casos sejam revalidados e a suíte de leitura visual seja executada integralmente.
