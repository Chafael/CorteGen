"""Plan de corte: barras, secuencia física de cada barra, objetivos e informe.

Variables a optimizar (las tres se minimizan):
    C  costo del material comprado (los retazos del inventario ya están pagados)
    F  cantidad de sobrantes finales positivos
    T  tiempo operativo estimado = t_carga*B + t_corte*N_c + t_ajuste*N_a
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .modelo import Fuente, Pieza, Problema, compatible


@dataclass(frozen=True)
class BarraPlan:
    id_barra: int
    fuente: Fuente
    piezas: tuple[Pieza, ...]  # en el orden físico de corte
    ultima_sin_corte: bool     # la última pieza usa exactamente el tramo final
    cortes: int
    ajustes: int
    perdida_mm: int
    sobrante_mm: int
    tiempo_ms: int

    @property
    def etiqueta(self) -> str:
        return f"Barra {self.id_barra} · {self.fuente.id}"


@dataclass(frozen=True)
class Plan:
    barras: tuple[BarraPlan, ...]
    costo_centavos: int
    sobrantes: int
    tiempo_ms: int

    @property
    def objetivos(self) -> tuple[int, int, int]:
        """Vector (C, F, T) en centavos, tramos y milisegundos."""
        return (self.costo_centavos, self.sobrantes, self.tiempo_ms)

    @property
    def cortes(self) -> int:
        return sum(b.cortes for b in self.barras)

    @property
    def ajustes(self) -> int:
        return sum(b.ajustes for b in self.barras)

    @property
    def perdida_mm(self) -> int:
        return sum(b.perdida_mm for b in self.barras)

    @property
    def longitudes_sobrantes(self) -> list[int]:
        return [b.sobrante_mm for b in self.barras if b.sobrante_mm > 0]

    @property
    def barras_compradas(self) -> int:
        return sum(1 for b in self.barras if not b.fuente.es_inventario)

    @property
    def retazos_usados(self) -> int:
        return sum(1 for b in self.barras if b.fuente.es_inventario)

    @property
    def material_total_mm(self) -> int:
        return sum(b.fuente.longitud_mm for b in self.barras)

    @property
    def material_piezas_mm(self) -> int:
        return sum(p.longitud_mm for b in self.barras for p in b.piezas)


def secuenciar(longitud_barra: int, longitudes: list[int], perdida: int):
    """Decide la secuencia física de un grupo de piezas ya asignado a una barra.

    No hace falta buscarla con el algoritmo genético: cortar juntas las medidas
    iguales da el mínimo de ajustes. Si el grupo llena exactamente la barra, una
    pieza sale del tramo final sin corte; se elige una cuya medida no se repita,
    porque así se ahorra además un ajuste.

    Devuelve (orden, ultima_sin_corte, cortes, ajustes, sobrante), donde `orden`
    son posiciones dentro de `longitudes`. Devuelve None si el grupo no cabe.
    """
    n = len(longitudes)
    total = sum(longitudes)
    veces = Counter(longitudes)
    orden = sorted(range(n), key=lambda i: (-longitudes[i], i))  # medidas iguales juntas

    if total + perdida * (n - 1) == longitud_barra:
        unicas = [i for i in orden if veces[longitudes[i]] == 1]
        final = unicas[-1] if unicas else orden[-1]
        orden = [i for i in orden if i != final] + [final]
        ajustes = len(veces) - (1 if unicas else 0)
        return orden, True, n - 1, ajustes, 0

    if total + perdida * n <= longitud_barra:
        return orden, False, n, len(veces), longitud_barra - total - perdida * n

    return None


def tiempo_barra_ms(problema: Problema, cortes: int, ajustes: int) -> int:
    return problema.t_carga_ms + problema.t_corte_ms * cortes + problema.t_ajuste_ms * ajustes


def construir_plan(problema: Problema, asignacion: list[tuple[Fuente, list[int]]]) -> Plan:
    """Arma el plan a partir de (fuente, índices de piezas) en orden de creación de las barras."""
    barras: list[BarraPlan] = []
    for numero, (fuente, indices) in enumerate(asignacion, start=1):
        longitudes = [problema.piezas[i].longitud_mm for i in indices]
        resultado = secuenciar(fuente.longitud_mm, longitudes, problema.perdida_corte_mm)
        if resultado is None:
            raise ValueError(f"El grupo de la barra {numero} no cabe en {fuente.id}.")
        orden, sin_corte, cortes, ajustes, sobrante = resultado
        barras.append(BarraPlan(
            id_barra=numero,
            fuente=fuente,
            piezas=tuple(problema.piezas[indices[i]] for i in orden),
            ultima_sin_corte=sin_corte,
            cortes=cortes,
            ajustes=ajustes,
            perdida_mm=cortes * problema.perdida_corte_mm,
            sobrante_mm=sobrante,
            tiempo_ms=tiempo_barra_ms(problema, cortes, ajustes),
        ))
    return Plan(
        barras=tuple(barras),
        costo_centavos=sum(b.fuente.precio_centavos for b in barras),
        sobrantes=sum(1 for b in barras if b.sobrante_mm > 0),
        tiempo_ms=sum(b.tiempo_ms for b in barras),
    )


def firma_fisica(plan: Plan) -> tuple:
    """Identifica el plan físico: ignora el orden entre barras y qué pieza de igual medida es cuál."""
    return tuple(sorted(
        (b.fuente.id, tuple(p.longitud_mm for p in b.piezas)) for b in plan.barras
    ))


def operaciones(barra: BarraPlan) -> list[str]:
    """Secuencia de operaciones de una barra, en texto, para el operador."""
    f = barra.fuente
    if f.es_inventario:
        pasos = [f"Tomar del inventario el retazo {f.id} ({f.perfil}, {f.aleacion}, {f.longitud_mm} mm) y cargarlo"]
    else:
        pasos = [f"Cargar barra comprada {f.id} ({f.perfil}, {f.aleacion}, {f.longitud_mm} mm)"]
    por_cortar = barra.piezas[:-1] if barra.ultima_sin_corte else barra.piezas
    medida_actual = None
    for pieza in por_cortar:
        if pieza.longitud_mm != medida_actual:
            pasos.append(f"Ajustar el tope a {pieza.longitud_mm} mm")
            medida_actual = pieza.longitud_mm
        pasos.append(f"Cortar {pieza.id_pieza} ({pieza.longitud_mm} mm) para {pieza.cliente}")
    if barra.ultima_sin_corte:
        ultima = barra.piezas[-1]
        pasos.append(f"Tomar el tramo final como {ultima.id_pieza} ({ultima.longitud_mm} mm), sin corte")
    if barra.sobrante_mm > 0:
        pasos.append(f"Etiquetar y guardar sobrante de {barra.sobrante_mm} mm ({f.perfil}, {f.aleacion})")
    return pasos


def verificar_plan(problema: Problema, plan: Plan) -> dict:
    """Comprobaciones independientes: cantidades, compatibilidad, existencias, capacidad y material."""
    usadas = Counter(p.id_pieza for b in plan.barras for p in b.piezas)
    cantidades_ok = usadas == Counter(p.id_pieza for p in problema.piezas)
    compatibilidad_ok = all(compatible(b.fuente, p) for b in plan.barras for p in b.piezas)
    usos = Counter(b.fuente.id for b in plan.barras if b.fuente.es_inventario)
    existencias_ok = all(usos[f.id] <= f.existencias for f in problema.inventario)
    capacidad_ok = True
    balance_ok = True
    for b in plan.barras:
        ocupado = sum(p.longitud_mm for p in b.piezas) + b.perdida_mm
        capacidad_ok = capacidad_ok and ocupado <= b.fuente.longitud_mm
        balance_ok = balance_ok and ocupado + b.sobrante_mm == b.fuente.longitud_mm
    total_sobrante = sum(plan.longitudes_sobrantes)
    balance_global_ok = plan.material_total_mm == plan.material_piezas_mm + plan.perdida_mm + total_sobrante
    return {
        "cantidades_ok": cantidades_ok,
        "compatibilidad_ok": compatibilidad_ok,
        "existencias_ok": existencias_ok,
        "capacidad_ok": capacidad_ok,
        "balance_por_barra_ok": balance_ok,
        "balance_global_ok": balance_global_ok,
        "material_total_mm": plan.material_total_mm,
        "material_piezas_mm": plan.material_piezas_mm,
        "perdida_cortes_mm": plan.perdida_mm,
        "sobrante_total_mm": total_sobrante,
    }


def informe_economico(problema: Problema, plan: Plan) -> dict:
    """Ingreso del pedido, gasto en material, gasto en maquinaria y utilidad, en centavos."""
    ingreso_por_cliente: dict[str, int] = {}
    for pieza in problema.piezas:
        ingreso_por_cliente[pieza.cliente] = ingreso_por_cliente.get(pieza.cliente, 0) + pieza.precio_venta_centavos
    ingreso = sum(ingreso_por_cliente.values())
    maquinaria = round(plan.tiempo_ms * problema.tarifa_maquina_centavos_h / 3_600_000)
    return {
        "ingreso_por_cliente": ingreso_por_cliente,
        "ingreso": ingreso,
        "material": plan.costo_centavos,
        "maquinaria": maquinaria,
        "utilidad": ingreso - plan.costo_centavos - maquinaria,
        "barras_compradas": plan.barras_compradas,
        "retazos_usados": plan.retazos_usados,
    }
