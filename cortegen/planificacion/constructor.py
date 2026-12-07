"""Caso de uso: convertir n filas p/a/s/h en un plan completo determinista."""

from collections.abc import Sequence
from math import floor, isfinite
from numbers import Real

from .dominio import BarraInventario, BarraPlan, Escenario, Plan
from .reglas import configuraciones_factibles, fuente_factible, validar_escenario
from .simulacion import EstadoBarra, atender, estaciones_iniciales


def elegir(clave: float, cantidad: int) -> int:
    if (
        isinstance(clave, bool)
        or not isinstance(clave, Real)
        or not isfinite(clave)
        or not 0 <= clave < 1
    ):
        raise ValueError("Cada clave debe ser un real finito en [0,1).")
    if type(cantidad) is not int or cantidad < 1:
        raise ValueError("No se puede elegir en una lista vacía.")
    return floor(clave * cantidad)


def filas_desde_vector(claves: Sequence[float], n: int) -> tuple[tuple[float, ...], ...]:
    """Adaptador explícito de vector por filas; nunca interpreta bloques p/a/m/s."""
    if type(n) is not int or n < 1 or len(claves) != 4 * n:
        raise ValueError("El vector debe contener exactamente 4*n claves.")
    filas = tuple(tuple(claves[i : i + 4]) for i in range(0, len(claves), 4))
    _validar_claves(filas, n)
    return filas


def _validar_claves(filas, n):
    if len(filas) != n:
        raise ValueError("Se requiere una fila p/a/s/h por pieza física.")
    for fila in filas:
        if not isinstance(fila, Sequence) or isinstance(fila, (str, bytes)) or len(fila) != 4:
            raise ValueError("Cada fila debe tener exactamente cuatro claves p/a/s/h.")
        for clave in fila:
            elegir(clave, 1)  # también valida genes condicionalmente inactivos


def decodificar(escenario: Escenario, claves: Sequence[Sequence[float]]) -> Plan:
    validar_escenario(escenario)
    _validar_claves(claves, len(escenario.piezas))
    estaciones = estaciones_iniciales(escenario)
    disponibles = {f.id for f in escenario.inventario}
    abiertas: list[EstadoBarra] = []
    atenciones, eventos = [], []
    fuentes = sorted(escenario.inventario + escenario.ofertas, key=lambda f: f.id)
    orden = sorted(
        range(len(escenario.piezas)), key=lambda i: (claves[i][0], escenario.piezas[i].id)
    )
    for i in orden:
        pieza = escenario.piezas[i]
        _, a, s, h = claves[i]
        reutilizables = [
            b for b in abiertas if fuente_factible(escenario, pieza, b.fuente, b.restante_cmm)
        ]
        completas = [
            f
            for f in fuentes
            if (not isinstance(f, BarraInventario) or f.id in disponibles)
            and fuente_factible(escenario, pieza, f)
        ]
        # La cobertura comercial y las compras ilimitadas garantizan NEW.
        if not completas:
            raise RuntimeError(f"{pieza.id}: se perdió la cobertura comercial validada.")
        indice = elegir(a, len(reutilizables) + 1)
        if indice == len(reutilizables):
            fuente = completas[elegir(s, len(completas))]
            if isinstance(fuente, BarraInventario):
                disponibles.remove(fuente.id)
            barra = EstadoBarra(len(abiertas) + 1, fuente, fuente.longitud_cmm)
            abiertas.append(barra)
        else:
            barra = reutilizables[indice]
        configuracion = None
        if pieza.longitud_cmm != barra.restante_cmm:
            candidatas = configuraciones_factibles(
                escenario,
                pieza,
                barra.fuente.perfil_id,
                barra.restante_cmm,
                barra.fuente.material_id,
            )
            configuracion = candidatas[elegir(h, len(candidatas))]
        atencion, nuevos_eventos = atender(escenario, pieza, barra, configuracion, estaciones)
        atenciones.append(atencion)
        eventos.extend(nuevos_eventos)
    barras = tuple(
        BarraPlan(b.id, b.fuente.id, b.fuente.longitud_cmm, b.restante_cmm) for b in abiertas
    )
    return Plan(barras, tuple(atenciones), tuple(eventos))
