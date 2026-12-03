"""Función de aptitud y rangos de valores de cada variable.

Los tres objetivos se minimizan, así que cada uno entra con su inversa,
1/(1 + x), y la aptitud es el producto de los tres factores:

    A = 1/(1 + C/C_ref) * 1/(1 + F/F_ref) * 1/(1 + T/T_ref)

El 1 del denominador evita dividir entre cero. Cada objetivo se divide antes
entre el valor que logra la regla sencilla (First Fit Decreasing) en el mismo
pedido, para que los tres pesen lo mismo: un 10 % de ahorro en costo cuenta
igual que un 10 % de ahorro en tiempo, sin inventar cuánto vale un segundo.

Propiedad útil: si un plan domina a otro, su aptitud es mayor, porque cada
factor baja cuando su objetivo sube. La aptitud nunca contradice la dominancia.
"""
from __future__ import annotations

from .modelo import Problema
from .referencias import first_fit_decreasing


def referencias_aptitud(problema: Problema) -> tuple[int, int, int]:
    """Valores de normalización (C_ref, F_ref, T_ref), tomados del plan FFD.

    Si FFD logra cero en un objetivo (por ejemplo, todo sale de retazos y no se
    compra nada) se usa una unidad natural: el precio de la barra comercial más
    barata o un tramo.
    """
    costo, sobrantes, tiempo = first_fit_decreasing(problema).objetivos
    if costo == 0:
        costo = min(f.precio_centavos for f in problema.compras)
    return (costo, max(sobrantes, 1), tiempo)


def aptitud(objetivos: tuple, referencias: tuple) -> float:
    resultado = 1.0
    for valor, referencia in zip(objetivos, referencias):
        resultado *= 1 / (1 + valor / referencia)
    return resultado


def rangos(problema: Problema) -> list[dict]:
    """Rango de valores válidos de cada variable para el problema cargado."""
    n = problema.n
    aptitud_ffd = aptitud(first_fit_decreasing(problema).objetivos, referencias_aptitud(problema))
    peor_costo = sum(max(f.precio_centavos for f in c) for c in problema.candidatas)
    ciclo = problema.t_carga_ms + problema.t_corte_ms + problema.t_ajuste_ms
    return [
        {"Variable": "p_i (orden)", "Tipo": "decisión", "Mínimo": "0", "Máximo": "menor que 1",
         "Cantidad": f"{n} (una por pieza)"},
        {"Variable": "a_i (barra)", "Tipo": "decisión", "Mínimo": "0", "Máximo": "menor que 1",
         "Cantidad": f"{n} (una por pieza)"},
        {"Variable": "m_i (material)", "Tipo": "decisión", "Mínimo": "0", "Máximo": "menor que 1",
         "Cantidad": f"{n} (una por pieza)"},
        {"Variable": "s_i (presentación)", "Tipo": "decisión", "Mínimo": "0", "Máximo": "menor que 1",
         "Cantidad": f"{n} (una por pieza)"},
        {"Variable": "C (costo de material)", "Tipo": "a optimizar", "Mínimo": "$0.00 (todo de retazos)",
         "Máximo": f"${peor_costo / 100:,.2f} (cada pieza en su barra más cara)", "Cantidad": "1"},
        {"Variable": "F (sobrantes)", "Tipo": "a optimizar", "Mínimo": "0 tramos",
         "Máximo": f"{n} tramos (uno por pieza)", "Cantidad": "1"},
        {"Variable": "T (tiempo operativo)", "Tipo": "a optimizar", "Mínimo": f"{problema.t_carga_ms / 1000:g} s (una barra)",
         "Máximo": f"{n * ciclo / 1000:g} s (cada pieza en su barra)", "Cantidad": "1"},
        {"Variable": "A (aptitud)", "Tipo": "aptitud", "Mínimo": "mayor que 0", "Máximo": "menor que 1",
         "Cantidad": f"1 (el plan FFD vale {aptitud_ffd:.3f})"},
    ]
