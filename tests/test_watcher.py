import copy
from pathlib import Path

from watcher.diff import comparar
from watcher.scraper import ADJUDICADO, DISPONIBLE, parse_documentos, parse_pisos

HTML = (Path(__file__).parent / "fixtures" / "page.html").read_text(encoding="utf-8")
DISPONIBLES_FIXTURE = {"13", "17", "18", "25", "26", "27", "28", "29", "31", "35", "36", "37", "40"}


def _snapshot():
    return {
        "pisos": [p.to_dict() for p in parse_pisos(HTML)],
        "documentos": [d.__dict__ for d in parse_documentos(HTML)],
    }


def _set_estado(snap, ordre, estado):
    for p in snap["pisos"]:
        if p["ordre"] == ordre:
            p["estado"] = estado


def test_parsea_45_pisos_y_13_disponibles():
    pisos = parse_pisos(HTML)
    assert len(pisos) == 45
    assert {p.ordre for p in pisos if p.estado == DISPONIBLE} == DISPONIBLES_FIXTURE
    p13 = next(p for p in pisos if p.ordre == "13")
    assert (p13.escala, p13.planta, p13.porta, p13.dormitoris) == ("B", "PB", "1a", "2")
    assert p13.superficie == "66.41m2"
    assert p13.plano_url.endswith("PORTA 1.pdf")


def test_no_adjudicat_no_se_confunde_con_adjudicat():
    assert all(p.estado in (DISPONIBLE, ADJUDICADO) for p in parse_pisos(HTML))


def test_texto_manda_sobre_clase_css():
    html = HTML.replace('<td data-label="Ordre">13</td>', '<td data-label="Ordre">13</td>', 1)
    i = html.index('data-label="Ordre">13<')
    j = html.index("</tr>", i)
    html = html[:i] + html[i:j].replace("No Adjudicat", "Adjudicat") + html[j:]
    p13 = next(p for p in parse_pisos(html) if p.ordre == "13")
    assert p13.estado == ADJUDICADO


def test_documentos():
    docs = parse_documentos(HTML)
    assert len(docs) == 8
    assert any("QUADRE D'ADJUDICACI" in d.titulo for d in docs)


def test_primera_ejecucion():
    assert comparar(None, _snapshot()).primera_ejecucion


def test_sin_cambios():
    s = _snapshot()
    assert not comparar(s, copy.deepcopy(s)).hay_cambios


def test_detecta_adjudicacion_y_liberacion():
    ayer = _snapshot()
    hoy = copy.deepcopy(ayer)
    _set_estado(hoy, "13", ADJUDICADO)   # se adjudica
    _set_estado(hoy, "01", DISPONIBLE)   # renuncia
    c = comparar(ayer, hoy)
    assert [p["ordre"] for p in c.adjudicados_hoy] == ["13"]
    assert [p["ordre"] for p in c.liberados] == ["01"]


def test_piso_disponible_que_desaparece():
    ayer = _snapshot()
    hoy = copy.deepcopy(ayer)
    hoy["pisos"] = [p for p in hoy["pisos"] if p["ordre"] != "40"]
    assert [p["ordre"] for p in comparar(ayer, hoy).desaparecidos] == ["40"]


def test_documento_nuevo():
    ayer = _snapshot()
    hoy = copy.deepcopy(ayer)
    hoy["documentos"].append({"titulo": "09. NOU DOC", "url": "https://x/nou.pdf"})
    assert comparar(ayer, hoy).docs_nuevos[0]["titulo"] == "09. NOU DOC"


def test_orden_por_superficie_descendente():
    from watcher.notifier import por_superficie
    disp = [p for p in _snapshot()["pisos"] if p["estado"] == DISPONIBLE]
    orden = [p["ordre"] for p in por_superficie(disp)]
    assert orden[:3] == ["25", "28", "31"] and orden[-1] == "35"
