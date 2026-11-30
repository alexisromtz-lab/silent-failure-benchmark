"""Banco de auto-falsación: cada regla del validador se rompe a propósito.

Un validador que no falla cuando se le inyecta el defecto no es un validador: es
una impresión bonita. Este módulo es el falsador del propio instrumento.
"""

from __future__ import annotations

from .dataset import rc_de, validar

_COMITE = "2327a4fd6e3892f62745fecff62daf026a3a722a"


def _medicion(**cambios):
    fila = {
        "sujeto": "ejemplo.mx",
        "instrumento": "web-surface-audit",
        "version": "0.1.3",
        "commit": _COMITE,
        "fecha": "2026-11-29",
        "tipo": "medicion",
        "universo": {"medidos": 4, "omitidos": {}},
        "hallazgos": {"FUGA_EMBUDO": 1, "DERIVA_OFERTA": 4, "VITRINA_INCOMPLETA": 1},
        "rc": 1,
        "recibo": "recibos/ejemplo.txt",
    }
    fila.update(cambios)
    return fila


def _denominador(**cambios):
    fila = {
        "sujeto": "free-claude-code",
        "instrumento": "fiber-ast-lint",
        "version": "0.7.0",
        "commit": "a3faa4ee0d88f8498f0b015fc8085f0ebd659977",
        "fecha": "2026-11-29",
        "tipo": "denominador",
        "universo": {"fuentes": 3890, "medidos": 295, "omitidos": 3589, "fallas": 6},
        "traga": 0.9226,
        "hallazgos": None,
        "rc": None,
        "recibo": "evidencia/oraculo.md",
    }
    fila.update(cambios)
    return fila


CASOS = (
    ("integro", {"filas": [_medicion(), _denominador()]}, 0, None),
    ("rc_que_no_cuadra", {"filas": [_medicion(rc=0)]}, 1, "RC_INCOHERENTE"),
    ("verde_vacio", {"filas": [_medicion(universo={"medidos": 0, "omitidos": {}}, hallazgos={}, rc=0)]}, 1, "RC_INCOHERENTE"),
    ("hallazgos_faltante", {"filas": [_medicion(hallazgos=None)]}, 2, "HALLAZGOS_FALTANTE"),
    (
        "campo_faltante",
        {"filas": [_medicion(recibo="")]},
        2,
        "CAMPO_FALTANTE",
    ),
    ("duplicado", {"filas": [_medicion(), _medicion()]}, 1, "DUPLICADO"),
    (
        "denominador_abierto",
        {"filas": [_denominador(universo={"fuentes": 3890, "medidos": 295, "omitidos": 3589, "fallas": 0})]},
        1,
        "DENOMINADOR_NO_CIERRA",
    ),
    ("traga_incoherente", {"filas": [_denominador(traga=0.5)]}, 1, "TRAGA_INCOHERENTE"),
    ("commit_no_hex", {"filas": [_medicion(commit="main")]}, 1, "COMMIT_NO_HEX"),
    ("sin_filas", {"filas": []}, 2, "SIN_FILAS"),
    ("hallazgos_espurio", {"filas": [_denominador(hallazgos={"X": 1})]}, 1, "HALLAZGOS_ESPURIO"),
    ("tipo_desconocido", {"filas": [_medicion(tipo="opinion")]}, 1, "TIPO_DESCONOCIDO"),
    (
        "adjudicacion_sin_causa",
        {"filas": [_medicion(adjudicacion={"veredicto": "NO_MEDIDO"})]},
        2,
        "ADJUDICACION_INVALIDA",
    ),
    (
        "adjudicacion_muda",
        {"filas": [_medicion(adjudicacion={"veredicto": "QUIZA", "causa": "x"})]},
        2,
        "ADJUDICACION_INVALIDA",
    ),
    (
        "adjudicacion_inflada",
        {"filas": [_medicion(adjudicacion={"veredicto": "MEDIDO", "causa": "x", "hallazgos_adjudicados": {"FUGA_EMBUDO": 9}})]},
        1,
        "ADJUDICACION_INFLADA",
    ),
    (
        "omitidos_rotos",
        {"filas": [_medicion(universo={"medidos": 4, "omitidos": {"BLOQUEADO_WAF": "una"}})]},
        1,
        "OMITIDOS_INCOHERENTES",
    ),
)


def correr():
    """Devuelve (rc, lineas). RC 0 sólo si las dieciséis trampas disparan su código."""
    lineas = []
    fallos = 0
    for nombre, doc, rc_esperado, codigo in CASOS:
        hallazgos = validar(doc)
        rc = rc_de(hallazgos)
        codigos = sorted({h.codigo for h in hallazgos})
        correcto = rc == rc_esperado and (codigo is None or codigo in codigos)
        if not correcto:
            fallos += 1
        lineas.append(
            "%-22s rc=%d esperado=%d %-4s %s"
            % (
                nombre,
                rc,
                rc_esperado,
                "ok" if correcto else "FALLA",
                ",".join(codigos) if codigos else "sin hallazgos",
            )
        )
    lineas.append("")
    lineas.append(
        "AUTO-FALSACION: %d/%d casos disparan su codigo (RC %d)"
        % (len(CASOS) - fallos, len(CASOS), 0 if fallos == 0 else 1)
    )
    return (0 if fallos == 0 else 1), lineas
