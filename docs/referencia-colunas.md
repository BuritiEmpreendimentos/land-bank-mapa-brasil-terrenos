# Referência de Colunas: Land Bank

Este documento descreve quais colunas da planilha Excel o sistema lê, o que cada uma representa e quais regras devem ser respeitadas para o sistema funcionar corretamente.

---

## Regras gerais

| Regra | Detalhe |
|---|---|
| **Os nomes das colunas não podem mudar** | O sistema localiza cada coluna pelo nome (sem distinção de maiúsculas/minúsculas, espaços sobrando e quebras de linha; o restante do texto precisa ser idêntico). **Se uma coluna lida não for encontrada, o script para sem gravar o `data.json`.** |
| **A ordem das colunas não importa** | O sistema busca cada coluna pelo nome, não pela posição. Reordenar as colunas na planilha não quebra nada. |
| **Linhas completamente vazias são ignoradas** | Linhas onde todas as células estão em branco, ou só com espaços, são puladas automaticamente. |
| **Os dados ficam na aba `LANDBANK`** | O script lê especificamente essa aba do workbook (variável `EXCEL_SHEET` em `gerar_data.py`), não a aba marcada como "ativa" ao salvar o arquivo no Excel. |
| **O cabeçalho é detectado automaticamente** | O sistema procura, dentro da aba `LANDBANK`, a primeira linha cujo primeiro valor não-nulo seja exatamente `"ID"` e a usa como cabeçalho. Linhas de título acima dela (ex.: "Empreendimentos", contadores) são ignoradas. |
| **A leitura para depois de 200 linhas vazias seguidas** | A planilha tem abas formatadas até o fim da grade. Não deixe um bloco de dados separado dos demais por mais de 200 linhas em branco. |
| **Linha sem `ID` não entra** | Sem ID (vazio ou `0`) a linha não é vinculada a nenhum KML e fica fora de tudo: mapa, lista e totais, inclusive o número de empreendimentos (regra de contagem de 08/12/2026; antes, os valores dela somavam nos totais gerais). |
| **Linha sem área vendável não entra** | Linha com ID e com `Área Vendável Total m2` vazia, `0` ou não numérica fica fora do mapa, da lista e dos totais. Se todas as linhas de um ID saírem, o polígono dele também não aparece (regra de contagem de 08/12/2026). |

---

## Colunas lidas pelo sistema

### Identificação e controle

| Nome na planilha | Campo interno | O que o sistema espera |
|---|---|---|
| `ID` | `id` | Texto no formato `MAPnnn` (ex.: `MAP001`, `MAP135`). É a chave que vincula a linha ao arquivo KML correspondente. Várias linhas podem ter o mesmo ID (um KML, vários empreendimentos). **Não pode ser alterado depois que o KML já foi nomeado.** |
| `Nome da Gleba` (aceita também `Nome`) | `nome` | Texto livre com o nome da área. Usado na busca e como rótulo quando não há empreendimento definido. |
| `[ON / OFF]` | `on_off` | Número: `1` = ativo (ON), qualquer outro valor ou vazio = inativo (OFF). Controla o filtro de Status na página. |
| `Status Empreendimento` (aceita também `Status`) | `status` | Texto com o status do empreendimento (ex.: `LANDBANK`, `EM PROJETO`, `PAUSADO`). **Entram no site todas as linhas, menos as de status `LANÇADO`**, descartadas antes de qualquer cálculo. Status em branco entra. A comparação ignora maiúsculas, acentos e espaços sobrando. Se a coluna não existir, o script para. |

### Localização

| Nome na planilha | Campo interno | O que o sistema espera |
|---|---|---|
| `Regional` | `regional` | Texto. Deve ser um dos valores configurados no mapa de cores (ex.: `SUDESTE`, `NORDESTE I`). Controla a cor do polígono e o filtro de localização. |
| `Cidade` | `cidade` | Texto com o nome da cidade. Usado nos filtros e no popup do mapa. |
| `UF` | `uf` | Sigla do estado com 2 letras (ex.: `SP`, `MG`). Usado no contador de estados. |
| `Empreendimento` | `empreendimento` | Texto com o nome do empreendimento. Exibido como título no popup do mapa e na lista lateral. |

### Características do projeto

