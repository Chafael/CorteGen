"""Reglas del taller alrededor de un pedido ya cotizado.

- Qué significa cada calidad de aluminio, en palabras sencillas.
- Qué sobrantes deja un plan (se le entregan al cliente porque pagó esas barras).
- Dónde sale una pieza que el cliente agrega después de aceptar: de un sobrante si
  cabe (se cobra solo la pieza) o de una barra nueva completa (se cobra la barra).
- Cuántos retazos del almacén consume un plan aceptado.
"""
from __future__ import annotations

from .modelo import Problema, cabe
from .plan import Plan

# Explicación de las aleaciones más comunes en perfiles extruidos. La resistencia es la fluencia mínima
# (MPa) que piden las normas ASTM B221 y B241: cuánta fuerza aguanta antes de deformarse.
# T5 = enfriado y envejecido en horno; T6 = tratamiento térmico completo, que lo hace más resistente.
CALIDADES = {
    "6063-T5": {"nombre": "Estándar", "fluencia_mpa": 110,
                "uso": "Ventanas, puertas, canceles y barandales. La más común, con el mejor acabado y la más barata."},
    "6063-T6": {"nombre": "Estándar templado", "fluencia_mpa": 172,
                "uso": "La misma aleación con el temple completo: más firme. Ventanería grande y marcos que reciben golpes."},
    "6005-T5": {"nombre": "Semiestructural", "fluencia_mpa": 241,
                "uso": "Entre la estándar y la estructural: escaleras, rieles y perfiles que cargan algo de peso."},
    "6061-T6": {"nombre": "Estructural", "fluencia_mpa": 241,
                "uso": "Estructuras, remolques y piezas que cargan peso. Más del doble de resistente que la estándar."},
    "6082-T6": {"nombre": "Estructural alta", "fluencia_mpa": 262,
                "uso": "La más resistente de esta familia: estructuras pesadas, andamios y transporte."},
}
FLUENCIA_MAXIMA = max(c["fluencia_mpa"] for c in CALIDADES.values())


def describir_calidad(aleacion: str, nivel: int, nivel_maximo: int) -> dict:
    """Nombre sencillo, uso y resistencia relativa (0 a 1) de una aleación."""
    conocida = CALIDADES.get(aleacion)
    if conocida:
        return {"aleacion": aleacion, "nivel": nivel, "nombre": conocida["nombre"], "uso": conocida["uso"],
                "fluencia_mpa": conocida["fluencia_mpa"], "resistencia": conocida["fluencia_mpa"] / FLUENCIA_MAXIMA}
    return {"aleacion": aleacion, "nivel": nivel, "nombre": f"Nivel {nivel}", "uso": "Calidad registrada en el almacén.",
            "fluencia_mpa": None, "resistencia": nivel / nivel_maximo if nivel_maximo else 1.0}


def sobrantes_del_plan(plan: Plan) -> list[dict]:
    """Un renglón por barra que termina con sobrante."""
    return [
        {"barra": b.id_barra, "perfil": b.fuente.perfil, "aleacion": b.fuente.aleacion,
         "nivel": b.fuente.nivel, "largo_mm": b.sobrante_mm}
        for b in plan.barras if b.sobrante_mm > 0
    ]


def ubicar_piezas_extra(problema: Problema, sobrantes: list[dict], perfil: str, aleacion_minima: str,
                        medida_mm: int, cantidad: int, precio_pieza_centavos: int) -> dict:
    """Decide de dónde sale cada pieza agregada y cuánto se cobra.

    Primero busca el sobrante compatible más chico donde quepa (así no se desperdician
    los grandes). Si ninguno sirve, compra la barra compatible más barata donde quepa y
    se cobra completa; lo que sobre de esa barra queda disponible para las siguientes
    piezas y también es del cliente. No modifica `sobrantes`: devuelve la lista nueva.
    """
    if aleacion_minima not in problema.materiales:
        return {"ok": False, "motivo": f"La calidad {aleacion_minima} no está en el almacén."}
    nivel_minimo = problema.materiales[aleacion_minima]
    k = problema.perdida_corte_mm
    restantes = [dict(s) for s in sobrantes]
    siguiente_barra = max([s["barra"] for s in restantes] + [len(restantes)], default=0) + 1
    movimientos, cargo = [], 0

    def compatible(perfil_f, nivel_f, largo):
        return perfil_f == perfil and nivel_f >= nivel_minimo and cabe(medida_mm, largo, k)

    for _ in range(cantidad):
        utiles = [s for s in restantes if compatible(s["perfil"], s["nivel"], s["largo_mm"])]
        if utiles:
            s = min(utiles, key=lambda x: x["largo_mm"])
            s["largo_mm"] = 0 if medida_mm == s["largo_mm"] else s["largo_mm"] - medida_mm - k
            movimientos.append({"de": f"del sobrante de la barra {s['barra']}", "cobro_centavos": precio_pieza_centavos})
            cargo += precio_pieza_centavos
            continue
        compras = [f for f in problema.compras if compatible(f.perfil, f.nivel, f.longitud_mm)]
        if not compras:
            return {"ok": False, "motivo": f"No hay barra de {perfil} de calidad {aleacion_minima} o mejor "
                                           f"donde quepan {medida_mm} mm."}
        fuente = min(compras, key=lambda f: (f.precio_centavos, f.longitud_mm))
        largo = 0 if medida_mm == fuente.longitud_mm else fuente.longitud_mm - medida_mm - k
        restantes.append({"barra": siguiente_barra, "perfil": fuente.perfil, "aleacion": fuente.aleacion,
                          "nivel": fuente.nivel, "largo_mm": largo})
        movimientos.append({"de": f"de una barra nueva {fuente.id} ({fuente.longitud_mm} mm), que se cobra completa",
                            "cobro_centavos": fuente.precio_centavos})
        cargo += fuente.precio_centavos
        siguiente_barra += 1

    return {"ok": True, "movimientos": movimientos, "cargo_centavos": cargo,
            "sobrantes": [s for s in restantes if s["largo_mm"] > 0]}


def retazos_usados(plan: Plan) -> dict[str, int]:
    """Cuántas piezas de cada retazo del almacén usa el plan."""
    usados: dict[str, int] = {}
    for barra in plan.barras:
        if barra.fuente.es_inventario:
            usados[barra.fuente.id] = usados.get(barra.fuente.id, 0) + 1
    return usados
