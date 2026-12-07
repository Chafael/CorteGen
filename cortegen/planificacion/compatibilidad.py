"""Compatibilidad declarada más comprobaciones de material, geometría y montaje."""


def regla_material_aplicable(escenario, requerido_id, disponible_id, pedido_id=None):
    return next(
        (
            r
            for r in escenario.compatibilidad_materiales
            if r.requerido_id == requerido_id
            and r.disponible_id == disponible_id
            and (not r.pedidos or pedido_id in r.pedidos)
        ),
        None,
    )


def material_compatible(escenario, requerido_id, disponible_id, pedido_id=None):
    return (
        requerido_id == disponible_id
        or regla_material_aplicable(escenario, requerido_id, disponible_id, pedido_id) is not None
    )


def perfil_en_maquina(perfil, maquina):
    if not maquina.modelo:
        return True  # máquina abstracta de un ejemplo didáctico, sin ficha industrial
    if perfil.seccion == "idealizada" or perfil.ancho_mm is None:
        return False
    ancho, alto = perfil.ancho_mm, perfil.altura_mm
    if ancho < maquina.ancho_min_mm or alto < maquina.altura_min_mm:
        return False
    if perfil.seccion == "redondo":
        return maquina.admite_redondos and 0 < alto <= maquina.redondo_max_mm
    if perfil.seccion == "cuadrado" and maquina.cuadrado_max_mm:
        return alto <= maquina.cuadrado_max_mm
    return 0 < ancho <= maquina.ancho_max_mm and 0 < alto <= maquina.altura_max_mm


def montaje_compatible(escenario, configuracion):
    maquina = next(m for m in escenario.maquinas if m.id == configuracion.maquina_id)
    if not escenario.discos:
        return not maquina.modelo and configuracion.rpm == 0
    disco = next((d for d in escenario.discos if d.id == configuracion.disco_id), None)
    if disco is None:
        return False
    return (
        disco.diametro_mm == maquina.diametro_mm
        and disco.eje_mm == maquina.eje_mm
        and 0 < configuracion.rpm == maquina.rpm <= disco.rpm_maximas
        and configuracion.kerf_cmm == disco.kerf_cmm
    )


def ficha_perfil(perfil):
    if perfil.seccion == "idealizada":
        return f"{perfil.id} · sección didáctica · altura {perfil.altura_mm} mm"
    dimensiones = (
        f"Ø{perfil.altura_mm}"
        if perfil.seccion == "redondo"
        else f"{perfil.ancho_mm} × {perfil.altura_mm}"
    )
    return f"{perfil.id} · {perfil.seccion} {dimensiones} mm · pared {perfil.pared_mm} mm"
