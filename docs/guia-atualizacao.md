# Guia de Atualização: Land Bank

Este documento explica como adicionar novas áreas, editar áreas existentes e atualizar o site após qualquer mudança na planilha ou nos arquivos KML.

---

## Visão geral do fluxo

```
1. Editar a planilha Excel  →  2. Adicionar/renomear KML  →  3. Rodar o script  →  4. Publicar
```

O site não lê a planilha diretamente. O script `gerar_data.py` combina a planilha com os KMLs e gera o arquivo `data.json`, que é o que o site usa (carregado via `fetch()` em `app.js`). **Toda atualização termina rodando o script e publicando o `data.json`.**

> A planilha da área tem várias abas. O script lê especificamente a aba **`LANDBANK`** (configurado em `EXCEL_SHEET` no início de `gerar_data.py`), e não a aba que estiver marcada como "ativa" ao salvar o arquivo no Excel. Dentro dessa aba, o cabeçalho é localizado automaticamente pela linha que começa com `ID`.
>
> Entram no site **todos os registros, menos os de `Status Empreendimento` = "LANÇADO"**, descartados antes de qualquer cálculo. Linha com status em branco entra. Depois, só fica a linha com `ID` (nem vazio nem `0`) e com área vendável maior que zero (regra de contagem de 08/12/2026): a que sai não aparece no mapa, na lista nem nos totais, inclusive no número de empreendimentos.
>
> Se uma coluna lida pelo script não for encontrada, ou se o VGV sair fora da ordem de grandeza esperada, o script para e **não grava** o `data.json`. Leia a mensagem (❌) antes de tentar de novo.
>
> **A planilha da área tem dados financeiros e não deve ser copiada para este repositório.** Informe o caminho dela ao script com `--planilha` (passo 4). O `.gitignore` recusa planilhas novas em `data/`.

---

## 1. Adicionar uma nova área

### 1.1 Planilha

1. Abra a planilha da área (aba `LANDBANK`).
2. Insira uma nova linha com os dados da área.
3. Preencha a coluna **ID** com o próximo código disponível no formato `MAPnnn`
   (ex.: se o último era `MAP136`, use `MAP137`).
4. Preencha as demais colunas conforme necessário (ver `referencia-colunas.md`).
5. Salve o arquivo.

### 1.2 Arquivo KML

1. Exporte o polígono da área a partir do Google Earth, QGIS ou outra ferramenta.
2. **Nomeie o arquivo** seguindo a regra abaixo:

---

## Regra de nomenclatura do KML

O sistema extrai o ID do **início do nome do arquivo**. O padrão esperado é:

```
MAP{número}_{qualquer coisa}.kml
```

**Exemplos válidos:**
```
MAP137.kml
MAP137_Fase1.kml
MAP137_Terreno Principal.kml
MAP137_etapa2.kml
```

**Exemplos inválidos (o sistema não conseguirá vincular):**
```
terreno_MAP137.kml        ← ID não está no início
137.kml                   ← falta o prefixo MAP
MAP 137.kml               ← espaço entre MAP e o número
```

> **Área com múltiplas etapas ou fases:** crie um arquivo KML separado para cada etapa, todos começando com o mesmo ID (ex.: `MAP137_Fase1.kml`, `MAP137_Fase2.kml`). O sistema une todos os polígonos automaticamente. Os dados financeiros e de unidades **não são duplicados** — vêm da linha da planilha, independente de quantos KMLs existam para o mesmo ID.

---

## 2. Editar uma área existente

### Alterar dados da planilha (nome, VGV, unidades, etc.)

1. Localize a linha pelo ID da área na planilha.
2. Edite os campos desejados.
3. **Não altere o ID**: ele é a chave que vincula a linha ao KML.
4. Salve e rode o script (passo 4).

### Alterar o polígono (KML)

1. Gere o novo KML com o mesmo nome do arquivo original (mesmo ID).
2. Substitua o arquivo na pasta `kml/`.
3. Rode o script (passo 4).

### Alterar o ID de uma área

Evite ao máximo. Se for necessário:

1. Renomeie o(s) arquivo(s) KML para o novo ID.
2. Atualize o ID na planilha para o mesmo valor.
3. Rode o script.

---

## 3. Remover uma área

- **Remover do mapa mas manter na planilha:** coloque `0` (ou deixe em branco)
  na coluna `[ON / OFF]`. A área continuará na planilha mas aparecerá como
  Inativa nos filtros.
- **Remover completamente:** delete a linha da planilha **e** mova/apague o
  KML correspondente da pasta `kml/`. Depois rode o script.

---

## 4. Rodar o script e publicar

Após qualquer alteração na planilha ou nos KMLs:

```powershell
# No terminal, a partir da pasta scripts/:
cd scripts
python -X utf8 gerar_data.py --planilha "C:\caminho\da\planilha_da_area.xlsx"
```

Os outros caminhos têm padrão: os KMLs vêm de `../data/kml` e o resultado vai para `../src/data.json`. Para conferir antes de gravar no repositório, gere numa pasta de fora:

```powershell
python -X utf8 gerar_data.py --planilha "C:\caminho\da\planilha_da_area.xlsx" --saida "C:\caminho\de\fora\data.json"
```

O script vai imprimir um resumo no terminal. Verifique se não há mensagens de erro (❌) ou avisos de ID sem vínculo (⚠️) inesperados. Confira também a linha "Filtro de status" (quantos registros foram mantidos e descartados) e a seção "SEM localização", quando aparecer: ela lista os registros que ficaram sem KML.

Os testes do script rodam com dados inventados, sem a planilha real:

```powershell
python -X utf8 -m unittest discover -s tests
```

### Publicar

> **Atenção: o `data.json` traz dados financeiros (VGV, custos e participação).** Commit e push na `main` publicam o site. Antes de publicar, confirme quem pode ver o repositório e o site e tenha a autorização de quem responde pelos dados. O histórico do Git guarda todas as versões já enviadas.

```powershell
git add src/data.json
git commit -m "atualização de dados"
git push
```

O site atualiza automaticamente após o push na `main`. Não use `git add .`: ele pode levar junto arquivos que não deveriam ser publicados.

---

## Resumo rápido

| Situação | O que fazer |
|---|---|
| Novo dado na planilha (sem KML ainda) | Adicionar linha + criar KML com nome `MAPnnn_...kml` + rodar script |
| Só mudou número/texto na planilha | Editar planilha + rodar script |
| Só mudou o polígono (KML) | Substituir arquivo KML + rodar script |
| Nova etapa de uma área existente | Criar `MAPnnn_Fase2.kml` na pasta `kml/` + rodar script |
| Desativar área no mapa | Colocar `0` na coluna `[ON / OFF]` + rodar script |
| Remover área completamente | Deletar linha da planilha + remover KML + rodar script |
