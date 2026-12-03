"""Decodificador: convierte un cromosoma de claves reales en un plan de corte válido.

Cromosoma: x = [p_1..p_N, a_1..a_N, m_1..m_N, s_1..s_N], todas las claves en [0, 1).
    p_i  orden: cuándo se intenta colocar la pieza i (prioridad ascendente)
    a_i  barra: elige una barra abierta compatible donde quepa, o abrir una nueva
    m_i  material: al abrir una barra, elige la aleación entre la pedida y las mejores
    s_i  presentación: al abrir, elige la longitud comercial o un retazo del inventario

Cualquier vector de claves produce un plan que completa el pedido, respeta la
calidad mínima de cada pieza y no usa más retazos de los que hay. Por eso el
cruce y la mutación nunca generan individuos inválidos.
"""
from __future__ import annotations

from .modelo import Problema, cabe, compatible
from .plan import Plan, construir_plan

FAMILIAS = ("p", "a", "m", "s")


def elegir(clave: float, opciones: int) -> int:
    """Índice de la opción que señala una clave en [0,1) cuando hay `opciones` posibles."""
    return min(int(clave * opciones), opciones - 1)


def decodificar(problema: Problema, claves: list[float], traza: list | None = None) -> Plan:
    """Construye el plan. Si se pasa una lista en `traza`, guarda cada paso de la construcción."""
    n = problema.n
    if len(claves) != 4 * n:
        raise ValueError(f"Se esperaban {4 * n} claves y llegaron {len(claves)}.")
    prioridad, asignacion, material, presentacion = (claves[k * n:(k + 1) * n] for k in range(4))
    perdida = problema.perdida_corte_mm
    existencias = {f.id: f.existencias for f in problema.inventario}

    orden = sorted(range(n), key=lambda i: (prioridad[i], i))
    fuentes, restantes, contenido = [], [], []

    for i in orden:
        pieza = problema.piezas[i]
        longitud = pieza.longitud_mm

        # Opciones: barras abiertas compatibles donde cabe (en orden de creación) y, al final, abrir otra.
        opciones = [
            j for j, r in enumerate(restantes)
            if compatible(fuentes[j], pieza) and cabe(longitud, r, perdida)
        ]
        total_opciones = len(opciones) + 1
        eleccion = elegir(asignacion[i], total_opciones)
        antes = [(j + 1, restantes[j]) for j in opciones]
        aleaciones, presentaciones = [], []

        if eleccion < len(opciones):
            barra = opciones[eleccion]
        else:
            disponibles = [
                f for f in problema.candidatas[i]
                if not f.es_inventario or existencias[f.id] > 0
            ]
            aleaciones = sorted({f.aleacion for f in disponibles}, key=lambda a: (problema.materiales[a], a))
            aleacion = aleaciones[elegir(material[i], len(aleaciones))]
            presentaciones = [f for f in disponibles if f.aleacion == aleacion]
            fuente = presentaciones[elegir(presentacion[i], len(presentaciones))]
            if fuente.es_inventario:
                existencias[fuente.id] -= 1
            fuentes.append(fuente)
            restantes.append(fuente.longitud_mm)
            contenido.append([])
            barra = len(fuentes) - 1

        sin_corte = longitud == restantes[barra]
        restantes[barra] = 0 if sin_corte else restantes[barra] - longitud - perdida
        contenido[barra].append(i)

        if traza is not None:
            traza.append({
                "pieza": pieza,
                "claves": (prioridad[i], asignacion[i], material[i], presentacion[i]),
                "opciones": antes,
                "total_opciones": total_opciones,
                "eleccion": eleccion,
                "abre": eleccion >= len(opciones),
                "aleaciones": aleaciones,
                "presentaciones": [f.id for f in presentaciones],
                "barra": barra + 1,
                "fuente": fuentes[barra],
                "sin_corte": sin_corte,
                "restante": restantes[barra],
                "estado": [
                    (fuentes[j], [problema.piezas[x] for x in contenido[j]], restantes[j])
                    for j in range(len(fuentes))
                ],
            })

    return construir_plan(problema, list(zip(fuentes, contenido)))


def describir_paso(paso: dict, perdida: int) -> list[str]:
    """Explica en texto un paso de la traza: qué opciones había y cómo eligió cada clave."""
    pieza = paso["pieza"]
    p, a, m, s = paso["claves"]
    lineas = [
        f"Pieza {pieza.id_pieza}: {pieza.longitud_mm} mm de {pieza.perfil}, mínimo {pieza.aleacion_minima}, "
        f"para {pieza.cliente}. Le toca ahora porque su clave de orden p = {p:.3f} es la menor de las que faltan."
    ]
    if paso["opciones"]:
        donde = ", ".join(f"barra {num} (le quedan {resto} mm)" for num, resto in paso["opciones"])
        lineas.append(f"Barras abiertas compatibles donde cabe: {donde}. Con abrir otra son {paso['total_opciones']} opciones.")
    else:
        lineas.append("No cabe en ninguna barra abierta compatible, así que la única opción es abrir una.")
    lineas.append(
        f"Clave de barra a = {a:.3f}: opción entero({a:.3f} x {paso['total_opciones']}) = {paso['eleccion']} "
        "(se cuenta desde 0), " + ("que es abrir una barra nueva." if paso["abre"] else f"que es la barra {paso['barra']}.")
    )
    if paso["abre"]:
        aleaciones = paso["aleaciones"]
        fuente = paso["fuente"]
        lineas.append(
            f"Aleaciones permitidas (la pedida o mejores): {', '.join(aleaciones)}. Clave de material m = {m:.3f}: "
            f"opción entero({m:.3f} x {len(aleaciones)}) = {aleaciones.index(fuente.aleacion)}, que es {fuente.aleacion}."
        )
        presentaciones = paso["presentaciones"]
        lineas.append(
            f"Barras de {fuente.aleacion} donde cabe: {', '.join(presentaciones)}. Clave de presentación s = {s:.3f}: "
            f"opción entero({s:.3f} x {len(presentaciones)}) = {presentaciones.index(fuente.id)}, que es "
            f"{fuente.descripcion}. Se abre la barra {paso['barra']}."
        )
    if paso["sin_corte"]:
        lineas.append("La pieza mide exactamente el tramo que quedaba: se usa completo, sin corte.")
    else:
        lineas.append(
            f"Se descuentan {pieza.longitud_mm} mm de la pieza y {perdida} mm del corte. "
            f"A la barra {paso['barra']} le quedan {paso['restante']} mm."
        )
    return lineas
