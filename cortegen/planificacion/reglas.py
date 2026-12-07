"""Factibilidad local y validación previa; nunca ordena por conveniencia."""

from decimal import Decimal

from .compatibilidad import material_compatible, montaje_compatible, perfil_en_maquina
from .dominio import Configuracion, Escenario, Fuente, Perfil, Pieza
from .unidades import identificador, milisegundos


def configuraciones_factibles(
    escenario: Escenario,
    pieza: Pieza,
    perfil_id: str,
    restante_cmm: int,
    material_id: str | None = None,
) -> tuple[Configuracion, ...]:
    if perfil_id != pieza.perfil_id or pieza.longitud_cmm >= restante_cmm:
        return ()  # la igualdad se atiende sin una configuración ficticia
    perfil = next((p for p in escenario.perfiles if p.id == perfil_id), None)
    if perfil is None or not perfil.accesorios_requeridos <= escenario.accesorios:
        return ()
    maquinas = {m.id for m in escenario.maquinas if m.habilitada and perfil_en_maquina(perfil, m)}
    material_id = material_id or pieza.material_id
    return tuple(
        sorted(
            (
                c
                for c in escenario.configuraciones
                if c.habilitada
                and c.maquina_id in maquinas
                and perfil_id in c.perfiles_compatibles
                and material_id in c.materiales_compatibles
                and montaje_compatible(escenario, c)
                and c.accesorios_requeridos <= escenario.accesorios
                and restante_cmm
                >= max(
                    c.entrada_minima_cmm,
                    next(m.entrada_minima_cmm for m in escenario.maquinas if m.id == c.maquina_id),
                )
                and pieza.longitud_cmm
                >= max(
                    c.pieza_minima_cmm,
                    next(m.pieza_minima_cmm for m in escenario.maquinas if m.id == c.maquina_id),
                )
                and pieza.longitud_cmm + c.kerf_cmm <= restante_cmm
            ),
            key=lambda c: c.id,
        )
    )


def fuente_factible(
    escenario: Escenario, pieza: Pieza, fuente: Fuente, restante_cmm: int | None = None
) -> bool:
    restante = fuente.longitud_cmm if restante_cmm is None else restante_cmm
    return (
        fuente.perfil_id == pieza.perfil_id
        and material_compatible(escenario, pieza.material_id, fuente.material_id, pieza.pedido_id)
        and (
            pieza.longitud_cmm == restante
            or bool(
                configuraciones_factibles(
                    escenario, pieza, fuente.perfil_id, restante, fuente.material_id
                )
            )
        )
    )


def tiempo_corte_ms(perfil: Perfil, configuracion: Configuracion, escenario: Escenario) -> int:
    """Fórmula simulada, redondeada por evento con mitad hacia arriba."""
    parametros = escenario.parametros
    segundos = (
        Decimal(parametros.aproximacion_ms) / 1000
        + 60
        * perfil.altura_mm
        / configuracion.avance_mm_min
        * perfil.pared_mm
        / parametros.pared_referencia_mm
    )
    return milisegundos(segundos)


def validar_escenario(escenario: Escenario) -> None:
    colecciones = (
        "perfiles",
        "piezas",
        "inventario",
        "ofertas",
        "maquinas",
        "configuraciones",
        "materiales",
        "discos",
    )
    for nombre in colecciones:
        elementos = getattr(escenario, nombre)
        if not isinstance(elementos, tuple):
            raise ValueError(f"{nombre}: se requiere tuple inmutable.")
        ids = [x.id for x in elementos]
        if len(ids) != len(set(ids)):
            raise ValueError(f"{nombre}: IDs repetidos.")
    if not escenario.piezas or not escenario.ofertas or not escenario.perfiles:
        raise ValueError("Se requieren piezas, perfiles y ofertas comerciales.")
    if not isinstance(escenario.accesorios, frozenset):
        raise ValueError("accesorios: se requiere frozenset inmutable.")
    for accesorio in escenario.accesorios:
        identificador(accesorio, "accesorio")
    materiales = {m.id for m in escenario.materiales}
    fuentes_doc = {f.id for f in escenario.procedencia.fuentes}
    if len(fuentes_doc) != len(escenario.procedencia.fuentes):
        raise ValueError("Fuentes documentales repetidas.")
    if not isinstance(escenario.compatibilidad_materiales, tuple):
        raise ValueError("compatibilidad_materiales debe ser tuple inmutable.")
    reglas = set()
    for r in escenario.compatibilidad_materiales:
        if r.requerido_id not in materiales or r.disponible_id not in materiales:
            raise ValueError("Regla de material con identificadores desconocidos.")
        if not r.fuentes <= fuentes_doc:
            raise ValueError("Sustitución de material sin fuentes documentales registradas.")
        par = (r.requerido_id, r.disponible_id, r.tipo, tuple(sorted(r.pedidos)))
        if par in reglas:
            raise ValueError("Regla de material repetida.")
        reglas.add(par)
    for entidad in (
        escenario.perfiles
        + escenario.maquinas
        + escenario.discos
        + escenario.configuraciones
        + escenario.materiales
    ):
        if not entidad.fuentes <= fuentes_doc:
            raise ValueError(f"{entidad.id}: fuente documental desconocida.")
    perfiles = {p.id for p in escenario.perfiles}
    maquinas = {m.id for m in escenario.maquinas}
    fuentes = escenario.inventario + escenario.ofertas
    if len({f.id for f in fuentes}) != len(fuentes):
        raise ValueError("Inventario y ofertas deben tener IDs distintos.")
    for objeto in fuentes + escenario.piezas:
        if objeto.material_id not in materiales:
            raise ValueError(f"{objeto.id}: material desconocido.")
        if objeto.perfil_id not in perfiles:
            raise ValueError(f"{objeto.id}: perfil desconocido {objeto.perfil_id}.")
    for c in escenario.configuraciones:
        if c.maquina_id not in maquinas or not c.perfiles_compatibles <= perfiles:
            raise ValueError(f"{c.id}: máquina o perfiles desconocidos.")
        if not c.materiales_compatibles <= materiales:
            raise ValueError(f"{c.id}: material de configuración desconocido.")
        if not montaje_compatible(escenario, c):
            raise ValueError(f"{c.id}: montaje, RPM o kerf incompatibles con la ficha del disco.")
        maquina = next(m for m in escenario.maquinas if m.id == c.maquina_id)
        for perfil in escenario.perfiles:
            if perfil.id in c.perfiles_compatibles and not perfil_en_maquina(perfil, maquina):
                raise ValueError(
                    f"{c.id}/{perfil.id}: la matriz contradice dimensiones o capacidad de máquina."
                )
    for m in escenario.maquinas:
        if m.disco_inicial_id is not None and not any(
            c.maquina_id == m.id and c.disco_id == m.disco_inicial_id
            for c in escenario.configuraciones
        ):
            raise ValueError(f"{m.id}: disco inicial sin configuración de esa máquina.")
    clientes_por_pedido = {}
    for pieza in escenario.piezas:
        cliente = clientes_por_pedido.setdefault(pieza.pedido_id, pieza.cliente_id)
        if cliente != pieza.cliente_id:
            raise ValueError(f"{pieza.pedido_id}: pertenece a más de un cliente.")
        if not any(fuente_factible(escenario, pieza, f) for f in escenario.ofertas):
            raise ValueError(f"{pieza.id}: falta cobertura comercial factible.")
