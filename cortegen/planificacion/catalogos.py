"""Fichas documentales inmutables; no son genes ni una jerarquía de calidad."""

from dataclasses import dataclass
from decimal import Decimal
from urllib.parse import urlparse

from .unidades import decimal_finito, entero, identificador


@dataclass(frozen=True)
class FuenteDocumental:
    id: str
    title: str
    url: str

    def __post_init__(self):
        identificador(self.id)
        identificador(self.title, "título de fuente")
        if urlparse(self.url).scheme not in {"https", "http"} or not urlparse(self.url).netloc:
            raise ValueError("La fuente documental debe tener una URL HTTP(S).")


@dataclass(frozen=True)
class Procedencia:
    naturaleza: str = "Escenario académico, no validación industrial"
    documento: str = "Escenario didáctico"
    perfiles_y_configuraciones: str = ""
    precios_y_tiempos: str = "Supuestos académicos"
    fuentes: tuple[FuenteDocumental, ...] = ()
    supuestos: tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.fuentes, tuple) or any(
            not isinstance(f, FuenteDocumental) for f in self.fuentes
        ):
            raise ValueError("La procedencia requiere fuentes documentales inmutables.")
        if not isinstance(self.supuestos, tuple) or any(
            not isinstance(v, str) for v in self.supuestos
        ):
            raise ValueError("Los supuestos deben ser textos inmutables.")


@dataclass(frozen=True)
class Material:
    id: str
    aleacion: str
    temple: str
    fuentes: frozenset[str] = frozenset()

    def __post_init__(self):
        for nombre in ("id", "aleacion", "temple"):
            identificador(getattr(self, nombre), nombre)
        validar_fuentes(self.fuentes)


@dataclass(frozen=True)
class CompatibilidadMaterial:
    requerido_id: str
    disponible_id: str
    fundamento: str
    fuentes: frozenset[str]
    tipo: str = "documentada"
    pedidos: frozenset[str] = frozenset()
    autorizacion: str = ""

    def __post_init__(self):
        for nombre in ("requerido_id", "disponible_id", "fundamento"):
            identificador(getattr(self, nombre), nombre)
        validar_fuentes(self.fuentes)
        if self.tipo not in {"documentada", "supuesto_academico"}:
            raise ValueError("Tipo de autorización de material desconocido.")
        if not isinstance(self.pedidos, frozenset):
            raise ValueError("Los pedidos autorizados deben ser frozenset.")
        for pedido in self.pedidos:
            identificador(pedido, "pedido autorizado")
        if self.tipo == "documentada" and not self.fuentes:
            raise ValueError("Una sustitución requiere fuentes y fundamento explícitos.")
        if self.tipo == "supuesto_academico":
            if not self.pedidos:
                raise ValueError("El supuesto académico exige delimitar pedidos autorizados.")
            identificador(self.autorizacion, "autorización académica explícita")


@dataclass(frozen=True)
class Disco:
    id: str
    sku: str
    diametro_mm: Decimal
    eje_mm: Decimal
    dientes: int
    kerf_cmm: int
    rpm_maximas: int
    uso_material: str
    fuentes: frozenset[str] = frozenset()

    def __post_init__(self):
        identificador(self.id)
        identificador(self.sku, "SKU")
        for nombre in ("diametro_mm", "eje_mm"):
            valor = decimal_finito(getattr(self, nombre), nombre)
            if valor <= 0:
                raise ValueError(f"{nombre} debe ser positivo.")
            object.__setattr__(self, nombre, valor)
        for nombre in ("dientes", "kerf_cmm", "rpm_maximas"):
            entero(getattr(self, nombre), nombre, 1)
        validar_fuentes(self.fuentes)


def validar_fuentes(valores):
    if not isinstance(valores, frozenset):
        raise ValueError("Las fuentes deben ser frozenset inmutable.")
    for valor in valores:
        identificador(valor, "fuente documental")


MATERIALES_LEGACY = (Material("6061-T6", "6061", "T6"),)
