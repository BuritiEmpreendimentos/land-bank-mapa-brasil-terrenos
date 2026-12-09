"""Testes do gerar_data.py do Land Bank.

Só usam dados inventados: as planilhas são criadas em pasta temporária e nenhuma
linha vem da planilha real. Não precisam de banco nem do restante do backend.

Como rodar (na pasta scripts):

    python -X utf8 -m unittest discover -s tests -v

Precisa de openpyxl. O teste da leitura real de KML precisa de lxml e é pulado
quando a biblioteca não está instalada.
"""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import openpyxl
from openpyxl.styles import Font

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gerar_data  # noqa: E402

TEM_LXML = importlib.util.find_spec("lxml") is not None

CABECALHO = [
    "ID", "Nome da Gleba", "[ON / OFF]", "Status Empreendimento", "Regional", "Cidade", "UF",
    "Empreendimento", "Valor de Compra da Área - Aquisição (R$mm)", "Tipo",
    "Projeto de Urbanismo Finalizado", "Projetos de Engenharia Finalizados",
    "Empreendimento Aprovado", "Possui Registro Cartório", "Grau de Prioridade",
    "Ano Lançamento", "Trimestre", "Data de Lançamento", "% Participação BTSA",
    "Area Vendável Total m2", "Valor da Obra Total", "Total de Unidades",
    "VGV Total (R$mm)", "VGV Total (R$mm) BT",
]

PADRAO = {
    "ID": None,
    "Nome da Gleba": "Gleba Fictícia",
    "[ON / OFF]": 1,
    "Status Empreendimento": "EM PROJETO",
    "Regional": "SUL",
    "Cidade": "Cidade Inventada",
    "UF": "ZZ",
    "Empreendimento": "Empreendimento de Teste",
    "Valor de Compra da Área - Aquisição (R$mm)": 2_000_000,
    "Tipo": "LOTEAMENTO",
    "Projeto de Urbanismo Finalizado": "SIM",
    "Projetos de Engenharia Finalizados": "EM ANDAMENTO",
    "Empreendimento Aprovado": "NÃO",
    "Possui Registro Cartório": "NÃO",
    "Grau de Prioridade": 3,
    "Ano Lançamento": 2027,
    "Trimestre": "2T27",
    "Data de Lançamento": date(2027, 4, 1),
    "% Participação BTSA": 0.5,
    "Area Vendável Total m2": 100_000,
    "Valor da Obra Total": 8_000_000,
    "Total de Unidades": 400,
    "VGV Total (R$mm)": 40_000_000,
    "VGV Total (R$mm) BT": 20_000_000,
}


def linha(cabecalho=None, **campos):
    """Uma linha fictícia na ordem do cabeçalho. Use nomes de coluna como chave, via dict(**)."""
    cabecalho = CABECALHO if cabecalho is None else cabecalho
    valores = dict(PADRAO)
    valores.update(campos)
    return [valores.get(col) for col in cabecalho]


def L(id_, **outros):
    """Atalho: linha fictícia com ID e campos trocados pelo nome da coluna."""
    return linha(**{"ID": id_, **outros})


def criar_planilha(caminho, linhas, cabecalho=None, aba="LANDBANK", titulos=3):
    cabecalho = CABECALHO if cabecalho is None else cabecalho
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "RESUMO"
    ws.append(["Outra aba, que o gerador não lê"])
    ws = wb.create_sheet(aba)
    for i in range(titulos):
        ws.append(["Empreendimentos (título)"] if i == 0 else [])
    ws.append(cabecalho)
    for valores in linhas:
        ws.append(valores)
    wb.save(caminho)
    return ws.max_row


def calado(funcao, *args, **kwargs):
    """Executa sem imprimir o relatório no terminal."""
    with contextlib.redirect_stdout(io.StringIO()):
        return funcao(*args, **kwargs)


def kml_falso(caminho):
    """Substitui a leitura de KML: um quadrado por arquivo, sem depender de lxml."""
    base = float(sum(ord(c) for c in Path(caminho).stem) % 50)
    poligono = [[-10.0 - base, -50.0], [-10.0 - base, -49.0], [-11.0 - base, -49.0], [-11.0 - base, -50.0]]
    return None, [poligono], [-10.5 - base, -49.5]


