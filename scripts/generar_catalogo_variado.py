"""Construye un escenario académico variado con identidades de material documentadas.

Las existencias, ofertas, dimensiones del escenario y precios son hipótesis,
no productos comerciales atribuidos a Hydro o nuevos dados Cuprum.
"""

import json
from copy import deepcopy
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos/planificacion"
FUENTES = [
    dict(
        id="MAT6063",
        title="Hydro: Alloy 6063, extruded products and tempers T5/T6",
        url="https://www.hydro.com/globalassets/01-products--services/extruded-profiles/americas/ena-resources/alloy-data-sheets/hydro_2026_data_sheet_6063-rev-062026.pdf",
    ),
    dict(
        id="MAT6060",
        title="Hydro: EN AW-6060, extruded products, T5/T6, revisión 03/2023",
        url="https://www.hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/hydro-en-aw-6060.pdf",
    ),
    dict(
        id="MAT6005A",
        title="Hydro: EN AW-6005A, hollow profiles T6, revisión 03/2023",
        url="https://www.hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/hydro-en-aw-6005a.pdf",
    ),
    dict(
        id="MAT6082",
        title="Hydro: EN AW-6082, hollow profiles T6, revisión 03/2023",
        url="https://www.hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/hydro-en-aw-6082.pdf",
    ),
]
# Los coeficientes solo generan precios simulados; no representan una escala técnica.
MATERIALES = [
    ("6061", "T6", "S01", "1.00"),
    ("6063", "T5", "MAT6063", "0.88"),
    ("6063", "T6", "MAT6063", "0.94"),
    ("6060", "T5", "MAT6060", "0.84"),
    ("6060", "T6", "MAT6060", "0.89"),
    ("6005A", "T6", "MAT6005A", "1.06"),
    ("6082", "T6", "MAT6082", "1.12"),
]


def centavos(valor):
    return int((valor * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def construir_catalogo():
    base = json.loads((DATOS / "catalogo_base.json").read_text())
    escenario = deepcopy(base)
    escenario["descripcion"] = (
        "Escenario académico variado: siete materiales, geometrías nominales y compras/precios/stock simulados."
    )
    escenario["materiales"] = [
        dict(id=f"{a}-{t}", aleacion=a, temple=t, fuentes=[f]) for a, t, f, _ in MATERIALES
    ]
    escenario["compatibilidad_materiales"] = []
    origenes = ["P02", "P06", "P10", "P15"]
    perfiles = {p["id"]: p for p in base["perfiles"]}
    escenario["perfiles"] = deepcopy(base["perfiles"])
    perfiles_simulados = []
    for i, ident in enumerate(origenes, 1):
        p = deepcopy(perfiles[ident])
        p.update(
            id=f"G{i:02d}",
            fabricante="Escenario académico",
            referencia=f"SIM-G{i:02d}",
            fuentes=["S01"],
        )
        perfiles_simulados.append(p)
        escenario["perfiles"].append(p)
    for c in escenario["configuraciones"]:
        c["perfiles_compatibles"] = c["perfiles_compatibles"] + [
            f"G{i:02d}" for i, ident in enumerate(origenes, 1) if ident in c["perfiles_compatibles"]
        ]
        c["materiales_compatibles"] = [m["id"] for m in escenario["materiales"]]
        c["fuentes"] = list(dict.fromkeys(c["fuentes"] + [f["id"] for f in FUENTES]))
    escenario["inventario"] = deepcopy(base["inventario"])
    escenario["ofertas"] = deepcopy(base["ofertas"])
    escenario["piezas"] = deepcopy(base["piezas"])
    for j, (aleacion, temple, _, factor_material) in enumerate(MATERIALES):
        material = f"{aleacion}-{temple}"
        for i, p in enumerate(perfiles_simulados):
            ancho, alto, pared = (Decimal(str(p[k])) for k in ("ancho_mm", "altura_mm", "pared_mm"))
            area = (
                ancho * alto - (ancho - 2 * pared) * (alto - 2 * pared)
                if p["seccion"] != "redondo"
                else Decimal("3.141592653589793238462643383")
                * (alto**2 - (alto - 2 * pared) ** 2)
                / 4
            )
            b = Decimal("0.20") * area * Decimal(factor_material)
            for longitud, factor in [(3000, "1.00"), (4000, "0.97"), (6000, "0.94")]:
                escenario["ofertas"].append(
                    dict(
                        id=f"V-{p['id']}-{material}-{longitud}",
                        perfil_id=p["id"],
                        material_id=material,
                        longitud_mm=longitud,
                        precio_centavos=centavos(b * Decimal(longitud) / 1000 * Decimal(factor)),
                    )
                )
            if (i + j) % 2 == 0:
                escenario["inventario"].append(
                    dict(
                        id=f"I-{p['id']}-{material}-1",
                        perfil_id=p["id"],
                        material_id=material,
                        longitud_mm=4000,
                    )
                )
        for k in range(2):
            perfil = perfiles_simulados[(j + k) % 4]
            escenario["piezas"].append(
                dict(
                    id=f"P-{j + 1:02d}-{k + 1}",
                    pedido_id=f"PED-{j + 1:02d}",
                    cliente_id=f"CLI-{j + 1:02d}",
                    perfil_id=perfil["id"],
                    material_id=material,
                    longitud_mm=(1200 + 100 * (j % 3)) if k == 0 else (1800 + 100 * (j % 2)),
                    precio_venta_centavos=24000 + 1000 * j + 500 * k,
                )
            )
    escenario["procedencia"]["documento"] = (
        "Base variada del proyecto: geometrías y condiciones comerciales académicas; materiales documentados."
    )
    escenario["procedencia"]["fuentes"] += FUENTES
    escenario["procedencia"]["supuestos"] = [
        "Siete combinaciones de aleación/temple documentadas. No se autoriza sustitución cruzada para el uso final.",
        "G01-G04 son geometrías nominales del escenario inspiradas en P02/P06/P10/P15; no son nuevos productos Cuprum ni ofertas de Hydro.",
        "Las fichas Hydro acreditan las identidades y familias de extrusión; no existencias locales ni estos precios o SKU simulados.",
        "Material/configuración: aplicación genérica a aluminio de los discos más geometría y montaje. Inferencia del modelo, no homologación por aleación ni dato de productividad.",
        "Avances y tiempos equivalentes se mantienen iguales por configuración; no se inventan factores de velocidad por aleación.",
        "Stock finito de 46 barras completas (32 del escenario base y 14 del escenario ampliado). Ofertas comerciales ilimitadas en 3000/4000/6000 mm.",
        "Precios: 0.20 × área nominal × coeficiente simulado por material × metros × factor de presentación; redondeo a centavos.",
        "Coeficientes simulados: " + ", ".join(f"{a}-{t}={c}" for a, t, _, c in MATERIALES),
        "La matriz identidad de materiales impide mezclar temples incluso cuando perfil y medida coinciden.",
    ]
    return escenario


if __name__ == "__main__":
    destino = DATOS / "catalogo_variado.json"
    destino.write_text(json.dumps(construir_catalogo(), ensure_ascii=False, indent=2) + "\n")
