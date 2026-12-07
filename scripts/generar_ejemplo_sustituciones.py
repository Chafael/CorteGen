"""Alternativas autorizadas por clientes ficticios del ejemplo, no equivalencias industriales."""

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos/planificacion"
PARES = [
    ("6060-T5", "6060-T6"),
    ("6063-T5", "6063-T6"),
    ("6060-T5", "6063-T5"),
    ("6060-T5", "6063-T6"),
    ("6060-T6", "6063-T6"),
]


def construir_ejemplo():
    base = json.loads((DATOS / "catalogo_variado.json").read_text())
    base["descripcion"] = (
        "Ejemplo académico: piezas decorativas no estructurales con alternativas de material aceptadas por los clientes ficticios."
    )
    # Incluye los IDs que utiliza el generador (máximo 20 pedidos) y el lote inicial.
    pedidos = ["PED-A", "PED-B"] + [f"PED-{i:02d}" for i in range(1, 21)]
    base["compatibilidad_materiales"] = [
        dict(
            requerido_id=r,
            disponible_id=d,
            tipo="supuesto_academico",
            pedidos=pedidos,
            fuentes=[],
            fundamento="En este caso didáctico, el cliente acepta explícitamente esta alternativa para piezas decorativas sin función estructural. No se infiere equivalencia por resistencia, temple ni número de aleación.",
            autorizacion="AC-EJEMPLO-01: aceptación ficticia del cliente para esta simulación, condicionada a misma geometría y longitud; no aplicable a pedidos ajenos al ejemplo.",
        )
        for r, d in PARES
    ]
    base["procedencia"]["documento"] = (
        "Ejemplo con alternativas de material autorizadas; parte del catálogo variado y conserva todas sus fichas."
    )
    base["procedencia"]["supuestos"] = [
        n
        for n in base["procedencia"]["supuestos"]
        if "No se autoriza sustitución cruzada" not in n and "matriz identidad" not in n
    ]
    base["procedencia"]["supuestos"].insert(
        0,
        "Cinco sustituciones direccionales autorizadas como supuesto académico AC-EJEMPLO-01 para clientes ficticios de pedidos PED-A/B y PED-01..PED-20. No son equivalencias declaradas por fabricantes.",
    )
    base["procedencia"]["supuestos"].insert(
        1,
        "Las fichas oficiales acreditan materiales y herramientas, no estas autorizaciones ficticias de uso final. Pedidos fuera del alcance conservan coincidencia exacta salvo otra regla documentada.",
    )
    # Un stock escaso del temple pedido y stock compatible bajo autorización facilitan
    # observar reutilización/sustitución sin modificar precios ni preferencias del AG.
    base["inventario"] = [
        b
        for b in base["inventario"]
        if not (b["perfil_id"].startswith("G") and b["material_id"] in {"6060-T5", "6063-T5"})
    ]
    return base


if __name__ == "__main__":
    (DATOS / "ejemplo_sustituciones.json").write_text(
        json.dumps(construir_ejemplo(), ensure_ascii=False, indent=2) + "\n"
    )
