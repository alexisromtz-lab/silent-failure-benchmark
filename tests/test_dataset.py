"""Tests del validador: cada ley del dataset tiene su forma de romperse."""

from __future__ import annotations

import json
import pathlib

import pytest

from silent_failure_benchmark import autotest, dataset


def test_dataset_publicado_es_integro():
    doc, error = dataset.cargar()
    assert error is None, error
    hallazgos = dataset.validar(doc)
    assert [str(h) for h in hallazgos] == []
    assert dataset.rc_de(hallazgos) == 0


def test_autofalsacion_dispara_todos_los_codigos():
    rc, lineas = autotest.correr()
    assert rc == 0, "\n".join(lineas)
    assert len(autotest.CASOS) == 16


@pytest.mark.parametrize("nombre,doc,rc_esperado,codigo", autotest.CASOS)
def test_cada_trampa_dispara_su_codigo(nombre, doc, rc_esperado, codigo):
    hallazgos = dataset.validar(doc)
    assert dataset.rc_de(hallazgos) == rc_esperado
    if codigo is not None:
        assert codigo in {h.codigo for h in hallazgos}


def test_medidos_cero_no_puede_ser_verde():
    """El morfismo que el corpus prohibe: universo vacio publicado como sano."""
    assert dataset.rc_por_hallazgos(0, 0) == 2
    assert dataset.rc_por_hallazgos(0, 5) == 2


def test_rc_publicado_manda_sobre_la_suma_cuando_falta_un_dato():
    hallazgos = [
        dataset.Hallazgo("RC_INCOHERENTE", "a", "x"),
        dataset.Hallazgo("CAMPO_FALTANTE", "b", "y"),
    ]
    assert dataset.rc_de(hallazgos) == 2


def test_cargar_ruta_inexistente_devuelve_error_no_excepcion(tmp_path):
    doc, error = dataset.cargar(str(tmp_path / "no-existe.json"))
    assert doc is None and "no existe" in error


def test_resumen_suma_lo_que_la_tabla_publica():
    doc = {
        "filas": [
            {
                "sujeto": "a",
                "instrumento": "i",
                "version": "1",
                "tipo": "medicion",
                "universo": {"medidos": 2},
                "hallazgos": {"X": 1, "Y": 2},
                "rc": 1,
            },
            {
                "sujeto": "b",
                "instrumento": "i",
                "version": "1",
                "tipo": "medicion",
                "universo": {"medidos": 3},
                "hallazgos": {"X": 0},
                "rc": 0,
            },
        ]
    }
    agregado = dataset.resumen(doc)["i 1 · medicion"]
    assert agregado["medidos"] == 5
    assert agregado["hallazgos"] == 3
    assert agregado["rc"] == {1: 1, 0: 1}


def test_resumen_no_suma_poblaciones_que_nunca_coexisten():
    """Censo y denominador cuentan universos distintos: sumarlos fabrica un denominador."""
    doc = {
        "filas": [
            {
                "sujeto": "paquete",
                "instrumento": "i",
                "version": "1",
                "tipo": "medicion",
                "universo": {"medidos": 1176, "omitidos": {}},
                "hallazgos": {"X": 1},
                "rc": 0,
            },
            {
                "sujeto": "arbol",
                "instrumento": "i",
                "version": "1",
                "tipo": "denominador",
                "universo": {"fuentes": 4922, "medidos": 376, "omitidos": 4540, "fallas": 6},
                "hallazgos": None,
                "rc": None,
            },
        ]
    }
    agregados = dataset.resumen(doc)
    assert agregados["i 1 · medicion"]["medidos"] == 1176
    assert agregados["i 1 · denominador"]["medidos"] == 376
    assert agregados["i 1 · denominador"]["omitidos"] == 4540
    for nombre, fila in agregados.items():
        if "denominador" in nombre:
            fila = dict(fila)
            assert fila["medidos"] + fila["omitidos"] + fila["fallas"] == 4922


def test_resumen_no_publica_cero_cuando_no_hay_desglose_de_omitidos():
    """`omitidos: {}` no declara omision medida: es NO_MEDIDO, nunca un 0 sano."""
    doc = {
        "filas": [
            {
                "sujeto": "a",
                "instrumento": "i",
                "version": "1",
                "tipo": "medicion",
                "universo": {"medidos": 10, "omitidos": {}},
                "hallazgos": {"X": 0},
                "rc": 0,
            }
        ]
    }
    assert dataset.resumen(doc)["i 1 · medicion"]["omitidos"] is None
    doc["filas"][0]["universo"]["omitidos"] = 0
    assert dataset.resumen(doc)["i 1 · medicion"]["omitidos"] is None
    doc["filas"][0]["universo"]["omitidos"] = {"generado": 3}
    assert dataset.resumen(doc)["i 1 · medicion"]["omitidos"] == 3


def test_denominador_debe_cerrar_con_el_arbol():
    fila = dict(autotest._denominador())
    fila["universo"] = {"fuentes": 100, "medidos": 40, "omitidos": 50, "fallas": 0}
    fila["traga"] = 0.5
    codigos = {h.codigo for h in dataset.validar({"filas": [fila]})}
    assert "DENOMINADOR_NO_CIERRA" in codigos


def test_traga_se_recalcula_no_se_copia():
    fila = dict(autotest._denominador())
    fila["traga"] = 0.10
    codigos = {h.codigo for h in dataset.validar({"filas": [fila]})}
    assert codigos == {"TRAGA_INCOHERENTE"}


