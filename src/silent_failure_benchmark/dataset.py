"""Validador del dataset.

Dos leyes se aplican a las filas, y la segunda es la que casi nadie escribe:

1. `rc_por_hallazgos` — RC 2 si el universo medido es vacío, RC 1 si hay
   hallazgos, RC 0 sólo con universo medido y cero hallazgos, cerrado.
2. `denominador_cerrado` — `fuentes == medidos + omitidos + fallas`. Sin el
   tercer sumando la cuenta cuadra consigo misma y no con el árbol.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REQUERIDOS = (
    "sujeto",
    "instrumento",
    "version",
    "commit",
    "fecha",
    "tipo",
    "universo",
    "recibo",
)
TIPOS = ("medicion", "denominador")

# Lo que el instrumento publicó no es lo que el sujeto es. Cuando el juicio humano
# discrepa, la fila lleva las dos cosas: `rc` (publicado) y `adjudicacion` (humano).
VEREDICTOS = ("MEDIDO", "NO_MEDIDO")

# Un commit se publica como objeto de este ODB o no se publica.
_HEX = re.compile(r"\A[0-9a-f]{7,40}\Z")

# Códigos que declaran un dato ausente, no un cero: mandan sobre RC 1.
FALTANTES = frozenset({"SIN_FILAS", "CAMPO_FALTANTE", "HALLAZGOS_FALTANTE", "ADJUDICACION_INVALIDA"})


class Hallazgo:
    __slots__ = ("codigo", "fila", "detalle")

    def __init__(self, codigo, fila, detalle):
        self.codigo = codigo
        self.fila = fila
        self.detalle = detalle

    def __str__(self):
        return "%s [%s] %s" % (self.codigo, self.fila, self.detalle)


def rc_por_hallazgos(medidos, total):
    """Contrato único de la flota: el verde vacío no existe."""
    if medidos == 0:
        return 2
    return 1 if total > 0 else 0


def _presente(valor):
    if valor is None:
        return False
    if isinstance(valor, str):
        return valor.strip() != ""
    if isinstance(valor, (list, dict, tuple)):
        return len(valor) > 0
    return True


def _entero(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) and valor >= 0


def _omitidos_bien_formados(valor):
    """`omitidos` es el total declarado o el desglose por subclase. Nunca ambas cosas."""
    if isinstance(valor, dict):
        return all(isinstance(k, str) and k.strip() and _entero(v) for k, v in valor.items())
    return _entero(valor)


def total_omitidos(universo):
    """El agregado no puede depender de la forma de la fila: mapa o escalar suman igual."""
    omitidos = universo.get("omitidos", 0)
    if isinstance(omitidos, dict):
        return sum(v for v in omitidos.values() if _entero(v))
    return omitidos if _entero(omitidos) else 0


def _omitidos_declarados(universo):
    """Un `omitidos` vacio (`{}`, 0 o ausente) no declara desglose: no es un cero medido."""
    omitidos = universo.get("omitidos")
    if isinstance(omitidos, dict):
        return any(_entero(v) for v in omitidos.values())
    return _entero(omitidos) and omitidos > 0


def _validar_medicion(nombre, fila, universo):
    hallazgos = []
    if not _entero(universo.get("medidos")):
        hallazgos.append(Hallazgo("CAMPO_FALTANTE", nombre, "`universo.medidos` no es un entero >= 0"))
        return hallazgos

    if "omitidos" not in universo:
        hallazgos.append(
            Hallazgo("CAMPO_FALTANTE", nombre, "una fila sin `universo.omitidos` publica un medidos sin denominador")
        )
    elif not _omitidos_bien_formados(universo["omitidos"]):
        hallazgos.append(
            Hallazgo("OMITIDOS_INCOHERENTES", nombre, "`universo.omitidos` no es un entero ni un desglose de enteros")
        )

    conteos = fila.get("hallazgos")
    if not isinstance(conteos, dict):
        hallazgos.append(Hallazgo("HALLAZGOS_FALTANTE", nombre, "una fila `medicion` sin `hallazgos` no es un cero: es un hueco"))
        return hallazgos

    malos = [clave for clave, valor in conteos.items() if not _entero(valor)]
    if malos:
        hallazgos.append(Hallazgo("HALLAZGOS_INCOHERENTES", nombre, "conteo no entero en %s" % ", ".join(sorted(malos))))
        return hallazgos

    total = sum(conteos.values())
    esperado = rc_por_hallazgos(universo["medidos"], total)
    publicado = fila.get("rc")
    if publicado != esperado:
        hallazgos.append(
            Hallazgo(
                "RC_INCOHERENTE",
                nombre,
                "publica RC=%r con medidos=%d y %d hallazgos; la ley exige RC=%d"
                % (publicado, universo["medidos"], total, esperado),
            )
        )
    return hallazgos


def _validar_denominador(nombre, fila, universo):
    hallazgos = []
    requeridos = ("fuentes", "medidos", "omitidos", "fallas")
    faltan = [clave for clave in requeridos if not _entero(universo.get(clave))]
    if faltan:
        for clave in faltan:
            hallazgos.append(Hallazgo("CAMPO_FALTANTE", nombre, "`universo.%s` no es un entero >= 0" % clave))
        return hallazgos

    suma = universo["medidos"] + universo["omitidos"] + universo["fallas"]
    if universo["fuentes"] != suma:
        hallazgos.append(
            Hallazgo(
                "DENOMINADOR_NO_CIERRA",
                nombre,
                "fuentes=%d contra medidos+omitidos+fallas=%d"
                % (universo["fuentes"], suma),
            )
        )

    if universo["fuentes"]:
        traga = universo["omitidos"] / universo["fuentes"]
        declarada = fila.get("traga")
        if not isinstance(declarada, (int, float)) or abs(declarada - traga) > 0.001:
            hallazgos.append(
                Hallazgo(
                    "TRAGA_INCOHERENTE",
                    nombre,
                    "declara %r; omitidos/fuentes = %.4f" % (declarada, traga),
                )
            )

    if fila.get("hallazgos") is not None:
        hallazgos.append(Hallazgo("HALLAZGOS_ESPURIO", nombre, "una fila `denominador` no juzga defectos"))
    return hallazgos


def _validar_adjudicacion(nombre, fila):
    adjudicacion = fila.get("adjudicacion")
    if adjudicacion is None:
        return []
    if not isinstance(adjudicacion, dict):
        return [Hallazgo("ADJUDICACION_INVALIDA", nombre, "`adjudicacion` no es un objeto")]
    hallazgos = []
    if adjudicacion.get("veredicto") not in VEREDICTOS:
        hallazgos.append(
            Hallazgo(
                "ADJUDICACION_INVALIDA",
                nombre,
                "`veredicto` %r no está en %s" % (adjudicacion.get("veredicto"), list(VEREDICTOS)),
            )
        )
    if not _presente(adjudicacion.get("causa")):
        hallazgos.append(
            Hallazgo(
                "ADJUDICACION_INVALIDA",
                nombre,
                "una adjudicación sin `causa` es una opinión: no se publica",
            )
        )
    return hallazgos


def _validar_adjudicados(nombre, fila):
    """El juicio humano no puede inventar defectos que el recibo no trae."""
    adjudicacion = fila.get("adjudicacion")
    if not isinstance(adjudicacion, dict):
        return []
    adjudicados = adjudicacion.get("hallazgos_adjudicados")
    if adjudicados is None:
        return []
    if not isinstance(adjudicados, dict):
        return [Hallazgo("ADJUDICACION_INFLADA", nombre, "`hallazgos_adjudicados` no es un objeto")]
    malos = [clave for clave, valor in adjudicados.items() if not _entero(valor)]
    if malos:
        return [Hallazgo("ADJUDICACION_INFLADA", nombre, "conteo no entero en %s" % ", ".join(sorted(malos)))]
    publicados = fila.get("hallazgos")
    if isinstance(publicados, dict):
        if sum(adjudicados.values()) > sum(v for v in publicados.values() if _entero(v)):
            return [
                Hallazgo(
                    "ADJUDICACION_INFLADA",
                    nombre,
                    "adjudica %d defectos y el recibo publica %d"
                    % (sum(adjudicados.values()), sum(v for v in publicados.values() if _entero(v))),
                )
            ]
    if adjudicacion.get("veredicto") == "NO_MEDIDO" and sum(adjudicados.values()):
        return [
            Hallazgo(
                "ADJUDICACION_CONTRADICTORIA",
                nombre,
                "veredicto NO_MEDIDO conserva %d defectos adjudicados" % sum(adjudicados.values()),
            )
        ]
    return []


def validar(doc):
    """Devuelve la lista de hallazgos del propio dataset. Vacía = integridad medida."""
    if not isinstance(doc, dict):
        return [Hallazgo("SIN_FILAS", "-", "el documento no es un objeto JSON")]

    filas = doc.get("filas")
    if not isinstance(filas, list) or not filas:
        return [Hallazgo("SIN_FILAS", "-", "el dataset no declara filas")]

    hallazgos = []
    vistos = {}
    for indice, fila in enumerate(filas):
        if not isinstance(fila, dict):
            hallazgos.append(Hallazgo("CAMPO_FALTANTE", "fila[%d]" % indice, "la fila no es un objeto"))
            continue

        nombre = str(fila.get("sujeto") or "fila[%d]" % indice)
        faltan = [campo for campo in REQUERIDOS if not _presente(fila.get(campo))]
        if faltan:
            for campo in faltan:
                hallazgos.append(Hallazgo("CAMPO_FALTANTE", nombre, "falta `%s`" % campo))
            continue

        if not _HEX.match(str(fila["commit"])):
            hallazgos.append(
                Hallazgo("COMMIT_NO_HEX", nombre, "`%s` no es un objeto git de este ODB" % fila["commit"])
            )

        tipo = fila["tipo"]
        if tipo not in TIPOS:
            hallazgos.append(Hallazgo("TIPO_DESCONOCIDO", nombre, "`%s` no está en %s" % (tipo, list(TIPOS))))
            continue

        clave = (fila["sujeto"], fila["instrumento"], str(fila["version"]))
        if clave in vistos:
            hallazgos.append(
                Hallazgo("DUPLICADO", nombre, "mismo sujeto+instrumento+versión que fila[%d]" % vistos[clave])
            )
        else:
            vistos[clave] = indice

        hallazgos.extend(_validar_adjudicacion(nombre, fila))
        hallazgos.extend(_validar_adjudicados(nombre, fila))

        universo = fila["universo"]
        if not isinstance(universo, dict):
            hallazgos.append(Hallazgo("CAMPO_FALTANTE", nombre, "`universo` no es un objeto"))
            continue
        if tipo == "medicion":
            hallazgos.extend(_validar_medicion(nombre, fila, universo))
        else:
            hallazgos.extend(_validar_denominador(nombre, fila, universo))
    return hallazgos


def rc_de(hallazgos):
    """RC 2 manda sobre RC 1: un dato ausente no se degrada a un defecto."""
    if any(h.codigo in FALTANTES for h in hallazgos):
        return 2
    return 1 if hallazgos else 0


def cargar(ruta=None):
    """Carga el dataset. Devuelve (doc, error)."""
    candidatos = []
    if ruta:
        candidatos.append(Path(ruta))
    else:
        candidatos.append(Path.cwd() / "data" / "benchmark_2026.json")
        candidatos.append(Path(__file__).resolve().parent / "data" / "benchmark_2026.json")
    for candidato in candidatos:
        if candidato.is_file():
            try:
                return json.loads(candidato.read_text(encoding="utf-8")), None
            except (OSError, ValueError) as exc:
                return None, "no se pudo leer %s: %s" % (candidato, exc)
    return None, "no existe el dataset en %s" % ", ".join(str(c) for c in candidatos)


def resumen(doc):
    """Agregados publicables, por instrumento Y por tipo.

    El tipo separa poblaciones que nunca coexisten: el censo cuenta archivos por paquete y el
    denominador cuenta archivos por arbol. Sumarlas fabrica un denominador que nadie midio.
    """
    filas = doc.get("filas", [])
    por_instrumento = {}
    for fila in filas:
        clave = "%s %s · %s" % (fila.get("instrumento"), fila.get("version"), fila.get("tipo"))
        acumulado = por_instrumento.setdefault(
            clave, {"filas": 0, "medidos": 0, "omitidos": None, "fallas": 0, "fuentes": 0, "hallazgos": 0, "rc": {}}
        )
        universo = fila.get("universo", {})
        acumulado["filas"] += 1
        acumulado["medidos"] += int(universo.get("medidos", 0) or 0)
        if _omitidos_declarados(universo):
            acumulado["omitidos"] = (acumulado["omitidos"] or 0) + total_omitidos(universo)
        acumulado["fallas"] += int(universo.get("fallas", 0) or 0)
        acumulado["fuentes"] += int(universo.get("fuentes", 0) or 0)
        conteos = fila.get("hallazgos")
        if isinstance(conteos, dict):
            acumulado["hallazgos"] += sum(v for v in conteos.values() if _entero(v))
        rc = fila.get("rc")
        if rc is not None:
            acumulado["rc"][rc] = acumulado["rc"].get(rc, 0) + 1
    return por_instrumento