class TestColunas(unittest.TestCase):
    def test_acha_ignorando_maiusculas_espacos_e_quebra_de_linha(self):
        cab = ["ID", "VGV Total\n(R$mm)", "  status   empreendimento "]
        self.assertEqual(gerar_data.achar_coluna(cab, "VGV Total (R$mm)"), "VGV Total\n(R$mm)")
        self.assertEqual(gerar_data.achar_coluna(cab, "Status Empreendimento"), "  status   empreendimento ")

    def test_lista_de_nomes_usa_o_primeiro_que_existir(self):
        self.assertEqual(gerar_data.achar_coluna(["ID", "Status"], ["Status Empreendimento", "Status"]), "Status")
        self.assertEqual(
            gerar_data.achar_coluna(["ID", "Status", "Status Empreendimento"], ["Status Empreendimento", "Status"]),
            "Status Empreendimento")

    def test_coluna_inexistente_devolve_none(self):
        self.assertIsNone(gerar_data.achar_coluna(["ID", "Cidade"], "Regional"))
        self.assertIsNone(gerar_data.achar_coluna(["ID", ""], None))

    def test_resolver_cobre_todos_os_campos_do_layout(self):
        mapa = gerar_data.resolver_colunas(CABECALHO)
        self.assertEqual(set(mapa), set(gerar_data.COLUNAS))
        self.assertIsNone(mapa["codigo"])  # campo sem coluna (None) não é exigido
        self.assertEqual(mapa["area_total"], "Area Vendável Total m2")
        self.assertEqual(mapa["status"], "Status Empreendimento")

    def test_aceita_a_coluna_da_area_com_e_sem_acento(self):
        # Em 07/12/2026 a planilha passou a trazer "Área Vendável Total m2", com acento.
        com_acento = ["Área Vendável Total m2" if c == "Area Vendável Total m2" else c for c in CABECALHO]
        self.assertEqual(gerar_data.resolver_colunas(com_acento)["area_total"], "Área Vendável Total m2")
        self.assertEqual(gerar_data.resolver_colunas(CABECALHO)["area_total"], "Area Vendável Total m2")

    def test_coluna_configurada_e_ausente_interrompe(self):
        sem_trimestre = [c for c in CABECALHO if c != "Trimestre"]
        with self.assertRaises(gerar_data.ErroDeGeracao) as ctx:
            gerar_data.resolver_colunas(sem_trimestre)
        self.assertIn("trimestre", str(ctx.exception))


class TestFiltroStatus(unittest.TestCase):
    CAB = ["ID", "Status Empreendimento"]

    def filtrar(self, status_por_id):
        registros = [{"ID": i, "Status Empreendimento": s} for i, s in status_por_id]
        return calado(gerar_data.filtrar_por_status, registros, self.CAB)

    def test_exclui_lancado_em_qualquer_grafia(self):
        entram, descartados, por_id = self.filtrar([
            ("MAP901", "LANÇADO"), ("MAP902", "Lançado "), ("MAP903", " lancado"), ("MAP904", "LANCADO"),
        ])
        self.assertEqual(entram, [])
        self.assertEqual(descartados, 4)
        self.assertEqual(set(por_id), {"MAP901", "MAP902", "MAP903", "MAP904"})

    def test_demais_status_e_status_em_branco_entram(self):
        entram, descartados, _ = self.filtrar([
            ("MAP901", "LANDBANK"), ("MAP902", "EM PROJETO"), ("MAP903", "RE-APROVAÇÃO"),
            ("MAP904", None), ("MAP905", "   "), ("MAP906", "A LANÇAR"),
        ])
        self.assertEqual(len(entram), 6)
        self.assertEqual(descartados, 0)

    def test_conta_descartados_por_id(self):
        _, _, por_id = self.filtrar([("MAP901", "LANÇADO"), ("MAP901", "LANÇADO"), ("MAP901", "EM PROJETO")])
        self.assertEqual(por_id, {"MAP901": 2})

    def test_aceita_o_nome_antigo_da_coluna(self):
        registros = [{"ID": "MAP901", "Status": "LANÇADO"}, {"ID": "MAP902", "Status": "PAUSADO"}]
        entram, descartados, _ = calado(gerar_data.filtrar_por_status, registros, ["ID", "Status"])
        self.assertEqual([r["ID"] for r in entram], ["MAP902"])
        self.assertEqual(descartados, 1)

    def test_sem_coluna_de_status_interrompe(self):
        with self.assertRaises(gerar_data.ErroDeGeracao):
            calado(gerar_data.filtrar_por_status, [{"ID": "MAP901"}], ["ID", "Cidade"])


