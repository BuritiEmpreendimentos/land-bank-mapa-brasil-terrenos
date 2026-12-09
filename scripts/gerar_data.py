#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════╗
║          GERADOR DE data.json — Land Bank Grupo Brasil           ║
║  Lê a planilha Excel + arquivos KML e gera o data.json do site.  ║
╚══════════════════════════════════════════════════════════════════╝

Uso, a partir da pasta scripts/:

    python -X utf8 gerar_data.py --planilha "<caminho da planilha da área>"

A planilha da área tem dados financeiros e NÃO deve ser copiada para este
repositório: passe o caminho dela com --planilha. Os demais caminhos têm
padrão (--kml e --saida). Detalhes em docs/guia-atualizacao.md.
"""

# ─────────────────────────────────────────────
#   ⚙️  CONFIGURAÇÃO — EDITE AQUI
# ─────────────────────────────────────────────

# Caminhos relativos à pasta scripts/, de onde o script é executado.
EXCEL_PATH  = "../data/areas_land_bank_com_id.xlsx"
EXCEL_SHEET = "LANDBANK"
KML_FOLDER  = "../data/kml"
OUTPUT_PATH = "../src/data.json"
COLUNA_ID   = "ID"
ID_REGEX    = r'^(MAP\d+)'

# Regra de entrada: entram todas as linhas, menos as de status excluído.
# Linha com status em branco entra. A comparação ignora maiúsculas, acentos
# e espaços sobrando ("Lançado ", "LANCADO" e "lançado" são o mesmo status).
COLUNA_STATUS    = ["Status Empreendimento", "Status"]
STATUS_EXCLUIDOS = ["LANÇADO"]

# Regra de contagem (reunião de 08/12/2026 com a área de novos negócios): depois
# do filtro de status, só fica a linha com ID válido (nem vazio nem 0) e com área
# vendável maior que zero. A área tira o ID do terreno sem informação completa,
# e a área vendável é a informação primordial do terreno. A linha que sai não
# aparece no mapa, na lista nem nos totais, inclusive no número de
# empreendimentos; o polígono de um ID sem nenhuma linha restante também não
# aparece. False desliga a exigência.
EXIGIR_ID            = True
EXIGIR_AREA_VENDAVEL = True

# Campo do data.json -> coluna da planilha. O valor pode ser um nome, uma lista
# de nomes aceitos (vale o primeiro que existir) ou None (campo fica vazio).
# A coluna é achada pelo nome, sem diferenciar maiúsculas nem espaços e quebras
# de linha. Se uma coluna listada aqui não existir na planilha, o script para
# sem gravar nada: é sinal de que o layout da planilha mudou.
COLUNAS = {
    "nome":                ["Nome da Gleba", "Nome"],
    "codigo":              None,  # "Código Modelo" saiu da planilha; o campo continua no contrato
    "regional":            "Regional",
    "cidade":              "Cidade",
    "uf":                  "UF",
    "empreendimento":      "Empreendimento",
    "tipo":                "Tipo",
    "year":                "Ano Lançamento",
    "on_off":              "[ON / OFF]",
    # A planilha de 07/12/2026 trouxe o nome com acento ("Área"); até 02/12 vinha sem.
    "area_total":          ["Área Vendável Total m2", "Area Vendável Total m2"],
    "total_unidades":      "Total de Unidades",
    # Para o mapa mostrar o VGL no lugar do VGV, troque estas duas linhas por
    # "Valor Geral de Lançamento (VGL)" e "VGL BTSA".
    "vgv_total":           "VGV Total (R$mm)",
    "vgv_bt":              "VGV Total (R$mm) BT",
    "custo_terreno":       "Valor de Compra da Área - Aquisição (R$mm)",
    "custo_construcao":    "Valor da Obra Total",
    "participacao_buriti": "% Participação BTSA",
    "data_lancamento":     "Data de Lançamento",
    # Campos novos: entram no data.json sem mudar os anteriores.
    "status":              ["Status Empreendimento", "Status"],
    "trimestre":           "Trimestre",
    "prioridade":          "Grau de Prioridade",
    "etapa_urbanismo":     "Projeto de Urbanismo Finalizado",
    "etapa_engenharia":    "Projetos de Engenharia Finalizados",
    "etapa_aprovacao":     "Empreendimento Aprovado",
    "etapa_registro":      "Possui Registro Cartório",
}

# A interface mostra os valores financeiros em R$ milhões. Na planilha os
# valores estão em reais, apesar do "(R$mm)" no nome das colunas: o fator
# converte ao gravar. Se a planilha passar a trazer milhões, use 1.
FATOR_FINANCEIRO   = 1e-6
CAMPOS_FINANCEIROS = ["vgv_total", "vgv_bt", "custo_terreno", "custo_construcao"]

# Trava contra erro de unidade: depois da conversão, a mediana do VGV por
# linha (em R$ milhões) precisa cair nesta faixa. Fora dela, o script para
# sem gravar nada. None desliga a conferência.
FAIXA_VGV_MEDIANO = (0.05, 50000)

# Quantas linhas vazias seguidas indicam o fim dos dados. A planilha tem
# abas formatadas até o fim da grade; sem isso a leitura não termina.
MAX_LINHAS_VAZIAS = 200
MAX_COLUNAS       = 200  # a planilha tem 46; coluna além deste limite não é lida

CORES = {
    "NORTE":           "#c0392b",
    "NORDESTE I":      "#d35400",
    "NORDESTE II":     "#e67e22",
    "CENTRO OESTE":    "#27ae60",
    "CENTRO OESTE II": "#16a085",
    "CENTRO-OESTE":    "#27ae60",
    "CENTRO-OESTE II": "#16a085",
    "SUDESTE":         "#2980b9",
    "SUL":             "#8e44ad",
    "TOCANTINS":       "#0e6655",
    "OESTE":           "#c2185b",
    "None":            "#7f8c8d",
}

import os, re, sys, json, math, argparse, statistics, unicodedata
from pathlib import Path
from datetime import datetime, date


class ErroDeGeracao(Exception):
    """Problema que impede gerar o data.json com segurança. Nada é gravado."""


def normalizar(texto):
    if not texto:
        return ""
    texto = str(texto).strip().upper()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r'\.KML$', '', texto)
    texto = Path(texto).name
    return texto


def extrair_id(texto, regex=ID_REGEX):
    if not texto:
        return None
    m = re.match(regex, str(texto).strip(), re.IGNORECASE)
    return m.group(1).upper() if m else None


def normalizar_coluna(nome):
    """Nome de coluna para comparação: ignora maiúsculas, espaços sobrando e quebras de linha."""
    return re.sub(r"\s+", " ", str(nome or "")).strip().lower()


def normalizar_rotulo(valor):
    """Rótulo para comparação: maiúsculo, sem acento e sem espaço sobrando."""
    texto = re.sub(r"\s+", " ", str(valor or "")).strip().upper()
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in texto if not unicodedata.combining(c))


def achar_coluna(cabecalho, nomes):
    """Devolve o nome real, no cabeçalho, da primeira coluna de `nomes` que existir (ou None)."""
    if nomes is None:
        return None
    if isinstance(nomes, str):
        nomes = [nomes]
    reais = {}
    for col in cabecalho:
        if col:
            reais.setdefault(normalizar_coluna(col), col)
    for nome in nomes:
        real = reais.get(normalizar_coluna(nome))
        if real:
            return real
    return None


def resolver_colunas(cabecalho, colunas=None):
    """Monta o mapa campo -> nome real da coluna na planilha.

    Coluna configurada em COLUNAS e ausente na planilha interrompe a geração:
    é melhor parar do que publicar um campo vazio sem ninguém perceber.
    """
    colunas = COLUNAS if colunas is None else colunas
    mapa, ausentes = {}, []
    for campo, nomes in colunas.items():
        real = achar_coluna(cabecalho, nomes)
        mapa[campo] = real
        if nomes is not None and real is None:
            ausentes.append((campo, nomes))
    if ausentes:
        detalhe = "\n".join(f"     • {campo}: {nomes}" for campo, nomes in ausentes)
        raise ErroDeGeracao(
            "Coluna(s) da configuração não encontrada(s) na planilha (o layout mudou?):\n" + detalhe)
    return mapa


def filtrar_por_status(registros, cabecalho, col_id=COLUNA_ID, col_status=None, status_excluidos=None):
    """Descarta os registros cujo status esteja em `status_excluidos` (ex.: 'LANÇADO').

    Todo o resto entra, inclusive status em branco. Retorna também a contagem de
    descartados por ID, para diferenciar no relatório um KML "sem vínculo real" de
    um KML cujo registro existe mas foi descartado pelo status.
    """
    col_status       = COLUNA_STATUS if col_status is None else col_status
    status_excluidos = STATUS_EXCLUIDOS if status_excluidos is None else status_excluidos
    col_real    = achar_coluna(cabecalho, col_status)
    col_id_real = achar_coluna(cabecalho, col_id)
    if not col_real:
        raise ErroDeGeracao(
            f"Coluna de status {col_status} não encontrada na planilha. "
            "Sem ela, áreas já lançadas entrariam no mapa.")

    excluidos = {normalizar_rotulo(s) for s in status_excluidos}
    incluidos, descartados, contagem_descartados_por_id = [], 0, {}
    for reg in registros:
        if normalizar_rotulo(reg.get(col_real)) in excluidos:
            descartados += 1
            if col_id_real:
                id_val = str(reg.get(col_id_real, "") or "").strip().upper()
                if id_val:
                    contagem_descartados_por_id[id_val] = contagem_descartados_por_id.get(id_val, 0) + 1
        else:
            incluidos.append(reg)

    print(f"  🚦 Filtro de status (fora: {status_excluidos}): {len(incluidos)} mantidos, {descartados} descartados")
    return incluidos, descartados, contagem_descartados_por_id


def id_da_linha(reg, col_id_real):
    """ID normalizado da linha. Vazio, None e zero (número ou texto) viram ''."""
    id_val = str(reg.get(col_id_real, "") or "").strip().upper()
    return "" if id_val in ("0", "0.0") else id_val


def area_valida(valor):
    """Área vendável utilizável: número maior que zero (texto numérico também vale)."""
    if valor is None or isinstance(valor, bool):
        return False
    if isinstance(valor, (int, float)):
        return not (isinstance(valor, float) and math.isnan(valor)) and valor > 0
    try:
        return float(str(valor).strip().replace(",", ".")) > 0
    except ValueError:
        return False


def filtrar_sem_id_ou_area(registros, col_id_real, col_area_real, exigir_id=None, exigir_area=None):
    """Aplica a regra de contagem de 08/12/2026, depois do filtro de status.

    Tira a linha sem ID (vazio ou 0) e a linha com ID e sem área vendável. Devolve as
    linhas mantidas, quantas saíram por falta de ID e as que saíram por falta de área,
    contadas por ID (para o polígono de um ID que ficou sem linha não aparecer como
    área "sem dados").
    """
    exigir_id   = EXIGIR_ID if exigir_id is None else exigir_id
    exigir_area = EXIGIR_AREA_VENDAVEL if exigir_area is None else exigir_area
    mantidos, sem_id, sem_area_por_id = [], 0, {}
    for reg in registros:
        id_val = id_da_linha(reg, col_id_real)
        if exigir_id and not id_val:
            sem_id += 1
        elif exigir_area and col_area_real and not area_valida(reg.get(col_area_real)):
            chave = id_val or "sem ID"
            sem_area_por_id[chave] = sem_area_por_id.get(chave, 0) + 1
        else:
            mantidos.append(reg)

    sem_area = sum(sem_area_por_id.values())
    print(f"  🧹 Regra de contagem (ID e área vendável): {len(mantidos)} mantidos, "
          f"{sem_id} sem ID, {sem_area} sem área vendável")
    if sem_area_por_id:
        print(f"     sem área vendável: {', '.join(sorted(sem_area_por_id))}")
    return mantidos, sem_id, sem_area_por_id


def celula_em_branco(valor):
    """None ou texto só com espaços: célula assim não faz a linha contar como dado."""
    return valor is None or (isinstance(valor, str) and not valor.strip())


def ler_excel(path, sheet=None):
    try:
        import openpyxl
    except ImportError:
        raise ImportError("Execute: pip install openpyxl")
    # Leitura em fluxo (read_only): a planilha tem abas formatadas até o fim da
    # grade, e a leitura completa do arquivo não termina em tempo razoável.
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    try:
        if sheet and sheet not in wb.sheetnames:
            raise ErroDeGeracao(f"Aba '{sheet}' não existe na planilha. Abas: {wb.sheetnames}")
        ws = wb[sheet] if sheet else wb.active

        # Detecta automaticamente a linha de cabeçalho: primeira linha cuja
        # primeira célula não-nula seja exatamente 'ID' (case-insensitive).
        # Linhas de título acima dela (ex.: "Empreendimentos", contadores) são ignoradas.
        cabecalho, registros, vazias = None, [], 0
        for linha in ws.iter_rows(max_col=MAX_COLUNAS, values_only=True):
            util = linha if cabecalho is None else linha[:len(cabecalho)]
            # Célula só com espaços conta como vazia. Sem isso, um espaço esquecido
            # abaixo dos dados vira um registro sem ID, que passa na regra de entrada
            # e soma 1 na contagem de empreendimentos (visto na cópia de 30/11/2026).
            if all(celula_em_branco(v) for v in util):
                vazias += 1
                if vazias >= MAX_LINHAS_VAZIAS:
                    break  # fim dos dados
                continue
            vazias = 0
            if cabecalho is None:
                first = next((str(v).strip() for v in linha if v is not None), "")
                if first.upper() == "ID":
                    cabecalho = [str(c).strip() if c is not None else "" for c in linha]
                    while cabecalho and cabecalho[-1] == "":
                        cabecalho.pop()
                continue
            registro = {}
            for i, col in enumerate(cabecalho):
                registro[col] = linha[i] if i < len(linha) else None
            registros.append(registro)
    finally:
        wb.close()

    if cabecalho is None:
        raise ErroDeGeracao(
            f"Cabeçalho não encontrado na aba '{sheet}': nenhuma linha começa com '{COLUNA_ID}'.")
    print(f"  ✅ Excel: {len(registros)} linhas lidas — colunas: {cabecalho}")
    return registros, cabecalho


def extrair_coordenadas_kml(caminho_kml):
    try:
        from lxml import etree
    except ImportError:
        raise ImportError("Execute: pip install lxml")
    try:
        tree = etree.parse(caminho_kml)
    except Exception as e:
        print(f"  ⚠️  Erro ao parsear {caminho_kml}: {e}")
        return None, [], None
    root = tree.getroot()
    for elem in root.iter():
        if elem.tag.startswith("{"):
            elem.tag = elem.tag.split("}", 1)[1]
    nome_kml = None
    doc = root.find(".//Document")
    if doc is not None:
        tag = doc.find("name")
        if tag is not None and tag.text and tag.text.strip():
            nome_kml = tag.text.strip()
    if not nome_kml:
        pm = root.find(".//Placemark")
        if pm is not None:
            tag = pm.find("name")
            if tag is not None and tag.text and tag.text.strip():
                nome_kml = tag.text.strip()
    if not nome_kml:
        tag = root.find(".//name")
        if tag is not None and tag.text and tag.text.strip():
            nome_kml = tag.text.strip()
    poligonos  = []
    todos_lats = []
    todos_lngs = []
    for polygon in root.iter("Polygon"):
        for coords_tag in polygon.iter("coordinates"):
            texto = coords_tag.text
            if not texto:
                continue
            pontos = []
            for token in texto.strip().split():
                partes = token.split(",")
                if len(partes) >= 2:
                    try:
                        lng = float(partes[0])
                        lat = float(partes[1])
                        pontos.append([lat, lng])
                        todos_lats.append(lat)
                        todos_lngs.append(lng)
                    except ValueError:
                        pass
            if pontos:
                poligonos.append(pontos)
    if not poligonos:
        for ls in root.iter("LineString"):
            for coords_tag in ls.iter("coordinates"):
                texto = coords_tag.text
                if not texto:
                    continue
                pontos = []
                for token in texto.strip().split():
                    partes = token.split(",")
                    if len(partes) >= 2:
                        try:
                            lng = float(partes[0])
                            lat = float(partes[1])
                            pontos.append([lat, lng])
                            todos_lats.append(lat)
                            todos_lngs.append(lng)
                        except ValueError:
                            pass
                if pontos:
                    poligonos.append(pontos)
    centroide = None
    if todos_lats and todos_lngs:
        centroide = [sum(todos_lats)/len(todos_lats), sum(todos_lngs)/len(todos_lngs)]
    return nome_kml, poligonos, centroide


def serializar_valor(v):
    if isinstance(v, (datetime, date)):
        return str(v)
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, str):
        # Rótulo com espaço sobrando ("SUL ") vira o rótulo limpo; texto vazio vira None.
        return v.strip() or None
    return v


def aplicar_fator(valor, fator=None):
    """Converte um valor financeiro da planilha para a unidade da interface (R$ milhões)."""
    fator = FATOR_FINANCEIRO if fator is None else fator
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or fator == 1:
        return valor
    return round(valor * fator, 6)


def conferir_escala(valores, faixa):
    """Interrompe a geração se o VGV estiver fora da ordem de grandeza esperada.

    `valores` são os VGVs por linha, já convertidos (R$ milhões). Protege contra
    o erro de unidade: reais lidos como milhões, ou milhões divididos de novo.
    """
    positivos = [v for v in valores
                 if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0]
    if not positivos:
        return None
    mediana = statistics.median(positivos)
    minimo, maximo = faixa
    if not (minimo <= mediana <= maximo):
        raise ErroDeGeracao(
            f"VGV fora da ordem de grandeza esperada: a mediana por linha deu {mediana:,.6f} "
            f"(R$ milhões), fora da faixa de {minimo} a {maximo}. "
            "Confira FATOR_FINANCEIRO e a unidade dos valores na planilha.")
    return mediana


def construir_e(reg, mapa_colunas=None):
    """Monta o bloco `e` do item. `mapa_colunas` vem de resolver_colunas()."""
    if mapa_colunas is None:
        mapa_colunas = resolver_colunas(list(reg.keys()))
    e = {}
    for campo_sistema in COLUNAS:
        col_real = mapa_colunas.get(campo_sistema)
        valor = serializar_valor(reg.get(col_real)) if col_real else None
        if campo_sistema in CAMPOS_FINANCEIROS:
            valor = aplicar_fator(valor)
        e[campo_sistema] = valor
    return e


def gerar(excel_path=None, excel_sheet=None, kml_folder=None, output_path=None):
    """Lê a planilha e os KMLs e grava o data.json. Devolve o conteúdo gravado.

    Levanta ErroDeGeracao, sem gravar nada, quando a entrada não permite gerar
    com segurança (arquivo, aba ou coluna ausente; VGV fora da ordem de grandeza).
    """
    excel_path  = EXCEL_PATH  if excel_path  is None else excel_path
    excel_sheet = EXCEL_SHEET if excel_sheet is None else excel_sheet
    kml_folder  = KML_FOLDER  if kml_folder  is None else kml_folder
    output_path = OUTPUT_PATH if output_path is None else output_path

    print("\n" + "═"*60)
    print("  🗺️  GERADOR data.json — Land Bank Grupo Brasil")
    print("═"*60)

    print(f"\n📊 Lendo planilha: {excel_path}")
    if not os.path.exists(excel_path):
        raise ErroDeGeracao(f"Arquivo não encontrado: {excel_path}")

    registros_excel, cabecalho_excel = ler_excel(excel_path, excel_sheet)

    col_id_real = achar_coluna(cabecalho_excel, COLUNA_ID)
    if not col_id_real:
        raise ErroDeGeracao(
            f"Coluna de ID '{COLUNA_ID}' não encontrada no Excel. Colunas disponíveis: {cabecalho_excel}")
    mapa_colunas = resolver_colunas(cabecalho_excel)

    # Descarta os registros de status excluído (ex.: "LANÇADO"); todo o resto entra.
    registros_excel, situacao_descartados, descartados_por_id = \
        filtrar_por_status(registros_excel, cabecalho_excel)

    # Regra de contagem (08/12/2026): sai a linha sem ID e a com ID e sem área vendável.
    # As sem área entram na contagem por ID, para o polígono do ID que ficou sem
    # nenhuma linha não aparecer, como já acontece com o "LANÇADO".
    registros_excel, sem_id, sem_area_por_id = filtrar_sem_id_ou_area(
        registros_excel, col_id_real, mapa_colunas.get("area_total"))
    for id_val, n in sem_area_por_id.items():
        descartados_por_id[id_val] = descartados_por_id.get(id_val, 0) + n

    indice_excel = {}

    for reg in registros_excel:
        id_val = id_da_linha(reg, col_id_real)
        if id_val:
            indice_excel.setdefault(id_val, []).append(reg)

    ids_duplicados = {k: v for k, v in indice_excel.items() if len(v) > 1}
    print(f"  ✅ {len(indice_excel)} IDs únicos no índice")

    if ids_duplicados:
        print(f"  ℹ️  {len(ids_duplicados)} ID(s) com múltiplos registros (correto — um KML, várias linhas):")
        for id_k in sorted(set(ids_duplicados.keys())):
            print(f"     • {id_k}: {len(ids_duplicados[id_k])} registros")

    print(f"\n📁 Buscando KMLs em: {kml_folder}")
    if not os.path.exists(kml_folder):
        raise ErroDeGeracao(f"Pasta não encontrada: {kml_folder}")

    arquivos_kml = list(Path(kml_folder).rglob("*.kml")) + list(Path(kml_folder).rglob("*.KML"))
    arquivos_kml = sorted(set(arquivos_kml))
    print(f"  ✅ {len(arquivos_kml)} arquivos KML encontrados")

    print(f"\n🔗 Vinculando KMLs com a planilha...")
    print(f"   Chave: prefixo '{ID_REGEX}' do nome do arquivo KML → coluna '{COLUNA_ID}' do Excel\n")

    items               = []
    kml_vinculados      = 0
    kml_sem_vinculo     = 0
    kml_sem_poligono    = 0
    kml_sem_id          = 0
    nao_vinculados      = []
    ids_kml_processados = set()

    # ── Passo 1: agrupar todos os polígonos por ID ─────────────────
    # Cada MAP### pode ter vários arquivos KML (etapas, fases, etc.).
    # Todos os polígonos do mesmo ID são fundidos num único conjunto,
    # evitando que o VGV/unidades de cada linha Excel seja multiplicado
    # pelo número de arquivos KML do mesmo ID.
    kml_por_id = {}  # id_kml → { 'nome': str, 'poligonos': [] }

    for kml_path in arquivos_kml:
        nome_arquivo                       = kml_path.stem
        nome_kml_tag, poligonos, _centroide = extrair_coordenadas_kml(str(kml_path))

        if not poligonos:
            kml_sem_poligono += 1

        nome_display = nome_kml_tag or nome_arquivo

        id_kml = extrair_id(nome_arquivo)
        if not id_kml and nome_kml_tag:
            id_kml = extrair_id(nome_kml_tag)
        if not id_kml:
            kml_sem_id += 1

        if id_kml not in kml_por_id:
            kml_por_id[id_kml] = {'nome': nome_display, 'poligonos': []}

        kml_por_id[id_kml]['poligonos'].extend(poligonos)

    # ── Passo 2: criar itens — 1 item por linha do Excel ──────────
    # Para IDs com múltiplos KMLs: todos os polígonos ficam juntos
    # em cada item. O VGV/unidades de cada linha é contado apenas 1×.
    for id_kml, kml_info in kml_por_id.items():
        poligonos    = kml_info['poligonos']
        nome_display = kml_info['nome']

        # Centroide unificado de todos os polígonos deste ID
        todos_lats = [pt[0] for poly in poligonos for pt in poly]
        todos_lngs = [pt[1] for poly in poligonos for pt in poly]
        centroide  = (
            [sum(todos_lats) / len(todos_lats), sum(todos_lngs) / len(todos_lngs)]
            if todos_lats else None
        )

        registros_vinculados = indice_excel.get(id_kml, []) if id_kml else []

        if registros_vinculados:
            kml_vinculados += 1
            ids_kml_processados.add(id_kml)
            for reg in registros_vinculados:
                items.append({
                    "id": id_kml,
                    "n":  nome_display,
                    "p":  poligonos,
                    "c":  centroide,
                    "e":  construir_e(reg, mapa_colunas),
                })
        else:
            kml_sem_vinculo += 1
            nao_vinculados.append((nome_display, id_kml or "sem ID", f"ID={id_kml}"))
            # KML cujo registro na planilha foi descartado pelo status ('LANÇADO')
            # ou pela regra de contagem (sem área vendável) não aparece — não gera item.
            if id_kml not in descartados_por_id:
                items.append({
                    "id": id_kml,
                    "n":  nome_display,
                    "p":  poligonos,
                    "c":  centroide,
                    "e":  None,
                })

    # ── Registros do Excel sem nenhum KML correspondente ──────────
    sem_kml = 0
    if col_id_real:
        for id_val, regs in indice_excel.items():
            if id_val not in ids_kml_processados:
                for reg in regs:
                    items.append({
                        "id": id_val,
                        "n":  reg.get(col_id_real, id_val),
                        "p":  [],
                        "c":  None,
                        "e":  construir_e(reg, mapa_colunas),
                    })
                    sem_kml += 1

    sem_localizacao = []
    for item in items:
        if not item["p"] and not item["c"]:
            e = item["e"] or {}
            sem_localizacao.append({
                "id":       item.get("id") or "—",
                "nome":     e.get("nome") or item["n"] or "—",
                "cidade":   e.get("cidade") or "—",
                "regional": e.get("regional") or "—",
                "motivo":   "sem KML" if item["e"] else "KML sem geometria",
            })

    # ── Estatísticas — fonte única: planilha Excel ─────────────────
    on_map = sum(1 for i in items if i["p"])

    def _soma_excel(campo):
        """Soma os valores numéricos de um campo em todos os registros do Excel.

        Os campos financeiros saem na unidade da interface (FATOR_FINANCEIRO).
        """
        col = mapa_colunas.get(campo)
        if not col:
            return 0.0
        total = 0.0
        for reg in registros_excel:
            v = reg.get(col)
            if isinstance(v, (int, float)) and not (isinstance(v, float) and math.isnan(v)):
                total += v
        if campo in CAMPOS_FINANCEIROS:
            total *= FATOR_FINANCEIRO
        return total

    total_area     = _soma_excel("area_total")
    total_vgv      = _soma_excel("vgv_total")
    total_vgv_bt   = _soma_excel("vgv_bt")
    total_unidades = _soma_excel("total_unidades")

    col_on_off_real = mapa_colunas.get("on_off")
    total_ativo   = sum(1 for r in registros_excel
                        if col_on_off_real and r.get(col_on_off_real) == 1)
    total_inativo = len(registros_excel) - total_ativo

    # Trava de unidade: confere a ordem de grandeza do VGV antes de gravar.
    if FAIXA_VGV_MEDIANO is not None:
        conferir_escala([i["e"].get("vgv_total") for i in items if i["e"]], FAIXA_VGV_MEDIANO)

    stats = {
        "total":          len(items),
        "total_planilha": len(registros_excel),
        "total_ativo":    total_ativo,
        "total_inativo":  total_inativo,
        "total_units":    round(total_unidades, 0),
        "total_area":     round(total_area, 2),
        "total_vgv":      round(total_vgv, 2),
        "total_vgv_bt":   round(total_vgv_bt, 2),
    }

    regional_summary = {}
    for item in items:
        if item["e"] and item["e"].get("regional"):
            r = item["e"]["regional"]
            if r not in regional_summary:
                regional_summary[r] = {"count": 0, "units": 0, "vgv": 0}
            regional_summary[r]["count"] += 1
            regional_summary[r]["units"] += item["e"].get("total_unidades") or 0
            regional_summary[r]["vgv"]   += item["e"].get("vgv_total") or 0

    meses = ['janeiro','fevereiro','março','abril','maio','junho',
             'julho','agosto','setembro','outubro','novembro','dezembro']
    now = datetime.now()
    last_updated = f"Dados atualizados em {now.day} de {meses[now.month - 1]} de {now.year}"

    data = {
        "items":            items,
        "colors":           CORES,
        "stats":            stats,
        "regional_summary": regional_summary,
        "last_updated":     last_updated,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))

    print(f"{'═'*60}")
    print(f"  ✅ data.json gerado com sucesso!")
    print(f"{'═'*60}")
    print(f"  📦 Total de itens gerados:                {len(items)}")
    print(f"  📋 Total de registros na planilha:        {stats['total_planilha']} "
          f"(fora os de status excluído, os sem ID e os sem área vendável)")
    print(f"  🚦 Registros descartados pelo status:     {situacao_descartados}")
    print(f"  🧹 Sem ID / sem área vendável:            {sem_id} / {sum(sem_area_por_id.values())}")
    print(f"  🗺️  Com polígono KML:                      {on_map}")
    print(f"  📍 Sem localização:                       {len(sem_localizacao)}")
    print(f"  🔗 IDs KML vinculados à planilha:         {kml_vinculados}")
    print(f"  ❌ IDs KML sem vínculo na planilha:       {kml_sem_vinculo}")
    print(f"  📋 Registros só na planilha (sem KML):    {sem_kml}")
    print(f"  ⚠️  Arquivos KML sem geometria:            {kml_sem_poligono}")
    print(f"  🏷️  Arquivos KML sem ID reconhecível:      {kml_sem_id}")
    print(f"  💰 VGV Total:                          R$ {total_vgv:,.1f} mi")
    print(f"  🏘️  Total de unidades:                     {total_unidades:,.0f}")
    print(f"\n  📄 Arquivo gerado: {os.path.abspath(output_path)}")

    if sem_localizacao:
        print(f"\n  📍 {len(sem_localizacao)} registro(s) SEM localização (sem polígono nem centroide):")
        col_id_w     = max(len(r["id"])       for r in sem_localizacao)
        col_nome_w   = max(len(r["nome"])     for r in sem_localizacao)
        col_cidade_w = max(len(r["cidade"])   for r in sem_localizacao)
        col_reg_w    = max(len(r["regional"]) for r in sem_localizacao)
        header = (
            f"     {'ID':<{col_id_w}}  {'Nome':<{col_nome_w}}  "
            f"{'Cidade':<{col_cidade_w}}  {'Regional':<{col_reg_w}}  Motivo"
        )
        print(header)
        print("     " + "─" * (len(header) - 5))
        for r in sorted(sem_localizacao, key=lambda x: (x["regional"], x["id"])):
            print(
                f"     {r['id']:<{col_id_w}}  {r['nome']:<{col_nome_w}}  "
                f"{r['cidade']:<{col_cidade_w}}  {r['regional']:<{col_reg_w}}  {r['motivo']}"
            )

    if nao_vinculados:
        print(f"\n  ⚠️  {len(nao_vinculados)} ID(s) KML SEM vínculo na planilha:")
        for nome, id_encontrado, path in nao_vinculados:
            label = f"ID={id_encontrado}" if id_encontrado != "sem ID" else "sem ID reconhecível"
            print(f"     • [{label}] \"{nome}\"")

    print(f"\n{'═'*60}")
    print("  👉 Próximo passo: confira este relatório e o checklist de")
    print("     docs/guia-atualizacao.md. O data.json traz dados financeiros:")
    print("     commit e push na main publicam o site e exigem autorização.")
    print(f"{'═'*60}\n")

    return data


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Gera o data.json do Land Bank a partir da planilha e dos arquivos KML.")
    parser.add_argument("--planilha", default=EXCEL_PATH,  help=f"planilha de entrada (padrão: {EXCEL_PATH})")
    parser.add_argument("--aba",      default=EXCEL_SHEET, help=f"aba lida (padrão: {EXCEL_SHEET})")
    parser.add_argument("--kml",      default=KML_FOLDER,  help=f"pasta dos arquivos KML (padrão: {KML_FOLDER})")
    parser.add_argument("--saida",    default=OUTPUT_PATH, help=f"arquivo gerado (padrão: {OUTPUT_PATH})")
    args = parser.parse_args(argv)
    try:
        gerar(args.planilha, args.aba, args.kml, args.saida)
    except ErroDeGeracao as erro:
        print(f"\n  ❌ {erro}")
        print("     Nada foi gravado.\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())