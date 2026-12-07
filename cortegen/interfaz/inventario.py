"""Conversión del editor de existencias en barras físicas completas."""

from cortegen.planificacion.dominio import BarraInventario
from cortegen.planificacion.unidades import decimal_finito, identificador, longitud_cmm


def filas_inventario(escenario):
    return [
        dict(
            id=b.id,
            perfil=b.perfil_id,
            longitud_mm=b.longitud_cmm / 100,
            cantidad=1,
            material=b.material_id,
        )
        for b in escenario.inventario
    ]


def barras_desde_filas(escenario, filas):
    barras = []
    perfiles = {p.id for p in escenario.perfiles}
    materiales = {m.id for m in escenario.materiales}
    ids = {o.id for o in escenario.ofertas}
    for numero, fila in enumerate(filas, 1):
        try:
            identificador(fila["id"], "ID de inventario")
            cantidad = decimal_finito(fila["cantidad"], "cantidad")
            if cantidad < 1 or cantidad != cantidad.to_integral_value():
                raise ValueError("La cantidad debe ser un entero positivo.")
            if fila["perfil"] not in perfiles:
                raise ValueError("Perfil desconocido.")
            if fila["material"] not in materiales:
                raise ValueError("Material desconocido.")
            for unidad in range(1, int(cantidad) + 1):
                id_barra = fila["id"] if cantidad == 1 else f"{fila['id']}-U{unidad:04d}"
                barra = BarraInventario(
                    id_barra,
                    fila["perfil"],
                    longitud_cmm(fila["longitud_mm"]),
                    fila["material"],
                )
                if barra.id in ids:
                    raise ValueError("ID repetido entre barras o con el catálogo de compras.")
                ids.add(barra.id)
                barras.append(barra)
        except (ValueError, KeyError) as exc:
            raise ValueError(f"Inventario, fila {numero}: {exc}") from exc
    return tuple(barras)