class TestRegraDeContagem(unittest.TestCase):
    """Reunião de 08/12/2026: só conta a linha com ID e com área vendável."""

    COL_ID, COL_AREA = "ID", "Area Vendável Total m2"

    def filtrar(self, linhas, **kwargs):
        registros = [{self.COL_ID: i, self.COL_AREA: a} for i, a in linhas]
        return calado(gerar_data.filtrar_sem_id_ou_area, registros, self.COL_ID, self.COL_AREA, **kwargs)

    def test_id_vazio_ou_zero_nao_e_id(self):
        for valor in (None, "", "   ", 0, "0", " 0 "):
            self.assertEqual(gerar_data.id_da_linha({"ID": valor}, "ID"), "", repr(valor))
        self.assertEqual(gerar_data.id_da_linha({"ID": " map901 "}, "ID"), "MAP901")

    def test_area_valida_so_maior_que_zero(self):
        for valor in (100_000, 0.5, "1234", "12,5"):
            self.assertTrue(gerar_data.area_valida(valor), repr(valor))
        for valor in (None, 0, 0.0, -10, "", "  ", "a definir", float("nan"), True):
            self.assertFalse(gerar_data.area_valida(valor), repr(valor))

    def test_tira_sem_id_e_sem_area(self):
        mantidos, sem_id, sem_area = self.filtrar([
            ("MAP901", 100), (None, 100), ("0", 100), (0, None),
            ("MAP902", None), ("MAP903", 0), ("MAP903", 50),
        ])
        self.assertEqual([r["ID"] for r in mantidos], ["MAP901", "MAP903"])
        self.assertEqual(sem_id, 3)
        self.assertEqual(sem_area, {"MAP902": 1, "MAP903": 1})

    def test_exigencias_podem_ser_desligadas(self):
        linhas = [("MAP901", 100), (None, 100), ("MAP902", None)]
        mantidos, sem_id, sem_area = self.filtrar(linhas, exigir_id=False, exigir_area=False)
        self.assertEqual(len(mantidos), 3)
        self.assertEqual((sem_id, sem_area), (0, {}))


class TestLerExcel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.planilha = str(Path(self.tmp.name) / "ficticia.xlsx")

    def test_le_a_aba_pedida_e_acha_o_cabecalho_abaixo_dos_titulos(self):
        criar_planilha(self.planilha, [L("MAP901"), L("MAP902")])
        registros, cabecalho = calado(gerar_data.ler_excel, self.planilha, "LANDBANK")
        self.assertEqual(cabecalho, CABECALHO)
        self.assertEqual([r["ID"] for r in registros], ["MAP901", "MAP902"])
        self.assertEqual(registros[0]["Total de Unidades"], 400)

    def test_ignora_linhas_vazias_no_meio(self):
        criar_planilha(self.planilha, [L("MAP901"), [], [], L("MAP902")])
        registros, _ = calado(gerar_data.ler_excel, self.planilha, "LANDBANK")
        self.assertEqual([r["ID"] for r in registros], ["MAP901", "MAP902"])

    def test_linha_so_com_espacos_nao_vira_registro(self):
        # Um espaço esquecido numa célula, abaixo dos dados, não é linha da planilha.
        fantasma = [None] * len(CABECALHO)
        fantasma[3] = " "
        criar_planilha(self.planilha, [L("MAP901"), [], [], fantasma, L("MAP902")])
        registros, _ = calado(gerar_data.ler_excel, self.planilha, "LANDBANK")
        self.assertEqual([r["ID"] for r in registros], ["MAP901", "MAP902"])

    def test_para_depois_do_limite_de_linhas_vazias(self):
        vazias = [[] for _ in range(gerar_data.MAX_LINHAS_VAZIAS + 5)]
        criar_planilha(self.planilha, [L("MAP901")] + vazias + [L("MAP999")])
        registros, _ = calado(gerar_data.ler_excel, self.planilha, "LANDBANK")
        self.assertEqual([r["ID"] for r in registros], ["MAP901"])

    def test_aba_formatada_muito_alem_dos_dados(self):
        ultima = criar_planilha(self.planilha, [L("MAP901"), L("MAP902")])
        wb = openpyxl.load_workbook(self.planilha)
        ws = wb["LANDBANK"]
        for r in range(ultima + 1, ultima + 1500):
            ws.cell(row=r, column=1).font = Font(bold=True)  # célula formatada, sem valor
        ws.cell(row=20000, column=150).font = Font(bold=True)
        wb.save(self.planilha)
        registros, cabecalho = calado(gerar_data.ler_excel, self.planilha, "LANDBANK")
        self.assertEqual(cabecalho, CABECALHO)
        self.assertEqual([r["ID"] for r in registros], ["MAP901", "MAP902"])

    def test_aba_inexistente_interrompe(self):
        criar_planilha(self.planilha, [L("MAP901")], aba="AREAS")
        with self.assertRaises(gerar_data.ErroDeGeracao) as ctx:
            calado(gerar_data.ler_excel, self.planilha, "LANDBANK")
        self.assertIn("LANDBANK", str(ctx.exception))

    def test_sem_linha_de_cabecalho_interrompe(self):
        criar_planilha(self.planilha, [L("MAP901")], cabecalho=["Código"] + CABECALHO[1:])
        with self.assertRaises(gerar_data.ErroDeGeracao):
            calado(gerar_data.ler_excel, self.planilha, "LANDBANK")


