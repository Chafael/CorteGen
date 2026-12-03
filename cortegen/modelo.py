"""Base de conocimiento, pedido y validación de las entradas.

Todo lo que se define aquí queda fijo durante la búsqueda: el algoritmo
genético solo modifica las claves del cromosoma, nunca el pedido, el catálogo
ni el inventario.

Unidades internas (enteras, para comparar sin errores de redondeo):
longitudes en mm, dinero en centavos y tiempos en milisegundos.
"""
from __future__ import annotations

from dataclasses import dataclass, field

COMPRA = "Compra"
INVENTARIO = "Inventario"


class ErrorDeValidacion(ValueError):
    """Entrada inválida. `errores` trae un mensaje por cada problema encontrado."""

    def __init__(self, errores: list[str]):
        super().__init__("\n".join(errores))
        self.errores = list(errores)


@dataclass(frozen=True)
class Fuente:
    """Barra de la que pueden salir piezas.

    Puede ser una presentación comercial (se compra, sin límite de unidades)
    o un retazo del inventario (ya está pagado y hay pocas unidades).
    """
    id: str
    origen: str            # COMPRA o INVENTARIO
    perfil: str
    aleacion: str
    nivel: int             # calidad de la aleación: mayor número, mejor material
    longitud_mm: int
    precio_centavos: int   # 0 para el inventario: ya se pagó antes
    existencias: int | None = None  # None = sin límite (compra)

    @property
    def es_inventario(self) -> bool:
        return self.origen == INVENTARIO

    @property
    def descripcion(self) -> str:
        return f"{self.id} ({self.perfil}, {self.aleacion}, {self.longitud_mm} mm, {self.origen.lower()})"


@dataclass(frozen=True)
class Pieza:
    id_pieza: str
    cliente: str
    perfil: str
    longitud_mm: int
    aleacion_minima: str
    nivel_minimo: int
    precio_venta_centavos: int


