"""Comprobación estructural y reproducción de la traza de un plan recibido."""

from .dominio import BarraInventario, Escenario, Plan
from .reglas import configuraciones_factibles, fuente_factible, validar_escenario
from .simulacion import EstadoBarra, atender, estaciones_iniciales


def verificar_plan(escenario: Escenario, plan: Plan) -> None:
    """Rechaza planes parciales, recursos duplicados, kerfs o eventos alterados.

    Reproduce los eventos con el mismo simulador. Las pruebas manuales verifican
    las reglas del simulador de forma independiente de esta reproducción.
    """
    validar_escenario(escenario)
    if any(
        not isinstance(getattr(plan, campo), tuple) for campo in ("barras", "atenciones", "eventos")
    ):
        raise ValueError("El plan debe conservar sus colecciones inmutables.")
    piezas = {p.id: p for p in escenario.piezas}
    ids = [a.pieza_id for a in plan.atenciones]
    if len(ids) != len(piezas) or set(ids) != set(piezas):
        raise ValueError("El plan debe entregar cada pieza exactamente una vez.")
    if [b.id for b in plan.barras] != list(range(1, len(plan.barras) + 1)):
        raise ValueError("Las barras deben identificarse por su orden de apertura.")
    fuentes = {f.id: f for f in escenario.inventario + escenario.ofertas}
    estados = {}
    usadas = set()
    for b in plan.barras:
        if b.fuente_id not in fuentes:
            raise ValueError("Fuente del plan desconocida.")
        fuente = fuentes[b.fuente_id]
        if b.longitud_inicial_cmm != fuente.longitud_cmm:
            raise ValueError("Longitud inicial distinta de su fuente.")
        if isinstance(fuente, BarraInventario):
            if fuente.id in usadas:
                raise ValueError("Una barra de inventario no puede abrirse dos veces.")
            usadas.add(fuente.id)
        estados[b.id] = EstadoBarra(b.id, fuente, fuente.longitud_cmm)
    estaciones = estaciones_iniciales(escenario)
    abiertas = set()
    eventos = []
    for a in plan.atenciones:
        if a.barra_id not in estados:
            raise ValueError("Atención con barra inexistente.")
        if a.barra_id not in abiertas:
            if a.barra_id != len(abiertas) + 1:
                raise ValueError("El orden de apertura no coincide con las atenciones.")
            abiertas.add(a.barra_id)
        barra = estados[a.barra_id]
        pieza = piezas[a.pieza_id]
        if not fuente_factible(escenario, pieza, barra.fuente, barra.restante_cmm):
            raise ValueError("La fuente no cumple perfil, material o capacidad de la pieza.")
        configuracion = None
        if a.configuracion_id is not None:
            candidatas = configuraciones_factibles(
                escenario,
                pieza,
                barra.fuente.perfil_id,
                barra.restante_cmm,
                barra.fuente.material_id,
            )
            configuracion = next((c for c in candidatas if c.id == a.configuracion_id), None)
            if configuracion is None:
                raise ValueError("Configuración de atención no factible.")
        esperada, nuevos_eventos = atender(escenario, pieza, barra, configuracion, estaciones)
        if a != esperada:
            raise ValueError("El balance de longitud de una atención no coincide.")
        eventos.extend(nuevos_eventos)
    if len(abiertas) != len(plan.barras):
        raise ValueError("No se permiten barras abiertas vacías.")
    if any(b.restante_cmm != estados[b.id].restante_cmm for b in plan.barras):
        raise ValueError("Los remanentes finales no coinciden con la traza.")
    if tuple(eventos) != plan.eventos:
        raise ValueError("Los eventos no coinciden con la secuencia de operaciones.")
