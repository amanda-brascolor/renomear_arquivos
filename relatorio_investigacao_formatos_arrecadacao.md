# Investigação técnica dos formatos de códigos encontrados em PDFs

**Escopo:** inventário técnico dos candidatos extraídos de 74 PDFs, revisão dos 24 documentos sem candidato e proposta de critérios de validação. Este relatório não reproduz números de códigos nem estabelece associação entre documentos. A inspeção não alterou PDFs, código-fonte, testes ou dependências.

## 1. Resultado da amostra

| Medida | Resultado |
|---|---:|
| PDFs analisados | 74 |
| PDFs com ao menos um candidato | 50 |
| Candidatos encontrados no texto | 46 |
| Candidatos encontrados em imagem | 38 |
| PDFs sem candidato | 24 |
| PDFs com mais de um candidato | 32 |
| Candidatos reconhecidos por evidência estrutural estrita | 19 |
| Candidatos ainda sem classificação estrita | 65 |
| PDFs com erro de leitura | 0 |

As contagens de candidatos não são contagens de PDFs e os métodos textual e visual podem localizar itens diferentes no mesmo arquivo. Não houve candidato lido simultaneamente pelos dois métodos na execução analisada. Entre os 32 PDFs com múltiplos candidatos, 20 combinavam linha digitável bancária válida com número de controle explicitamente rotulado; os outros 12 continham códigos visuais distintos, como QR Pix e código de barras.

## 2. Inventário dos formatos

| Forma observada | Ocorrências | Evidência/uso provável | Tratamento na amostra |
|---|---:|---|---|
| Linha digitável bancária, 47 dígitos | 20 | Boleto bancário; composição de campos 10 + 11 + 11 + 1 + 14 | As três DVs de campo passaram módulo 10 e a DV geral do código de barras reconstruído passou módulo 11 em todas as 20. |
| Código de barras bancário, 44 dígitos | 19 ITF + 6 Code 128 | As 6 leituras Code 128 têm estrutura de chave de DFe, não de cobrança. Nas 19 ITF, 7 têm estrutura de arrecadação e DV compatível, 8 têm estrutura de boleto bancário e DV compatível, e 4 permanecem sem classificação. |
| Representação numérica de arrecadação, 48 dígitos | 6 | Quatro grupos de 11 dados + DV, normalmente impressos como 4 grupos de 12 | Todas começam com produto 8, segmento 5, código de valor/referência 8. As quatro DVs dos grupos e a DV geral do código de barras reconstruído passaram módulo 11. |
| QR Code | 12 | 9 payloads Pix dinâmicos BR Code; 3 URLs de consulta fiscal paulista | Nos 9 Pix, estrutura EMV TLV, GUI Pix, URL dinâmica e CRC16 válidos. As URLs fiscais foram tratadas como consulta/documento, não como código de pagamento. |
| Número de controle | 20 ocorrências associadas às linhas 47 | Identificador administrativo, explicitamente rotulado “N° de controle” | Manter como campo próprio; não promover a código de pagamento nem chamar de divergência da linha digitável. |
| Code 39 numérico, 21 dígitos | 1 | Sem regra de domínio confirmada | Manter pendente para classificação. |

Também ocorreram 20 candidatos textuais de 18 dígitos e os 12 payloads QR acima. Os 18 dígitos eram números de controle nos documentos examinados. QR Pix coexistia com outro meio de pagamento em 9 PDFs, portanto os códigos representam opções de pagamento distintas. As 6 leituras visuais Code 128 correspondem a chaves de documentos fiscais: todas satisfazem a estrutura de chave DFe de 44 posições e DV módulo 11; cinco indicam modelo 55 (NF-e) e uma modelo 57 (CT-e). Isso é compatível com os DANFEs observados.

### Base normativa e limites

