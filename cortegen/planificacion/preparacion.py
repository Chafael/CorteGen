"""Datos de consulta por ejecución; no se comparte estado entre individuos."""

from functools import lru_cache

from .compatibilidad import material_compatible, perfil_en_maquina
from .reglas import tiempo_corte_ms, validar_escenario


class ContextoPlanificacion:
    """Valida una vez e indexa opciones fijas, conservando su orden por ID.

    Solo se memorizan consultas puras de factibilidad. Barras abiertas, stock,
    estaciones y eventos siguen perteneciendo a cada decodificación.
    """

    def __init__(self, escenario):
        validar_escenario(escenario)
        self.escenario = escenario
        self.perfiles = {p.id: p for p in escenario.perfiles}
        self.piezas = {p.id: p for p in escenario.piezas}
        self.fuentes = {f.id: f for f in escenario.inventario + escenario.ofertas}
        self.precios = {f.id: f.precio_centavos for f in escenario.ofertas}
        maquinas = {m.id: m for m in escenario.maquinas}
        configuraciones = tuple(sorted(escenario.configuraciones, key=lambda c: c.id))
        self.tiempos = {
            (p.id, c.id): tiempo_corte_ms(p, c, escenario)
            for p in escenario.perfiles
            for c in configuraciones
            if p.id in c.perfiles_compatibles
        }
        self.materiales = {}
        self.opciones = {}
        for pieza in escenario.piezas:
            self.materiales[pieza.id] = frozenset(
                m.id
                for m in escenario.materiales
                if material_compatible(escenario, pieza.material_id, m.id, pieza.pedido_id)
            )
            perfil = self.perfiles[pieza.perfil_id]
            for material in self.materiales[pieza.id]:
                self.opciones[pieza.id, material] = tuple(
                    (c, max(c.entrada_minima_cmm, maquinas[c.maquina_id].entrada_minima_cmm))
                    for c in configuraciones
                    if c.habilitada
                    and maquinas[c.maquina_id].habilitada
                    and pieza.perfil_id in c.perfiles_compatibles
                    and material in c.materiales_compatibles
                    and perfil_en_maquina(perfil, maquinas[c.maquina_id])
                    and perfil.accesorios_requeridos <= escenario.accesorios
                    and c.accesorios_requeridos <= escenario.accesorios
                    and pieza.longitud_cmm
                    >= max(c.pieza_minima_cmm, maquinas[c.maquina_id].pieza_minima_cmm)
                )
        # Caché acotada y local: jamás invalida otra ejecución ni crece sin límite.
        self.configuraciones = lru_cache(maxsize=16384)(self._configuraciones)
        fuentes = tuple(sorted(self.fuentes.values(), key=lambda f: f.id))
        self.completas = {
            p.id: tuple(f for f in fuentes if self.fuente_factible(p, f, f.longitud_cmm))
            for p in escenario.piezas
        }

    def comprobar_escenario(self, escenario):
        if escenario is not self.escenario:
            raise ValueError("El contexto pertenece a otro escenario; vuelve a prepararlo.")

    def _configuraciones(self, pieza_id, material, restante):
        pieza = self.piezas[pieza_id]
        if pieza.longitud_cmm >= restante:
            return ()
        return tuple(
            c
            for c, minimo in self.opciones.get((pieza_id, material), ())
            if restante >= minimo and pieza.longitud_cmm + c.kerf_cmm <= restante
        )

    def fuente_factible(self, pieza, fuente, restante):
        return (
            fuente.perfil_id == pieza.perfil_id
            and fuente.material_id in self.materiales[pieza.id]
            and (
                pieza.longitud_cmm == restante
                or bool(self.configuraciones(pieza.id, fuente.material_id, restante))
            )
        )


def preparar_escenario(escenario, contexto=None):
    if contexto is None:
        return ContextoPlanificacion(escenario)
    contexto.comprobar_escenario(escenario)
    return contexto
