"""Render markdown del dataset. Sin dependencias: la tabla es el producto citable."""

from __future__ import annotations

from .dataset import total_omitidos


def _conteos(celda):
    if not isinstance(celda, dict) or not celda:
        return "—"
    if not any(celda.values()):
        return "0 medidos"
    return " · ".join("%s %d" % (clave, valor) for clave, valor in sorted(celda.items()) if valor)


def _omitidos(universo):
    omitidos = universo.get("omitidos")
    if isinstance(omitidos, dict):
        return ", ".join("%s %d" % (k, v) for k, v in sorted(omitidos.items()) if v) or "{}"
    return "—"


def tabla_md(doc):
    filas = doc.get("filas", [])
    grupos = {}
    for fila in filas:
        clave = "%s %s" % (fila.get("instrumento"), fila.get("version"))
        grupos.setdefault(clave, []).append(fila)

    lineas = []
    for clave in sorted(grupos):
        lineas.append("### %s" % clave)
        lineas.append("")
        medicion = [f for f in grupos[clave] if f.get("tipo") == "medicion"]
        denominador = [f for f in grupos[clave] if f.get("tipo") == "denominador"]

        if medicion:
            lineas.append("| sujeto | medidos | omitidos | hallazgos | RC | adjudicados | adjudicación |")
            lineas.append("|---|---:|---|---|---:|---:|---|")
            for fila in medicion:
                universo = fila.get("universo", {})
                adjudicacion = fila.get("adjudicacion") or {}
                adjudicados = adjudicacion.get("hallazgos_adjudicados")
                lineas.append(
                    "| `%s` | %d | %s | %s | %s | %s | %s |"
                    % (
                        fila.get("sujeto"),
                        int(universo.get("medidos", 0) or 0),
                        _omitidos(universo),
                        _conteos(fila.get("hallazgos")),
                        fila.get("rc"),
                        sum(adjudicados.values()) if isinstance(adjudicados, dict) else "—",
                        adjudicacion.get("causa") or "—",
                    )
                )
            lineas.append("")

        if denominador:
            lineas.append("| sujeto | fuentes | medidos | omitidos | fallas | traga |")
            lineas.append("|---|---:|---:|---:|---:|---:|")
            for fila in denominador:
                universo = fila.get("universo", {})
                lineas.append(
                    "| `%s` | %d | %d | %d | %d | %.1f %% |"
                    % (
                        fila.get("sujeto"),
                        int(universo.get("fuentes", 0) or 0),
                        int(universo.get("medidos", 0) or 0),
                        total_omitidos(universo),
                        int(universo.get("fallas", 0) or 0),
                        100.0 * float(fila.get("traga") or 0.0),
                    )
                )
            lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"