def test_tabla_md_publica_denominador_y_rc():
    from silent_failure_benchmark import tablas

    doc, _ = dataset.cargar()
    tabla = tablas.tabla_md(doc)
    assert "| sujeto | medidos | omitidos | hallazgos | RC | adjudicados | adjudicación |" in tabla
    assert "| sujeto | fuentes | medidos | omitidos | fallas | traga |" in tabla


def test_json_publicado_no_lleva_texto_humano(capsys):
    from silent_failure_benchmark import cli

    rc = cli.main(["--json"])
    salida = capsys.readouterr()
    assert rc == 0
    carga = json.loads(salida.out)
    assert carga["rc"] == 0
    assert carga["hallazgos"] == []


def test_publicado_se_reconstruye_desde_los_recibos(capsys):
    import construir_dataset

    rc = construir_dataset.main(["--check"])
    assert rc == 0, capsys.readouterr().out
    assert "REPRODUCIBLE" in capsys.readouterr().out


def test_adjudicacion_sin_causa_no_entra_al_dataset():
    import construir_dataset

    doc = construir_dataset.construir()
    for fila in doc["filas"]:
        adjudicacion = fila.get("adjudicacion")
        if adjudicacion is None:
            continue
        assert adjudicacion["causa"].strip(), fila["sujeto"]
        publicados = sum(fila["hallazgos"].values())
        adjudicados = sum(adjudicacion.get("hallazgos_adjudicados", {}).values())
        assert adjudicados <= publicados, fila["sujeto"]


def test_un_veredicto_no_medido_no_conserva_defectos():
    fila = {
        "sujeto": "https://ejemplo.mx/",
        "hallazgos": {"VITRINA_INCOMPLETA": 4},
        "adjudicacion": {
            "veredicto": "NO_MEDIDO",
            "causa": "el cuerpo entregado es la pagina del WAF",
            "hallazgos_adjudicados": {"VITRINA_INCOMPLETA": 4},
        },
    }
    codigos = [h.codigo for h in dataset._validar_adjudicados("ejemplo", fila)]
    assert codigos == ["ADJUDICACION_CONTRADICTORIA"], codigos

    fila["adjudicacion"]["hallazgos_adjudicados"] = {"VITRINA_INCOMPLETA": 0}
    assert dataset._validar_adjudicados("ejemplo", fila) == []


def _agregados(doc):
    filas = doc["filas"]
    web = [f for f in filas if f["instrumento"] == "web-surface-audit"]
    adj = [f for f in web if f.get("adjudicacion")]
    publicados = sum(sum(f["hallazgos"].values()) for f in adj)
    conservados = sum(sum(f["adjudicacion"]["hallazgos_adjudicados"].values()) for f in adj)
    den = [f for f in filas if f["tipo"] == "denominador"]
    return {
        "filas": len(filas),
        "web_filas": len(web),
        "web_publicados": sum(sum(f["hallazgos"].values()) for f in web),
        "adj_filas": len(adj),
        "adj_publicados": publicados,
        "adj_conservados": conservados,
        "adj_tasa": round(100.0 * conservados / publicados, 1),
        "fuentes": sum(f["universo"]["fuentes"] for f in den),
        "medidos": sum(f["universo"]["medidos"] for f in den),
        "omitidos": sum(f["universo"]["omitidos"] for f in den),
        "fallas": sum(f["universo"]["fallas"] for f in den),
    }


def test_cifras_del_readme_coinciden_con_el_dataset():
    raiz = pathlib.Path(__file__).resolve().parents[1]
    doc = json.loads((raiz / "src/silent_failure_benchmark/data/benchmark_2026.json").read_text(encoding="utf-8"))
    readme = (raiz / "README.md").read_text(encoding="utf-8")
    a = _agregados(doc)

    assert a["filas"] == 40, a
    assert a["web_filas"] == 24
    assert a["adj_filas"] == 14
    assert (a["adj_publicados"], a["adj_conservados"]) == (122, 50), a
    assert a["adj_tasa"] == 41.0
    assert (a["fuentes"], a["medidos"], a["omitidos"], a["fallas"]) == (4922, 376, 4540, 6), a
    assert round(100.0 * a["omitidos"] / a["fuentes"], 1) == 92.2

    assert f"**{a['web_publicados']} defects were published across {a['web_filas']} websites" in readme
    assert f"{a['adj_publicados']} had been published and {a['adj_conservados']} survived. {a['adj_tasa']} %" in readme
    assert "92.2 %" in readme
    assert "4 540" in readme


def test_readme_no_publica_la_suma_ilegitima_de_loci_y_descartes():
    raiz = pathlib.Path(__file__).resolve().parents[1]
    readme = (raiz / "README.md").read_text(encoding="utf-8")
    censo = json.loads((raiz / "recibos/fiber/censo_20261129.json").read_text(encoding="utf-8"))
    marcados = sum(f["candidates"] for f in censo["rows"])
    admitidos = sum(f["admitted"] for f in censo["rows"])
    loci = sum(f["column_loci"] for f in censo["rows"])

    assert (marcados, admitidos, loci) == (69, 14, 61)
    assert f"{marcados}\ncandidates were flagged, {admitidos} admitted" in readme.replace("**", ""), readme[1200:2600]
    ilegitimo = loci + (marcados - admitidos)
    assert f"{ilegitimo} candidates were flagged" not in readme, (
        "el README publica loci+descartes como poblacion marcada: dos contadores distintos sumados"
    )
