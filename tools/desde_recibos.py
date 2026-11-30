"""Genera filas `medicion` desde los recibos ya emitidos por el instrumento.

La regla del dataset es que ningún número se teclea: se lee del recibo. Este
script es la prueba de que así fue. No adivina: si un recibo no publica
`DENOMINADOR`, la fila sale con `medidos=0` y el RC que el recibo declare.

Uso:
    python tools/desde_recibos.py --dir recibos/ --instrumento web-surface-audit \
        --version 0.1.3 --commit <sha> --fecha 2026-11-29
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

_CLASES = ("FUGA_EMBUDO", "DERIVA_OFERTA", "VITRINA_INCOMPLETA")
_SUPERFICIE = re.compile(r"^SUPERFICIE (\S+) rc=(\d+)")
_MEDIDAS = re.compile(r"paginas_medidas=(\d+)")
_OMITIDAS = re.compile(r"paginas_omitidas=(\{[^}]*\})")
_CLASE = re.compile(r"^(%s) defectos=(\d+)$" % "|".join(_CLASES))


def _pares(texto):
    return {clave: int(valor) for clave, valor in re.findall(r"'([A-Z_]+)': (\d+)", texto)}


def leer(ruta):
    """Devuelve la fila medida que el recibo soporta, o None si no es un recibo."""
    sujeto = None
    rc = None
    medidos = 0
    omitidos = {}
    hallazgos = {}
    for linea in Path(ruta).read_text(encoding="utf-8").splitlines():
        match = _SUPERFICIE.match(linea)
        if match:
            sujeto, rc = match.group(1), int(match.group(2))
            continue
        if sujeto is None:
            continue
        if linea.startswith("DENOMINADOR"):
            medidas = _MEDIDAS.search(linea)
            if medidas:
                medidos = int(medidas.group(1))
            omitidas = _OMITIDAS.search(linea)
            if omitidas and omitidas.group(1) != "{}":
                omitidos = _pares(omitidas.group(1))
            continue
        clase = _CLASE.match(linea)
        if clase:
            hallazgos[clase.group(1)] = int(clase.group(2))
    if sujeto is None:
        return None
    return {"sujeto": sujeto, "rc": rc, "medidos": medidos, "omitidos": omitidos, "hallazgos": hallazgos}


def filas(directorios, instrumento, version, commit, fecha):
    salida = []
    for directorio in directorios:
        for ruta in sorted(Path(directorio).glob("*.txt")):
            leido = leer(ruta)
            if leido is None or leido["rc"] is None:
                continue
            salida.append(
                {
                    "sujeto": leido["sujeto"],
                    "instrumento": instrumento,
                    "version": version,
                    "commit": commit,
                    "fecha": fecha,
                    "tipo": "medicion",
                    "universo": {"medidos": leido["medidos"], "omitidos": leido["omitidos"]},
                    "hallazgos": leido["hallazgos"],
                    "rc": leido["rc"],
                    "recibo": str(ruta),
                }
            )
    return salida


def main(argumentos=None):
    parser = argparse.ArgumentParser(description="Filas de medición desde recibos")
    parser.add_argument("--dir", action="append", required=True)
    parser.add_argument("--instrumento", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--fecha", required=True)
    opciones = parser.parse_args(argumentos)
    print(
        json.dumps(
            filas(opciones.dir, opciones.instrumento, opciones.version, opciones.commit, opciones.fecha),
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