| Nome na planilha | Campo interno | O que o sistema espera |
|---|---|---|
| `Tipo` | `tipo` | Texto livre (ex.: `LOTEAMENTO`, `CONDOMÍNIO`). Exibido no popup. |
| `Ano Lançamento` | `year` | Número com o ano previsto de lançamento (ex.: `2026`). Usado no filtro de Ano Previsto. |
| `Trimestre` | `trimestre` | Texto com o trimestre previsto. Gravado no `data.json`; a interface atual ainda não exibe. |
| *(sem coluna)* | `codigo` | A coluna `Código Modelo` saiu da planilha. O campo continua no `data.json`, sempre vazio. |
| `Área Vendável Total m2` | `area_total` | Número em m² de área **vendável**. O sistema exibe o valor em m², sem conversão, como "Área Vendável". O gerador aceita o nome com acento (como na planilha de 07/12/2026) e sem acento, `Area Vendável Total m2` (como vinha até 02/12/2026). |
| `Total de Unidades` | `total_unidades` | Número inteiro. Somado nos totalizadores do painel lateral. |
| `Grau de Prioridade` | `prioridade` | Número. Gravado no `data.json`; a interface atual ainda não exibe. |

### Etapas do terreno

As quatro colunas abaixo alimentam o bloco "Andamento" do popup, na ordem em que aparecem aqui.

| Nome na planilha | Campo interno | Nome no popup | O que o sistema espera |
|---|---|---|---|
| `Projeto de Urbanismo Finalizado` | `etapa_urbanismo` | Urbanismo | Texto: `SIM`, `NÃO` ou `EM ANDAMENTO`. |
| `Projetos de Engenharia Finalizados` | `etapa_engenharia` | Engenharia | Idem. |
| `Empreendimento Aprovado` | `etapa_aprovacao` | Aprovação | Idem. |
| `Possui Registro Cartório` | `etapa_registro` | Registro | Idem. |

O popup mostra `SIM` como "Concluído", `EM ANDAMENTO` como "Em andamento" e `NÃO` como "Pendente", sem diferenciar maiúsculas, acentos e espaços. Célula vazia aparece como "Sem informação"; qualquer outro texto aparece como foi digitado. Cada etapa tem o seu estado: o sistema não exige que uma etapa esteja concluída para a seguinte estar.

### Financeiro

| Nome na planilha | Campo interno | O que o sistema espera |
|---|---|---|
| `VGV Total (R$mm)` | `vgv_total` | Número **em reais** na planilha, apesar do `(R$mm)` no nome. O script converte para R$ milhões (`FATOR_FINANCEIRO`). O cabeçalho pode ter ou não quebra de linha antes do parêntese. |
| `VGV Total (R$mm) BT` | `vgv_bt` | Idem. |
| `Valor de Compra da Área - Aquisição (R$mm)` | `custo_terreno` | Idem. |
| `Valor da Obra Total` | `custo_construcao` | Idem. |
| `% Participação BTSA` | `participacao_buriti` | Número decimal entre 0 e 1 (ex.: `0,35` para 35%). O sistema multiplica por 100 e exibe com `%`. |

> **Trava de unidade.** Depois da conversão, a mediana do VGV por linha precisa cair entre
> R$ 0,05 milhão e R$ 50.000 milhões (`FAIXA_VGV_MEDIANO`). Fora disso, o script para sem
> gravar: os valores foram lidos na unidade errada.

### Data

| Nome na planilha | Campo interno | O que o sistema espera |
|---|---|---|
| `Data de Lançamento` | `data_lancamento` | Data (formato Excel ou texto). Armazenada mas não exibida diretamente na interface atual. |

---

## Colunas que existem na planilha mas o sistema não lê

As colunas abaixo estão presentes no arquivo Excel e podem ser editadas livremente sem nenhum impacto no mapa:

```
Links, Status da área, Empresa UAU, Obra UAU, CNPJ, SPE, Tipo de Contrato,
Probabilidade, Nível de Possibilidade, V/F, % Participação Terreneiro,
% Participação Minoritários, Margem, VGL BTSA, VGL Paga Obra,
Valor Geral de Lançamento (VGL), Valor médio por terreno para venda,
Valor Obra por m², Valor da Obra por unidade, Valor de venda por m²,
Tamanho médio terreno m², Situação do Empreendimento
```

Atenção: o VGV é fórmula sobre `Valor de venda por m²`, `Tamanho médio terreno m²` e `Total de Unidades`. O sistema não lê essas três diretamente, mas mudar qualquer uma delas muda o VGV que o mapa mostra.

---

## O que NÃO pode ser alterado

1. **O nome das colunas lidas** (listadas nas tabelas acima). Renomear faz o script parar sem gerar o `data.json`.
2. **O ID de uma área que já tem KML**: o nome do arquivo KML é baseado nesse ID. Se mudar o ID na planilha sem renomear o KML (ou vice-versa), a área perde os dados.
3. **A célula `ID` como primeira do cabeçalho**: é por ela que o script encontra a linha de cabeçalho dentro da aba.
