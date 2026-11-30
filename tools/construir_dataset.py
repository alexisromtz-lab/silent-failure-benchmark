"""Construye `data/benchmark_2026.json` desde la evidencia. Ningún número se teclea.

Fuentes, las tres commiteadas en `recibos/`:
  1. `recibos/**/*.txt`      — salida literal de web-surface-audit (filas `medicion`).
  2. `recibos/fiber/censo_20261129.json` — censo de fiber-ast-lint (filas `medicion`).
  3. `recibos/fiber/denominadores.json`  — la tabla del oráculo (filas `denominador`).
  4. `tools/adjudicaciones.json` — el juicio humano, con causa obligatoria.

`--check` reconstruye en memoria y compara byte a byte con lo publicado: si el dataset
y su evidencia divergen, el RC es 1. Un dataset que no se puede reconstruir es una
transcripción, y una transcripción no se audita.

Uso:
    python tools/construir_dataset.py --check
    python tools/construir_dataset.py --escribir
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "tools"))

import desde_recibos  # noqa: E402  (hermano de este archivo, no un paquete)

PUBLICADO = RAIZ / "src" / "silent_failure_benchmark" / "data" / "benchmark_2026.json"
WEB = {
    "instrumento": "web-surface-audit",
    "version": "0.1.3",
    "commit": "2327a4fd6e3892f62745fecff62daf026a3a722a",
    "fecha": "2026-11-29",
}
FIBER = {
    "instrumento": "fiber-ast-lint",
    "version": "0.7.0",
    "commit": "a3faa4ee0d88f8498f0b015fc8085f0ebd659977",
    "fecha": "2026-11-29",
}


def _recibos_web(adjudicaciones):
    filas = []
    for ruta in sorted((RAIZ / "recibos").rglob("*.txt")):
        leido = desde_recibos.leer(ruta)
        if leido is None or leido["rc"] is None:
            continue
        fila = {
            "sujeto": leido["sujeto"],
            "instrumento": WEB["instrumento"],
            "version": WEB["version"],
            "commit": WEB["commit"],
            "fecha": WEB["fecha"],
            "tipo": "medicion",
            "universo": {"medidos": leido["medidos"], "omitidos": leido["omitidos"]},
            "hallazgos": leido["hallazgos"],
            "rc": leido["rc"],
            "recibo": str(ruta.relative_to(RAIZ)),
        }
        adjudicacion = adjudicaciones.get(leido["sujeto"])
        if adjudicacion is not None:
            fila["adjudicacion"] = adjudicacion
        filas.append(fila)
    return filas


def _censo_filas(adjudicaciones):
    censo = json.loads((RAIZ / "recibos" / "fiber" / "censo_20261129.json").read_text(encoding="utf-8"))
    filas = []
    for indice, fila in enumerate(censo["rows"]):
        sujeto = "%s %s (scope %s)" % (fila["package"], fila["version"], fila["scope"])
        registro = {
            "sujeto": sujeto,
            "instrumento": FIBER["instrumento"],
            "version": censo["instrument_version"],
            "commit": FIBER["commit"],
            "fecha": FIBER["fecha"],
            "tipo": "medicion",
            "universo": {"medidos": fila["files"], "omitidos": {}},
            "hallazgos": {
                "SELECCION_COLUMNA_BUCLE": fila["column_loci"],
                "CANDIDATO_DESCARTADO": fila["candidates"] - fila["admitted"],
            },
            "rc": fila["rc"],
            "recibo": "recibos/fiber/censo_20261129.json#rows[%d]" % indice,
        }
        adjudicacion = adjudicaciones.get(sujeto)
        if adjudicacion is not None:
            registro["adjudicacion"] = adjudicacion
        filas.append(registro)
    return filas


def _denominadores():
    fuente = json.loads((RAIZ / "recibos" / "fiber" / "denominadores.json").read_text(encoding="utf-8"))
    filas = []
    for fila in fuente["filas"]:
        universo = fila["universo"]
        filas.append(
            {
                "sujeto": fila["sujeto"],
                "instrumento": FIBER["instrumento"],
                "version": FIBER["version"],
                "commit": FIBER["commit"],
                "fecha": FIBER["fecha"],
                "tipo": "denominador",
                "universo": universo,
                "traga": round(universo["omitidos"] / universo["fuentes"], 4),
                "hallazgos": None,
                "rc": None,
                "recibo": fila["recibo"],
            }
        )
    return filas


def construir():
    adjudicaciones = json.loads((RAIZ / "tools" / "adjudicaciones.json").read_text(encoding="utf-8"))["por_sujeto"]
    filas = _recibos_web(adjudicaciones) + _censo_filas(adjudicaciones) + _denominadores()
    filas.sort(key=lambda f: (f["instrumento"], f["tipo"], f["sujeto"]))
    return {
        "schema": "benchmark/1",
        "titulo": "Silent failures in the wild: mediciones reproducibles de la flota Platino Labs",
        "generado_por": "tools/construir_dataset.py",
        "nota": "Cada fila cita el recibo del que sale. `hallazgos` es lo que el instrumento publico; `adjudicacion` es lo que el firmante juzga, con causa. Sin adjudicacion, la fila se publica tal como el recibo la dejo.",
        "filas": filas,
    }


def render(doc):
    return json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=False) + "\n"


def main(argumentos=None):
    parser = argparse.ArgumentParser(description="Construye el dataset desde la evidencia")
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--check", action="store_true", help="compara con lo publicado (RC 1 si diverge)")
    grupo.add_argument("--escribir", action="store_true", help="reescribe lo publicado")
    opciones = parser.parse_args(argumentos)

    texto = render(construir())
    if opciones.escribir:
        PUBLICADO.write_text(texto, encoding="utf-8")
        print("escrito: %s (%d B)" % (PUBLICADO.relative_to(RAIZ), len(texto.encode("utf-8"))))
        return 0

    if not PUBLICADO.is_file():
        print("NO_MEDIDO: no existe %s" % PUBLICADO.relative_to(RAIZ))
        return 2
    actual = PUBLICADO.read_text(encoding="utf-8")
    if actual != texto:
        print("DIVERGE: lo publicado no se reconstruye desde los recibos (--escribir lo regenera)")
        return 1
    print("REPRODUCIBLE: %d B reconstruidos bit a bit desde recibos/ + adjudicaciones.json" % len(texto.encode("utf-8")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
