"""CLI: verifica el dataset, publica la tabla o se falsifica a sí mismo."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__, autotest, dataset, tablas

RC_ARGUMENTOS = 20


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # pragma: no cover - ejercitado por main()
        self.print_usage(sys.stderr)
        print("silent-failure-benchmark: argumentos: %s" % message, file=sys.stderr)
        raise SystemExit(RC_ARGUMENTOS)


def _parser():
    p = _Parser(
        prog="silent-failure-benchmark",
        description="Benchmark de fallos silenciosos: valida que cada fila diga la verdad sobre su denominador.",
        epilog="RC 0 integro · RC 1 inconsistencia · RC 2 dato faltante (no es un cero) · RC 20 argumentos.",
    )
    p.add_argument("--ruta", metavar="JSON", help="dataset a validar (por defecto data/benchmark_2026.json)")
    p.add_argument("--tabla-md", action="store_true", help="publica la tabla markdown")
    p.add_argument("--verificar-integridad", action="store_true", help="valida las leyes de la fila (por defecto)")
    p.add_argument("--json", action="store_true", help="publica el veredicto como JSON en stdout")
    p.add_argument("--self-test", action="store_true", help="prueba offline: rompe cada regla a proposito")
    p.add_argument("--version", action="version", version="silent-failure-benchmark %s" % __version__)
    return p


def main(argv=None):
    args = _parser().parse_args(argv)

    if args.self_test:
        rc, lineas = autotest.correr()
        if args.json:
            print(json.dumps({"rc": rc, "casos": lineas}, ensure_ascii=False, indent=2))
        else:
            for linea in lineas:
                print(linea)
        return rc

    doc, error = dataset.cargar(args.ruta)
    if error:
        print("silent-failure-benchmark: %s" % error, file=sys.stderr)
        return 2

    hallazgos = dataset.validar(doc)
    rc = dataset.rc_de(hallazgos)
    agregados = dataset.resumen(doc)
    filas = doc.get("filas", [])

    if args.json:
        carga = {
            "schema": doc.get("schema"),
            "rc": rc,
            "filas": len(filas),
            "por_instrumento": agregados,
            "hallazgos": [{"codigo": h.codigo, "fila": h.fila, "detalle": h.detalle} for h in hallazgos],
        }
        print(json.dumps(carga, ensure_ascii=False, indent=2))
        destino = sys.stderr
    else:
        destino = sys.stdout

    print("DATASET %s filas=%d instrumentos=%d" % (doc.get("schema", "?"), len(filas), len(agregados)), file=destino)
    for clave in sorted(agregados):
        fila = agregados[clave]
        traga = (fila["omitidos"] + fila["fallas"]) / fila["medidos"] if fila["medidos"] else 0.0
        print(
            "  %-24s filas=%-3d medidos=%-6d omitidos=%-6d fallas=%-3d hallazgos=%-4d rc=%s"
            % (
                clave,
                fila["filas"],
                fila["medidos"],
                fila["omitidos"],
                fila["fallas"],
                fila["hallazgos"],
                dict(sorted(fila["rc"].items())),
            ),
            file=destino,
        )
    for h in hallazgos:
        print("  HALLAZGO %s" % h, file=destino)
    print(
        "INTEGRIDAD %s (RC %d) · %d filas verificadas"
        % ("OK" if rc == 0 else "ROTA", rc, len(filas)),
        file=destino,
    )

    if args.tabla_md:
        print(tablas.tabla_md(doc))
    return rc


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