@dataclass
class Problema:
    piezas: tuple[Pieza, ...]
    fuentes: tuple[Fuente, ...]   # compras e inventario, en orden fijo
    materiales: dict[str, int]    # aleación -> nivel
    perdida_corte_mm: int
    t_carga_ms: int
    t_corte_ms: int
    t_ajuste_ms: int
    tarifa_maquina_centavos_h: int
    # Para cada pieza (por posición), las fuentes compatibles donde cabe, en orden fijo.
    candidatas: tuple[tuple[Fuente, ...], ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.candidatas = tuple(
            tuple(f for f in self.fuentes if compatible(f, p) and cabe(p.longitud_mm, f.longitud_mm, self.perdida_corte_mm))
            for p in self.piezas
        )

    @property
    def n(self) -> int:
        return len(self.piezas)

    @property
    def compras(self) -> tuple[Fuente, ...]:
        return tuple(f for f in self.fuentes if not f.es_inventario)

    @property
    def inventario(self) -> tuple[Fuente, ...]:
        return tuple(f for f in self.fuentes if f.es_inventario)

    @property
    def clientes(self) -> list[str]:
        return list(dict.fromkeys(p.cliente for p in self.piezas))


def cabe(longitud_pieza: int, tramo_restante: int, perdida_corte: int) -> bool:
    """Regla de corte: la pieza usa exactamente el tramo o cabe junto con la pérdida completa."""
    return longitud_pieza == tramo_restante or longitud_pieza + perdida_corte <= tramo_restante


def compatible(fuente: Fuente, pieza: Pieza) -> bool:
    """Mismo perfil y una aleación igual o mejor que la pedida. Nunca peor."""
    return fuente.perfil == pieza.perfil and fuente.nivel >= pieza.nivel_minimo


def _texto(valor) -> str:
    if valor is None:
        return ""
    texto = str(valor).strip()
    return "" if texto.lower() in ("nan", "none", "<na>") else texto


def _entero(valor) -> int | None:
    """Convierte a entero solo si el valor ya es entero (3 o 3.0); si no, devuelve None."""
    if isinstance(valor, bool):
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    if numero != numero or numero != int(numero):  # NaN o con decimales
        return None
    return int(numero)


def _escalado(valor, factor: int) -> int | None:
    """Pasa MXN a centavos (factor 100) o s a ms (factor 1000) sin redondear en silencio."""
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    if numero != numero:
        return None
    escalado = round(numero * factor)
    if abs(numero * factor - escalado) > 1e-6:
        return None
    return escalado


def crear_problema(
    materiales: list[tuple],
    catalogo: list[tuple],
    inventario: list[tuple],
    renglones: list[tuple],
    perdida_corte_mm=3,
    t_carga_s=30,
    t_corte_s=10,
    t_ajuste_s=20,
    tarifa_maquina_mxn_h=300,
) -> Problema:
    """Valida las entradas y construye el problema.

    materiales: (aleación, nivel)
    catalogo:   (id, perfil, aleación, longitud_mm, precio_mxn)
    inventario: (id, perfil, aleación, longitud_mm, cantidad)
    renglones:  (cliente, perfil, longitud_mm, cantidad, aleación_mínima, precio_venta_mxn)
    """
    errores: list[str] = []

    # Materiales.
    niveles: dict[str, int] = {}
    if not materiales:
        errores.append("La tabla de materiales está vacía.")
    for numero, (aleacion, nivel) in enumerate(materiales, start=1):
        nombre, valor = _texto(aleacion), _entero(nivel)
        if not nombre:
            errores.append(f"Materiales, renglón {numero}: falta el nombre de la aleación.")
        elif valor is None or valor < 1:
            errores.append(f"Materiales, {nombre}: el nivel debe ser un entero mayor o igual a 1.")
        elif nombre in niveles:
            errores.append(f"Materiales: la aleación {nombre} está repetida.")
        else:
            niveles[nombre] = valor

    # Catálogo de compra e inventario de retazos.
    fuentes: list[Fuente] = []
    if not catalogo:
        errores.append("El catálogo de barras comerciales está vacío.")
    for numero, (id_tipo, perfil, aleacion, longitud, precio) in enumerate(catalogo, start=1):
        ident, perf, alea = _texto(id_tipo), _texto(perfil), _texto(aleacion)
        largo, centavos = _entero(longitud), _escalado(precio, 100)
        nombre = ident or f"renglón {numero}"
        if not ident or not perf:
            errores.append(f"Catálogo, {nombre}: faltan el identificador o el perfil.")
        elif alea not in niveles:
            errores.append(f"Catálogo, {nombre}: la aleación «{alea}» no está en la tabla de materiales.")
        elif largo is None or largo <= 0:
            errores.append(f"Catálogo, {nombre}: la longitud debe ser un entero positivo en mm.")
        elif centavos is None or centavos <= 0:
            errores.append(f"Catálogo, {nombre}: el precio debe ser positivo, con máximo dos decimales.")
        else:
            fuentes.append(Fuente(ident, COMPRA, perf, alea, niveles[alea], largo, centavos, None))
    for numero, (id_retazo, perfil, aleacion, longitud, cantidad) in enumerate(inventario, start=1):
        ident, perf, alea = _texto(id_retazo), _texto(perfil), _texto(aleacion)
        largo, unidades = _entero(longitud), _entero(cantidad)
        nombre = ident or f"renglón {numero}"
        if not ident or not perf:
            errores.append(f"Inventario, {nombre}: faltan el identificador o el perfil.")
        elif alea not in niveles:
            errores.append(f"Inventario, {nombre}: la aleación «{alea}» no está en la tabla de materiales.")
        elif largo is None or largo <= 0:
            errores.append(f"Inventario, {nombre}: la longitud debe ser un entero positivo en mm.")
        elif unidades is None or unidades < 0:
            errores.append(f"Inventario, {nombre}: la cantidad debe ser un entero no negativo.")
        elif unidades > 0:
            fuentes.append(Fuente(ident, INVENTARIO, perf, alea, niveles[alea], largo, 0, unidades))
    ids = [f.id for f in fuentes]
    if len(set(ids)) != len(ids):
        errores.append("Catálogo e inventario: hay identificadores repetidos.")
    llaves = [(f.perfil, f.aleacion, f.longitud_mm) for f in fuentes if not f.es_inventario]
    if len(set(llaves)) != len(llaves):
        errores.append("Catálogo: cada combinación de perfil, aleación y longitud debe tener un solo precio.")

    # Parámetros del proceso.
    perdida = _entero(perdida_corte_mm)
    if perdida is None or perdida < 0:
        errores.append("La pérdida por corte debe ser un entero no negativo en mm.")
    tiempos_ms = []
    for nombre, valor in (("carga", t_carga_s), ("corte", t_corte_s), ("ajuste", t_ajuste_s)):
        ms = _escalado(valor, 1000)
        if ms is None or ms <= 0:
            errores.append(f"El tiempo de {nombre} debe ser positivo, con máximo tres decimales.")
        tiempos_ms.append(ms)
    tarifa = _escalado(tarifa_maquina_mxn_h, 100)
    if tarifa is None or tarifa < 0:
        errores.append("La tarifa de la máquina debe ser un número no negativo, con máximo dos decimales.")

    # Pedido. Se consolidan renglones idénticos respetando el orden de primera aparición.
    lineas: dict[tuple, int] = {}
    if not renglones:
        errores.append("El pedido está vacío.")
    compras = [f for f in fuentes if not f.es_inventario]
    for numero, (cliente, perfil, longitud, cantidad, aleacion, precio) in enumerate(renglones, start=1):
        clie, perf, alea = _texto(cliente) or "Sin cliente", _texto(perfil), _texto(aleacion)
        largo, cant, venta = _entero(longitud), _entero(cantidad), _escalado(precio, 100)
        prefijo = f"Pedido, renglón {numero}"
        if not perf:
            errores.append(f"{prefijo}: falta el perfil.")
            continue
        if alea not in niveles:
            errores.append(f"{prefijo}: la aleación mínima «{alea}» no está en la tabla de materiales.")
            continue
        if largo is None or largo <= 0:
            errores.append(f"{prefijo}: la longitud debe ser un entero positivo en mm.")
            continue
        if cant is None or cant <= 0:
            errores.append(f"{prefijo}: la cantidad debe ser un entero positivo.")
            continue
        if venta is None or venta < 0:
            errores.append(f"{prefijo}: el precio de venta debe ser un número no negativo, con máximo dos decimales.")
            continue
        if perdida is not None and perdida >= 0 and compras:
            mismo_perfil = [f for f in compras if f.perfil == perf]
            buena_calidad = [f for f in mismo_perfil if f.nivel >= niveles[alea]]
            if not mismo_perfil:
                errores.append(f"{prefijo}: no hay barras comerciales del perfil «{perf}».")
                continue
            if not buena_calidad:
                errores.append(f"{prefijo}: no hay barras de «{perf}» en {alea} o en una aleación mejor.")
                continue
            if not any(cabe(largo, f.longitud_mm, perdida) for f in buena_calidad):
                errores.append(
                    f"{prefijo}: la pieza de {largo} mm no cabe en ninguna barra comercial compatible; debe "
                    f"medir exactamente lo que una barra o dejar espacio para los {perdida} mm del corte."
                )
                continue
        llave = (clie, perf, largo, alea, venta)
        lineas[llave] = lineas.get(llave, 0) + cant

    if errores:
        raise ErrorDeValidacion(errores)

    piezas: list[Pieza] = []
    for (clie, perf, largo, alea, venta), cant in lineas.items():
        for _ in range(cant):
            piezas.append(Pieza(f"P{len(piezas) + 1}", clie, perf, largo, alea, niveles[alea], venta))

    orden_fuentes = sorted(
        fuentes, key=lambda f: (f.perfil, f.nivel, f.aleacion, f.longitud_mm, 0 if f.es_inventario else 1, f.id)
    )
    return Problema(
        piezas=tuple(piezas),
        fuentes=tuple(orden_fuentes),
        materiales=niveles,
        perdida_corte_mm=perdida,
        t_carga_ms=tiempos_ms[0],
        t_corte_ms=tiempos_ms[1],
        t_ajuste_ms=tiempos_ms[2],
        tarifa_maquina_centavos_h=tarifa,
    )


PERFIL_SIMPLE = "Tubular 1 in"
ALEACION_SIMPLE = "6063-T5"


def crear_problema_simple(
    renglones: list[tuple[int, int]],
    catalogo: list[tuple[str, int, float]],
    perdida_corte_mm=3,
    **parametros,
) -> Problema:
    """Atajo para pedidos de un solo perfil, una aleación y sin inventario.

    renglones: (longitud_mm, cantidad); catalogo: (id, longitud_mm, precio_mxn).
    Lo usan las pruebas, los casos límite y el protocolo de escalamiento.
    """
    return crear_problema(
        materiales=[(ALEACION_SIMPLE, 1)],
        catalogo=[(i, PERFIL_SIMPLE, ALEACION_SIMPLE, largo, precio) for i, largo, precio in catalogo],
        inventario=[],
        renglones=[("Cliente", PERFIL_SIMPLE, largo, cant, ALEACION_SIMPLE, 0) for largo, cant in renglones],
        perdida_corte_mm=perdida_corte_mm,
        **parametros,
    )
