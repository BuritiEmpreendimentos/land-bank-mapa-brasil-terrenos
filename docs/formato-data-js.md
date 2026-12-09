# Formato do arquivo `data.json`

O arquivo `src/data.json` é gerado automaticamente pelo script `gerar_data.py` e **não deve ser editado manualmente**. É um JSON puro, carregado via `fetch('src/data.json')` em `app.js` (não um script global `DATA`).

---

## Estrutura raiz

```javascript
const DATA = {
  items:            [...],   // Array de terrenos
  colors:           {...},   // Mapeamento regional → cor hex
  stats:            {...},   // Estatísticas globais
  regional_summary: {...},   // Resumo por regional
  last_updated:     "..."    // String de data/hora da última geração
};
```

---

## `items[]`

Cada entrada representa um terreno. Pode ter origem apenas no KML, apenas na planilha, ou em ambos.

```javascript
{
  id:  "MAP001",              // ID único no formato MAP### (extraído do nome do arquivo KML ou da planilha)
  n:   "Nome do Terreno",     // Nome extraído do KML (tag <name> do Document)
  p:   [                      // Lista de polígonos (pode ser [] se sem KML)
    [[lat, lng], [lat, lng], ...]   // Um polígono = lista de pares [lat, lng]
  ],
  c:   [-15.123, -47.456],    // Centroide calculado [lat, lng] (null se sem geometria)
  e:   { ... }                // Dados da planilha (null se KML sem vínculo na planilha)
}
```

### Campo `e` — dados da planilha

```javascript
e: {
  nome:                "Nome da Gleba",
  codigo:              null,        // A coluna saiu da planilha; o campo continua no contrato, vazio
  regional:            "CENTRO-OESTE",
  cidade:              "Brasília",
  uf:                  "DF",
  empreendimento:      "Nome do Empreendimento Completo",
  tipo:                "LOTEAMENTO",
  year:                2027,
  on_off:              1,           // 1 = Ativo, 0 = Inativo
  area_total:          150000,      // Área vendável, em m²
  total_unidades:      320,
  vgv_total:           48.5,        // Em R$ milhões (a planilha traz em reais; o script converte)
  vgv_bt:              24.25,       // Em R$ milhões (participação Buriti)
  custo_terreno:       8.2,         // Em R$ milhões (valor de compra da área)
  custo_construcao:    32.1,        // Em R$ milhões (valor da obra total)
  participacao_buriti: 0.5,         // Fração de 0 a 1 (a interface mostra em %)
  data_lancamento:     "2027-04-01", // String ISO ou null
  // Campos novos (dezembro de 2026): aditivos, não mudam os anteriores
  status:              "EM PROJETO", // Status Empreendimento, como está na planilha
  trimestre:           "2T27",
  prioridade:          3,
  etapa_urbanismo:     "SIM",          // "SIM", "NÃO", "EM ANDAMENTO" ou null
  etapa_engenharia:    "EM ANDAMENTO",
  etapa_aprovacao:     "NÃO",
  etapa_registro:      null
}
```

> Campos ausentes na planilha chegam como `null`. Datas chegam como string `"YYYY-MM-DD"` ou `null`.
>
> Um `data.json` gerado antes dos campos novos continua valendo: sem os campos de etapa, o popup simplesmente não mostra o bloco "Andamento".

---

## `colors{}`

Mapeamento de regional para cor hexadecimal. Definido em `gerar_data.py` (dict `CORES`) — esta é a **única fonte de verdade** das cores.

```javascript
colors: {
  "NORTE":           "#c0392b",
  "NORDESTE I":      "#d35400",
  "NORDESTE II":     "#e67e22",
  "CENTRO OESTE":    "#27ae60",
  "CENTRO OESTE II": "#16a085",
  "CENTRO-OESTE":    "#27ae60",   // a planilha atual escreve com hífen
  "CENTRO-OESTE II": "#16a085",
  "SUDESTE":         "#2980b9",
  "SUL":             "#8e44ad",
  "TOCANTINS":       "#0e6655",
  "OESTE":           "#c2185b",
  "None":            "#7f8c8d"
}
```

---

## `stats{}`

Estatísticas globais. As somas e as contagens da planilha consideram as linhas que passam na regra de entrada (todos os status, menos `LANÇADO`) e na regra de contagem (com ID e com área vendável maior que zero, desde 08/12/2026). Até então, as linhas sem ID entravam nas somas e nas contagens sem virar item do mapa.

```javascript
stats: {
  total:          142,        // Total de itens (KML + planilha)
  total_planilha: 138,        // Linhas que passam na regra de entrada e na de contagem
  total_ativo:    110,        // Linhas com on_off = 1
  total_inativo:  28,         // Linhas com on_off diferente de 1
  total_units:    18500,      // Soma de total_unidades
  total_area:     4200000,    // Soma de area_total em m²
  total_vgv:      1850.5,     // Soma de vgv_total em R$ milhões
  total_vgv_bt:   925.25      // Soma de vgv_bt em R$ milhões
}
```

---

## `regional_summary{}`

Resumo agregado por regional, calculado sobre os itens com dados da planilha (ativos e inativos). Linha sem ID não vira item e, por isso, não entra aqui: a soma das regionais pode ficar menor que os totais de `stats`.

```javascript
regional_summary: {
  "NORTE": {
    count: 12,          // Quantidade de itens
    units: 1800,        // Soma de unidades
    vgv:   210.5        // Soma de VGV Total em R$ milhões
  },
  // ... uma entrada por regional presente nos dados
}
```

---

## `last_updated`

String em português com a data da última execução do `gerar_data.py`.

```javascript
last_updated: "Dados atualizados em 30 de junho de 2026"
```

---

## Itens sem vínculo

| Situação | `e` | `p` | `c` |
|---|---|---|---|
| KML + planilha | `{ ... }` | `[[...]]` | `[lat, lng]` |
| Só KML (sem linha na planilha) | `null` | `[[...]]` | `[lat, lng]` |
| Só planilha (sem arquivo KML) | `{ ... }` | `[]` | `null` |

No `app.js`, a função `isLinked(item)` retorna `true` quando `item.e` é não-nulo e `item.e.regional` é não-nulo.