O leiaute FEBRABAN v8 define o código de arrecadação de 44 posições: produto 8; segmento; identificador do valor/referência; DV geral; valor/referência; identificador da entidade e campo livre. O segmento 5 designa órgãos governamentais. Os códigos 6/7 usam módulo 10 e 8/9 módulo 11 para a DV geral. A representação impressa de 48 dígitos adiciona DVs de apresentação aos quatro grupos, que não fazem parte do código de barras. [Leiaute FEBRABAN v8](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20-%20C%C3%B3digo%20de%20Barras%20-%20Vers%C3%A3o%208%20-%2011_05_2026.pdf) e [índice de leiautes FEBRABAN](https://portal.febraban.org.br/pagina/3425/33/pt-br/layout-febraban).

O manual da SEFAZ-RJ descreve a relação entre os 44 dígitos do código e a representação de arrecadação em quatro grupos de 11 dados mais DV. O documento é específico do DARJ; usamos apenas a regra estrutural que também consta no leiaute FEBRABAN, sem inferir por ele a origem federal de qualquer documento da amostra. [Manual Webservice DARJ, SEFAZ-RJ](https://portal.fazenda.rj.gov.br/pagamentos/wp-content/uploads/sites/40/2023/10/Manual-do-Webservice-DARJ-SEFAZ-RJ-v.7.pdf).

Para boletos, o BCB explica a estrutura da operação e a especificação SIGCB da Caixa documenta a linha de 47 posições, DVs dos campos, fator/valor e reconstrução do código bancário. O SIGCB é fonte específica da Caixa; na amostra, a fórmula foi observada como válida para todos os 20 candidatos de 47 dígitos, incluindo prefixos bancários diferentes. [BCB: como funciona o boleto](https://www.bcb.gov.br/meubc/faqs/p/como-funciona-a-operacao-com-boleto) e [especificação SIGCB da Caixa](https://www.caixa.gov.br/Downloads/cobranca-caixa/ESP_COD_BARRAS_SIGCB_COBRANCA_CAIXA.pdf).

As chaves DFe/NF-e têm 44 posições e DV módulo 11, conforme o [MOC NF-e/NFC-e](https://moc.sped.fazenda.pr.gov.br/NFe_NFCe/VisaoGeral.html); o papel do código no DANFE é descrito em [código de barras do DANFE](https://moc.sped.fazenda.pr.gov.br/NFe_NFCe/NFe_NFCe/DanfeCodigoBarras.html). Pix usa QR BR Code/EMV, com payload estruturado e CRC; ver [Manual de Padrões para Iniciação do Pix, BCB](https://www.bcb.gov.br/content/estabilidadefinanceira/pix/Regulamento_Pix/II_ManualdePadroesparaIniciacaodoPix.pdf).

## 3. Documentos sem candidato

A revisão abrangeu os 24 documentos que não tiveram candidato no relatório da execução investigativa: 26 páginas ao todo. Doze PDFs tinham texto extraível e doze eram digitalizações sem camada textual. Todas as páginas foram examinadas pelo fluxo visual configurado (180/300 dpi e três variantes); nenhuma leitura produziu código nesses 24 documentos. A avaliação visual adicional foi feita em folhas de contato reduzidas, então a confiança abaixo se refere à presença de código de pagamento legível no material apresentado, não à inexistência de qualquer marca gráfica.

| Documento (nome original) | Texto | Evidência observada | Conclusão e confiança |
|---|---|---|---|
| `07 COMP.  OC22779 Eletro Flash.PDF` | Sim | Comprovante de Transação Bancária, uma página, transferência Pix; imagem embutida é logotipo | Comprovante de transferência, sem código de boleto/QR de pagamento observado; alta. |
| `07 OC22779 Eletro Flas.pdf` | Não | Pedido de compra e capturas de e-mail em 3 páginas; há QR incidental em imagem de etiqueta/embalagem, sem decodificação | Provável material de compra/etiqueta, não código financeiro. Confiança média; revisão manual em recorte de maior resolução só se esse tipo de anexo fizer parte do escopo. |
| `08 COMP.  FERIAS Férias GE FERIAS CARLOS ALEXANDRE .pdf` | Sim | Recibo/comprovante de férias | Sem código de pagamento observado; alta. |
| `08 FERIAS Férias G.pdf` | Não | Aviso/recibo de férias digitalizado, uma página | Sem código de pagamento observado; alta. |
| `09 COMP.  FERIAS Férias GE FERIAS EDILENE GOMES DA SIL.pdf` | Sim | Recibo/comprovante de férias | Sem código de pagamento observado; alta. |
| `09 FERIAS Férias GE FERIAS EDILENE GOMES DA SILVA.pdf` | Não | Aviso/recibo de férias digitalizado, uma página | Sem código de pagamento observado; alta. |
| `10  COMP. FERIAS Férias GE.pdf` | Sim | Recibo/comprovante de férias | Sem código de pagamento observado; alta. |
| `10 FERIAS Férias GE FERIAS JEMESON RODRIGUES.pdf` | Não | Aviso/recibo de férias digitalizado, uma página | Sem código de pagamento observado; alta. |
| `11 COMP.  FERIAS Férias GE FERIAS JOÃO GOMES DA MOTA NETO.pdf` | Sim | Recibo/comprovante de férias | Sem código de pagamento observado; alta. |
| `11 FERIAS Férias GE FERIAS JOÃO GOMES DA MOTA NETO (2).pdf` | Não | Aviso/recibo de férias digitalizado, uma página | Sem código de pagamento observado; alta. |
| `12 COMP.  FERIAS Férias GE FERIAS JOAQUIM SOARES BARBOSA.pdf` | Sim | Recibo/comprovante de férias | Sem código de pagamento observado; alta. |
| `12 FERIAS Férias GE FERIAS JOAQUIM SOARES BARBOSA.pdf` | Não | Aviso/recibo de férias digitalizado, uma página | Sem código de pagamento observado; alta. |
| `13 COMP.  FERIAS Férias GE FERIAS LEANDRO CAMPOS DA.pdf` | Sim | Recibo/comprovante de férias | Sem código de pagamento observado; alta. |
| `13 FERIAS Férias GE FERIAS LEANDRO CAMPOS DA SILV.pdf` | Não | Aviso/recibo de férias digitalizado, uma página | Sem código de pagamento observado; alta. |
| `14 COMP.  FERIAS Férias GE FERIAS MARCOS MATEUS MILANEZ.pdf` | Sim | Recibo/comprovante de férias | Sem código de pagamento observado; alta. |
| `14 FERIAS Férias GE FERIAS MARCOS MATEUS MILANEZ.pdf` | Não | Aviso/recibo de férias digitalizado, uma página | Sem código de pagamento observado; alta. |
| `15  COMP. FERIAS Férias GE FERIAS MICHAEL G.pdf` | Sim | Recibo/comprovante de férias | Sem código de pagamento observado; alta. |
| `15 FERIAS Férias GE FERIAS MICHAEL GONÇALVE.pdf` | Não | Aviso/recibo de férias digitalizado, uma página | Sem código de pagamento observado; alta. |
| `16 COMP.  FERIAS Férias GE FERIAS NATHALINE FERNAN.pdf` | Sim | Recibo/comprovante de férias | Sem código de pagamento observado; alta. |
| `16 FERIAS Férias GE FERIAS NATHALINE FERNANDA DE.pdf` | Não | Aviso/recibo de férias digitalizado, uma página | Sem código de pagamento observado; alta. |
| `17 COMP.  FERIAS Férias GE FERIAS RICARDO HENR.pdf` | Sim | Recibo/comprovante de férias | Sem código de pagamento observado; alta. |
| `17 FERIAS Férias GE FERIAS RICARDO HENRIQUE SILVAD.pdf` | Não | Aviso/recibo de férias digitalizado, uma página | Sem código de pagamento observado; alta. |
| `18 COMP.  FERIAS Férias G.pdf` | Sim | Recibo/comprovante de férias | Sem código de pagamento observado; alta. |
| `18 FERIAS Férias GE FERIAS SUNAMITA PATRICIO PINHEIRO.pdf` | Não | Aviso/recibo de férias digitalizado, uma página | Sem código de pagamento observado; alta. |

O pressuposto de que todo arquivo conteria um código de pagamento não se confirma: recibos de transferência e documentos de férias não são boletos, e o conjunto contém também um pedido de compra/e-mails. O QR incidental no pedido é o único caso que permanece sem interpretação suficiente; isso não justifica classificá-lo como financeiro.

## 4. Ambiguidades e critérios seguros

1. **Linha 47 + “N° de controle” de 18 dígitos:** são campos semanticamente distintos. A proximidade textual genérica usada pelo extrator pode produzir ambiguidade falsa. A etiqueta explícita deve determinar o papel do número de controle; ele não compete como outro boleto.
2. **QR Pix + código de barras:** são meios de pagamento alternativos quando ambos aparecem no mesmo documento. Preservar os dois com tipo e localização próprios; não declarar divergência de leitura.
3. **QR de consulta fiscal + chave/código fiscal:** URL de consulta e identificador fiscal têm papéis distintos. Um não valida nem substitui o outro.
4. **Código visual de 44 dígitos:** comprimento não identifica formato. Usar conteúdo do campo, simbologia, DV e contexto para distinguir boleto, arrecadação e chave DFe.
5. **Código 44 de arrecadação:** para produto 8, validar estrutura FEBRABAN e DV geral pela regra indicada no campo código (6/7 módulo 10; 8/9 módulo 11). Quando a representação impressa tiver 48 posições, validar também cada DV de apresentação e reconstruir os 44 dados antes da validação geral.
6. **Resultado válido não prova liquidação nem beneficiário:** dígitos verificadores detectam erros estruturais; não confirmam que a cobrança existe, está atual, pertence a determinada pessoa/empresa ou foi paga.
7. **Sem candidato não significa ausência física:** resolução, rotação, contraste, recorte ou simbologia não suportada podem impedir leitura. Registrar método, páginas, qualidade e resultado inconclusivo em vez de converter falha em “não contém código”.

## 5. Especificação de validadores (proposta, não implementada)

### Arrecadação 48 / código 44

- Aceitar somente dígitos após normalização de separadores permitidos; reter valor original e localização.
- Para 48 posições, dividir em quatro grupos de 12; conferir DV de cada grupo conforme módulo 10/11 previsto para a representação; remover cada DV para obter os 44 dados.
- Confirmar produto 8 e coerência do segmento/código de valor. Para amostras como prefixo 858, código 8 seleciona módulo 11 para DV geral.
- Calcular DV geral na posição 4 segundo leiaute FEBRABAN e comparar; rejeitar formato inválido, nunca “corrigir” o número silenciosamente.
- Resultado: `válido estruturalmente`, `inválido` ou `inconclusivo`, com verificações executadas e motivo. Não inferir entidade/tributo somente pelo prefixo.

### Boleto bancário 47 / código 44

- Linha 47: validar comprimento, os três DVs locais módulo 10, extrair DV geral e reconstruir sequência de 44 posições segundo a ordem do leiaute.
- Validar DV geral módulo 11 do código reconstruído; verificar moeda e campos disponíveis sem interpretar fator/data fora de contexto de versão.
- Registrar o banco identificado pelo campo correspondente, sem restringir a validação a uma instituição.
- Fonte normativa principal de implementação deve ser o leiaute bancário aplicável; SIGCB serve como referência técnica comprovada para esta amostra.

### Chave DFe de 44 posições

- Validar composição de UF, AAMM, CNPJ, modelo, série, número, forma de emissão, código numérico e DV.
- Calcular DV módulo 11 conforme MOC e conferir coerência de UF/mês/modelo; usar modelo 55/57 para classificar NF-e/CT-e quando aplicável.
- Não tratar uma chave fiscal como linha de pagamento só por ter 44 dígitos ou estar em simbologia linear.

### QR Pix e QR não-Pix

- Fazer parse TLV EMV com comprimentos estritos, verificar GUI `br.gov.bcb.pix`, interpretar modo estático/dinâmico e validar CRC16/CCITT-FALSE do payload.
- Em QR dinâmico, registrar URL como dado sensível operacional; validar sintaxe, sem buscar URL automaticamente nem expor payload em logs.
- Se a GUI não for Pix, manter como QR desconhecido/URL. Para domínios fiscais, classificar somente após regra de domínio explícita e manter URL sanitizada.
- Nunca converter QR desconhecido em código inválido; manter tipo pendente.

### Código 39 / identificadores desconhecidos

- Guardar simbologia, conteúdo, comprimento e página sem atribuir semântica financeira.
- Exigir especificação ou evidência contextual adicional antes de um validador de domínio.

## 6. Arquitetura futura sugerida

Sem alterar a implementação atual, uma evolução segura pode separar o fluxo em etapas:

1. **Aquisição:** extrair texto e renderizar páginas; manter método, página, coordenadas e confiança de cada detecção.
2. **Detecção:** estratégias independentes para regex/contexto textual e simbologias visuais (ITF, Code 128, Code 39, QR), sem classificar por comprimento isolado.
3. **Normalização:** remover apenas pontuação conhecida, guardar original e conservar coordenadas e contexto local.
4. **Registro de formatos:** validadores plugáveis com contrato comum (`tipo`, `status`, `evidências`, `motivos`, `versão da regra`), começando por arrecadação, boleto, DFe e BR Code.
5. **Resolução semântica:** distinguir código de pagamento, chave fiscal, número de controle e QR de consulta com rótulos próximos e contexto de página.
6. **Resultado:** separar `candidato`, `validade estrutural`, `classificação semântica` e `situação externa` (esta última só com fonte autorizada). Vários meios de pagamento devem coexistir.
7. **Auditoria e privacidade:** logs sem números completos; armazenar apenas trechos mascarados, hash se necessário, versão das regras, origem e motivos. Não correlacionar documentos sem solicitação explícita.
8. **Cobertura:** medir falsos positivos, candidatos pendentes, páginas sem texto, simbologias não suportadas e validação de cada DV separadamente; manter conjunto de exemplos sintéticos sem dados pessoais.

## 7. Limitações

Os resultados descrevem somente a amostra examinada e as regras citadas. Não houve consulta a bancos, Receita, SEFAZ ou sistemas de liquidação para confirmar existência, titularidade, vencimento ou pagamento. A categoria dos 4 códigos ITF de 44 dígitos restantes, o Code 39 de 21 dígitos e o QR incidental no pedido de compra permanecem pendentes. Nenhum código completo foi incluído neste relatório.