class TestValores(unittest.TestCase):
    def test_serializar_limpa_texto_e_datas(self):
        self.assertEqual(gerar_data.serializar_valor("SUL "), "SUL")
        self.assertIsNone(gerar_data.serializar_valor("   "))
        self.assertIsNone(gerar_data.serializar_valor(float("nan")))
        self.assertEqual(gerar_data.serializar_valor(date(2027, 4, 1)), "2027-04-01")
        self.assertEqual(gerar_data.serializar_valor(7), 7)

    def test_fator_converte_reais_em_milhoes(self):
        self.assertEqual(gerar_data.aplicar_fator(12_500_000), 12.5)
        self.assertEqual(gerar_data.aplicar_fator(0), 0)
        self.assertIsNone(gerar_data.aplicar_fator(None))
        self.assertEqual(gerar_data.aplicar_fator("a definir"), "a definir")
        self.assertEqual(gerar_data.aplicar_fator(12.5, fator=1), 12.5)

    def test_construir_e_traz_campos_antigos_e_novos(self):
        reg = dict(zip(CABECALHO, L("MAP901", **{"Tipo": "LOTEAMENTO ", "Regional": " SUL"})))
        e = gerar_data.construir_e(reg, gerar_data.resolver_colunas(CABECALHO))
        self.assertEqual(set(e), set(gerar_data.COLUNAS))
        self.assertEqual(e["vgv_total"], 40.0)
        self.assertEqual(e["vgv_bt"], 20.0)
        self.assertEqual(e["custo_terreno"], 2.0)
        self.assertEqual(e["custo_construcao"], 8.0)
        self.assertEqual(e["area_total"], 100_000)   # área não é financeira: não converte
        self.assertEqual(e["participacao_buriti"], 0.5)
        self.assertEqual(e["tipo"], "LOTEAMENTO")
        self.assertEqual(e["regional"], "SUL")
        self.assertEqual(e["year"], 2027)
        self.assertEqual(e["status"], "EM PROJETO")
        self.assertEqual(e["trimestre"], "2T27")
        self.assertEqual(e["prioridade"], 3)
        self.assertEqual(e["etapa_engenharia"], "EM ANDAMENTO")
        self.assertIsNone(e["codigo"])

    def test_conferir_escala_aceita_milhoes(self):
        self.assertEqual(gerar_data.conferir_escala([10.0, 40.0, 250.0, None, 0], (0.05, 50000)), 40.0)
        self.assertIsNone(gerar_data.conferir_escala([None, 0], (0.05, 50000)))

    def test_conferir_escala_barra_reais_sem_conversao(self):
        with self.assertRaises(gerar_data.ErroDeGeracao):
            gerar_data.conferir_escala([10_000_000, 40_000_000], (0.05, 50000))

    def test_conferir_escala_barra_valor_dividido_duas_vezes(self):
        with self.assertRaises(gerar_data.ErroDeGeracao):
            gerar_data.conferir_escala([0.00001, 0.00004], (0.05, 50000))


