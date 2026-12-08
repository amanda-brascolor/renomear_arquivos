# Relatório da correção controlada do reconhecimento GUI Pix

Data: 2026-12-07

## 1. Resumo executivo

- Problema original: o validador comparava o GUI Pix de forma sensível a maiúsculas e minúsculas.
- Correção: comparação exata do campo GUI, com normalização local apenas via `casefold()`.
- Resultado: os seis falsos negativos passaram a `QR_PIX_DINAMICO` com `VALIDO`.
- Os três Pix anteriormente confirmados continuaram válidos.
- Foram executados 46 testes completos, todos aprovados.
- O novo diagnóstico foi criado em `diagnostico_codigos_pix_corrigido.csv`, sem substituir os diagnósticos anteriores.

Classificação final: `APROVADO`.

## 2. Alterações realizadas

Arquivos modificados:

- `validacao_codigos.py`: adicionada comparação case-insensitive limitada ao valor do campo GUI do template Pix.
- `tests/test_validacao_codigos.py`: adicionados testes positivos, negativos e de preservação para o GUI.

Arquivo criado:

- `diagnostico_codigos_pix_corrigido.csv`
- `relatorio_correcao_pix.md`

Não houve alteração de `leitura_codigo.py`, `main.py`, requisitos, validadores não Pix, PDFs ou diagnósticos anteriores.

## 3. Testes automatizados

Testes Pix focados: 9 aprovados.

Testes do validador completo: 32 aprovados.

Suíte completa:

- 46 testes executados;
- 46 aprovados;
- 0 falhas;
- nenhum teste deixou de ser carregado após a instalação de `zxing-cpp`.

Cobertura adicionada:

- GUI em minúsculas;
- GUI em maiúsculas;
- GUI com capitalização mista;
- Pix estático e dinâmico;
- GUI ausente;
- GUI de outro domínio;
- GUI incompleto;
- GUI semelhante, mas não idêntico;
- preservação do payload original.

## 4. Reprocessamento

- PDFs encontrados: 75;
- PDFs ignorados como `_ESPELHO`: 1;
- PDFs analisados: 74;
- candidatos encontrados: 101;
- candidatos textuais: 58;
- candidatos visuais: 43;
- confirmações cruzadas: 0;
- erros de processamento: 0;
- tempo: 284,03 segundos;
- PDFs sem candidatos: 11;
- PDFs com múltiplos candidatos: 35.

O reprocessamento não modificou os PDFs.

## 5. Comparação dos nove QR Codes Pix

| Caso | Estado anterior | Estado posterior | Conclusão |
|---|---|---|---|
| 22 000002672 Mega Produtos Graficos.pdf | Inconclusivo / não Pix | Válido / QR Pix dinâmico | CRC válido; promovido |
| 31 000000272 RL CONTABILIDA.pdf | Inconclusivo / não Pix | Válido / QR Pix dinâmico | CRC válido; promovido |
| 32 INSS052025 SefazPe DARF PARA PAGAMENTO D.pdf | Inconclusivo / não Pix | Válido / QR Pix dinâmico | CRC válido; promovido |
| 34 INSS052025 SefazPe.pdf | Inconclusivo / não Pix | Válido / QR Pix dinâmico | CRC válido; promovido |
| 35 INSS072025 SefazPe.pdf | Inconclusivo / não Pix | Válido / QR Pix dinâmico | CRC válido; promovido |
| 37 INSS052025 SefazP.pdf | Inconclusivo / não Pix | Válido / QR Pix dinâmico | CRC válido; promovido |
| 29 000009145 Real Mangueiras.pdf | Válido / QR Pix dinâmico | Válido / QR Pix dinâmico | Sem alteração |
| 33 INSS042025 SefazP.pdf | Válido / QR Pix dinâmico | Válido / QR Pix dinâmico | Sem alteração |
| 36 INSS072025 SefazPe DARF PARA PAGAMENTO DE INSS.pdf | Válido / QR Pix dinâmico | Válido / QR Pix dinâmico | Sem alteração |

Nenhum payload, URL ou código completo foi reproduzido neste relatório.

## 6. Regressão

A comparação do diagnóstico anterior com o corrigido encontrou exatamente seis diferenças. Todas são as seis reclassificações Pix previstas.

- Nenhum candidato não Pix mudou;
- números de controle preservados;
- chaves DFe preservadas;
- arrecadações preservadas;
- boletos preservados;
- URLs fiscais preservadas;
- candidatos desconhecidos não relacionados preservados;
- candidatos inválidos continuaram 0.

## 7. Métricas comparativas

| Métrica | Antes | Depois | Diferença |
|---|---:|---:|---:|
| PDFs processados ativos | 74 | 74 | 0 |
| Candidatos textuais | 58 | 58 | 0 |
| Candidatos visuais | 43 | 43 | 0 |
| Confirmações cruzadas | 0 | 0 | 0 |
| Candidatos estruturalmente válidos | 57 | 63 | +6 |
| Candidatos não aplicáveis | 32 | 32 | 0 |
| Candidatos inconclusivos | 12 | 6 | -6 |
| QR Pix confirmados | 3 | 9 | +6 |
| QR Pix dinâmicos | 3 | 9 | +6 |
| PDFs com múltiplos candidatos | 35 | 35 | 0 |
| PDFs sem candidatos | 11 | 11 | 0 |
| Erros de processamento | 0 | 0 | 0 |

Distribuição posterior por categoria:

| Categoria | Quantidade |
|---|---:|
| Arrecadação 48 | 6 |
| Arrecadação 44 | 7 |
| Boleto 47 | 20 |
| Código de barras bancário 44 | 12 |
| Chave DFe | 6 |
| QR Pix dinâmico | 9 |
| URL fiscal | 3 |
| Número de controle | 32 |
| Desconhecidos | 6 |

## 8. Critérios de aceite

1. GUI Pix independente da caixa: atendido.
2. Comparação exata sem substring: atendido por igualdade casefold.
3. Payload original preservado: atendido.
4. Seis casos promovidos: atendido.
5. Três casos confirmados permanecem válidos: atendido.
6. CRC16 preservado: atendido.
7. Estrutura TLV preservada: atendido.
8. Payloads inválidos continuam rejeitados: atendido nos testes existentes.
9. GUIs negativos impedem falso positivo: atendido.
10. Arrecadações preservadas: atendido.
11. Boletos preservados: atendido.
12. DFe preservado: atendido.
13. Números de controle e URLs fiscais preservados: atendido.
14. Candidatos desconhecidos preservados: atendido.
15. Suíte completa executada: atendido.
16. Novo diagnóstico separado criado: atendido.
17. Métricas reconciliadas: atendido.
18. PDFs não modificados: atendido.
19. Sem commit ou push: atendido.

## 9. Pendências e riscos residuais

- Os validadores estruturais não confirmam liquidação, vencimento, titularidade ou existência externa das cobranças.
- A instalação de `zxing-cpp` foi necessária no ambiente, mas já constava nas dependências.
- O ambiente não possui repositório Git nesta pasta, portanto não foi possível verificar branch ou diffs Git.

## 10. Conclusão

Resultado: `APROVADO`.

A correção resolveu exclusivamente o reconhecimento case-insensitive do GUI Pix. Os seis casos auditados foram reclassificados corretamente como Pix dinâmicos válidos, os três casos confirmados permaneceram válidos e não houve alteração em candidatos não Pix. A suíte completa passou com 46 testes.
