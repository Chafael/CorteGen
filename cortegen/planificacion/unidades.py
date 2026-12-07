"""Conversiones explícitas: longitud en centésimas de mm y tiempo en ms."""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation


def decimal_finito(valor, nombre: str) -> Decimal:
    if isinstance(valor, bool):
        raise ValueError(f"{nombre}: no se admiten booleanos.")
    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"{nombre}: debe ser numérico.") from exc
    if not numero.is_finite():
        raise ValueError(f"{nombre}: debe ser finito.")
    return numero


def longitud_cmm(mm) -> int:
    """No redondea longitudes: 1.70 mm son 170 unidades; 1.701 se rechaza."""
    valor = decimal_finito(mm, "longitud") * 100
    if valor < 0 or valor != valor.to_integral_value():
        raise ValueError("Longitud no negativa, con máximo dos decimales en mm.")
    return int(valor)


def milisegundos(segundos: Decimal) -> int:
    valor = decimal_finito(segundos, "tiempo")
    if valor < 0:
        raise ValueError("El tiempo no puede ser negativo.")
    return int((valor * 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def entero(valor, nombre: str, minimo: int = 0) -> None:
    if type(valor) is not int or valor < minimo:
        raise ValueError(f"{nombre}: debe ser entero mayor o igual a {minimo}.")


def identificador(valor, nombre: str = "ID") -> None:
    if not isinstance(valor, str) or not valor or valor != valor.strip():
        raise ValueError(f"{nombre}: texto no vacío, sin espacios en los extremos.")