class TestGerar(unittest.TestCase):
    """Ponta a ponta, com planilha fictícia e leitura de KML substituída."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        raiz = Path(self.tmp.name)
        self.planilha = str(raiz / "ficticia.xlsx")
        self.kml = raiz / "kml"
        self.kml.mkdir()
        self.saida = raiz / "data.json"
        remendo = mock.patch.object(gerar_data, "extrair_coordenadas_kml", side_effect=kml_falso)
        remendo.start()
        self.addCleanup(remendo.stop)

    def arquivos_kml(self, *nomes):
        for nome in nomes:
            (self.kml / nome).write_text("<kml/>", encoding="utf-8")

    def gerar(self):
        return calado(gerar_data.gerar, self.planilha, "LANDBANK", str(self.kml), str(self.saida))

    def montar_cenario(self):
        criar_planilha(self.planilha, [
            L("MAP901", **{"VGV Total (R$mm)": 40_000_000, "Regional": "CENTRO-OESTE II"}),
            L("MAP902", **{"VGV Total (R$mm)": 10_000_000, "Empreendimento": "Etapa 1"}),
            L("MAP902", **{"VGV Total (R$mm)": 30_000_000, "Empreendimento": "Etapa 2"}),
            L("MAP903", **{"VGV Total (R$mm)": 900_000_000, "Status Empreendimento": "Lançado "}),
            L("MAP904", **{"VGV Total (R$mm)": 20_000_000, "Status Empreendimento": "LANDBANK"}),
            L("MAP905", **{"VGV Total (R$mm)": 50_000_000, "Status Empreendimento": None}),
            L(None, **{"VGV Total (R$mm)": 60_000_000}),
        ])
        self.arquivos_kml("MAP901_area.kml", "MAP902_etapa1.kml", "MAP902_etapa2.kml",
                          "MAP903_area.kml", "MAP905.kml", "MAP906_sem_linha.kml")

    def test_itens_gerados(self):
        self.montar_cenario()
        data = self.gerar()
        por_id = {}
        for item in data["items"]:
            por_id.setdefault(item["id"], []).append(item)

        self.assertEqual(set(por_id), {"MAP901", "MAP902", "MAP904", "MAP905", "MAP906"})
        self.assertEqual(len(por_id["MAP901"]), 1)
        self.assertEqual(len(por_id["MAP902"]), 2)                    # uma por linha da planilha
        self.assertEqual(len(por_id["MAP902"][0]["p"]), 2)            # com os polígonos dos dois arquivos
        self.assertEqual(por_id["MAP904"][0]["p"], [])                # linha sem arquivo: sem localização
        self.assertIsNone(por_id["MAP904"][0]["c"])
        self.assertIsNone(por_id["MAP905"][0]["e"]["status"])         # status em branco entra
        self.assertIsNone(por_id["MAP906"][0]["e"])                   # arquivo sem linha: área sem dados
        self.assertNotIn("MAP903", por_id)                            # lançado não aparece, nem o polígono

    def test_valores_convertidos_e_totais(self):
        self.montar_cenario()
        data = self.gerar()
        e901 = next(i["e"] for i in data["items"] if i["id"] == "MAP901")
        self.assertEqual(e901["vgv_total"], 40.0)
        self.assertEqual(e901["status"], "EM PROJETO")
        self.assertIn("CENTRO-OESTE II", data["colors"])
        self.assertEqual(data["colors"][e901["regional"]], data["colors"]["CENTRO OESTE II"])
        # O lançado (900 milhões) e a linha sem ID (60 milhões) ficam fora da soma e da
        # contagem (regra de contagem de 08/12/2026; antes, a linha sem ID somava).
        self.assertEqual(data["stats"]["total_vgv"], 150.0)
        self.assertEqual(data["stats"]["total_planilha"], 5)
        self.assertEqual(data["stats"]["total"], len(data["items"]))

    def test_regra_de_contagem_id_e_area(self):
        # Reunião de 08/12/2026: só conta a linha com ID e com área vendável.
        criar_planilha(self.planilha, [
            L("MAP901"),
            L("MAP902", **{"Area Vendável Total m2": None, "[ON / OFF]": 0}),  # com polígono: some de tudo
            L("MAP903", **{"Area Vendável Total m2": 0}),                      # área zero, sem polígono
            L("MAP904"), L("MAP904", **{"Area Vendável Total m2": "  "}),      # ID misto: fica a linha boa
            L(None), L("0"), L(0, **{"[ON / OFF]": 0}),                        # sem ID: não conta
        ])
        self.arquivos_kml("MAP901.kml", "MAP902.kml", "MAP904.kml")
        data = self.gerar()
        self.assertEqual(sorted(i["id"] for i in data["items"]), ["MAP901", "MAP904"])
        self.assertEqual(len(next(i for i in data["items"] if i["id"] == "MAP904")["p"]), 1)
        self.assertEqual(data["stats"]["total_planilha"], 2)
        self.assertEqual(data["stats"]["total_ativo"], 2)
        self.assertEqual(data["stats"]["total_inativo"], 0)
        self.assertEqual(data["stats"]["total_vgv"], 80.0)
        self.assertEqual(data["stats"]["total"], 2)

    def test_arquivo_gravado_e_json_valido(self):
        self.montar_cenario()
        data = self.gerar()
        gravado = json.loads(self.saida.read_text(encoding="utf-8"))
        self.assertEqual(gravado["stats"], data["stats"])
        self.assertEqual(len(gravado["items"]), len(data["items"]))

    def test_coluna_ausente_nao_grava(self):
        sem_trimestre = [c for c in CABECALHO if c != "Trimestre"]
        criar_planilha(self.planilha, [linha(sem_trimestre, ID="MAP901")], cabecalho=sem_trimestre)
        self.arquivos_kml("MAP901.kml")
        with self.assertRaises(gerar_data.ErroDeGeracao):
            self.gerar()
        self.assertFalse(self.saida.exists())

    def test_planilha_ja_em_milhoes_nao_grava(self):
        criar_planilha(self.planilha, [L("MAP901", **{"VGV Total (R$mm)": 40.0}),
                                       L("MAP902", **{"VGV Total (R$mm)": 12.5})])
        self.arquivos_kml("MAP901.kml", "MAP902.kml")
        with self.assertRaises(gerar_data.ErroDeGeracao) as ctx:
            self.gerar()
        self.assertIn("FATOR_FINANCEIRO", str(ctx.exception))
        self.assertFalse(self.saida.exists())

    def test_reais_sem_conversao_nao_grava(self):
        criar_planilha(self.planilha, [L("MAP901"), L("MAP902")])
        self.arquivos_kml("MAP901.kml", "MAP902.kml")
        with mock.patch.object(gerar_data, "FATOR_FINANCEIRO", 1):
            with self.assertRaises(gerar_data.ErroDeGeracao):
                self.gerar()
        self.assertFalse(self.saida.exists())

    def test_main_devolve_1_e_nao_grava_quando_falta_a_planilha(self):
        codigo = calado(gerar_data.main, ["--planilha", str(Path(self.tmp.name) / "nao_existe.xlsx"),
                                          "--kml", str(self.kml), "--saida", str(self.saida)])
        self.assertEqual(codigo, 1)
        self.assertFalse(self.saida.exists())

    def test_main_devolve_0_quando_gera(self):
        self.montar_cenario()
        codigo = calado(gerar_data.main, ["--planilha", self.planilha, "--kml", str(self.kml),
                                          "--saida", str(self.saida)])
        self.assertEqual(codigo, 0)
        self.assertTrue(self.saida.exists())


@unittest.skipUnless(TEM_LXML, "lxml não instalado: leitura real de KML não testada")
class TestKmlReal(unittest.TestCase):
    def test_le_poligono_de_um_kml_minimo(self):
        kml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Area de teste</name>'
            '<Placemark><Polygon><outerBoundaryIs><LinearRing><coordinates>'
            '-50.0,-10.0,0 -49.0,-10.0,0 -49.0,-11.0,0 -50.0,-10.0,0'
            '</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark></Document></kml>'
        )
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "MAP901_teste.kml"
            caminho.write_text(kml, encoding="utf-8")
            nome, poligonos, centroide = gerar_data.extrair_coordenadas_kml(str(caminho))
        self.assertEqual(nome, "Area de teste")
        self.assertEqual(len(poligonos), 1)
        self.assertEqual(poligonos[0][0], [-10.0, -50.0])
        self.assertIsNotNone(centroide)


if __name__ == "__main__":
    unittest.main()
