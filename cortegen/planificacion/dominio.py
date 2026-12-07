"""Entidades inmutables del escenario y de los resultados, sin E/S ni azar.

Todos los largos y kerfs usan centésimas de mm (cmm); importes, centavos;
duraciones, milisegundos. Las dimensiones nominales de sección son Decimal.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

from .unidades import decimal_finito, entero, identificador


@dataclass(frozen=True)
class Perfil:
    id: str
    altura_mm: Decimal
    pared_mm: Decimal
    accesorios_requeridos: frozenset[str] = frozenset()

    def __post_init__(self):
        identificador(self.id)
        for nombre in ("altura_mm", "pared_mm"):
            valor = decimal_finito(getattr(self, nombre), nombre)
            if valor <= 0:
                raise ValueError(f"{nombre}: debe ser positivo.")
            object.__setattr__(self, nombre, valor)
        if not isinstance(self.accesorios_requeridos, frozenset):
            raise ValueError("Los accesorios del perfil deben ser frozenset.")
        for accesorio in self.accesorios_requeridos:
            identificador(accesorio, "accesorio del perfil")


@dataclass(frozen=True)
class Pieza:
    id: str
    pedido_id: str
    cliente_id: str
    perfil_id: str
    longitud_cmm: int
    precio_venta_centavos: int = 0

    def __post_init__(self):
        for nombre in ("id", "pedido_id", "cliente_id", "perfil_id"):
            identificador(getattr(self, nombre), nombre)
        entero(self.longitud_cmm, "longitud de pieza", 1)
        entero(self.precio_venta_centavos, "precio de venta")


@dataclass(frozen=True)
class BarraInventario:
    """Una unidad física completa; no una cantidad ni un remanente inicial."""

    id: str
    perfil_id: str
    longitud_cmm: int

    def __post_init__(self):
        identificador(self.id)
        identificador(self.perfil_id, "perfil")
        entero(self.longitud_cmm, "longitud de inventario", 1)


@dataclass(frozen=True)
class OfertaCompra:
    """Presentación siempre disponible. No tiene un campo de stock."""

    id: str
    perfil_id: str
    longitud_cmm: int
    precio_centavos: int

    def __post_init__(self):
        identificador(self.id)
        identificador(self.perfil_id, "perfil")
        entero(self.longitud_cmm, "longitud comercial", 1)
        entero(self.precio_centavos, "precio comercial", 1)


Fuente = BarraInventario | OfertaCompra


@dataclass(frozen=True)
class Maquina:
    id: str
    disco_inicial_id: str | None
    habilitada: bool = True

    def __post_init__(self):
        identificador(self.id)
        if self.disco_inicial_id is not None:
            identificador(self.disco_inicial_id, "disco inicial")
        if type(self.habilitada) is not bool:
            raise ValueError("habilitada debe ser un booleano.")


@dataclass(frozen=True)
class Configuracion:
    id: str
    maquina_id: str
    disco_id: str
    perfiles_compatibles: frozenset[str]
    kerf_cmm: int
    avance_mm_min: Decimal
    entrada_minima_cmm: int = 0
    pieza_minima_cmm: int = 0
    accesorios_requeridos: frozenset[str] = frozenset()
    habilitada: bool = True

    def __post_init__(self):
        for nombre in ("id", "maquina_id", "disco_id"):
            identificador(getattr(self, nombre), nombre)
        for nombre in ("perfiles_compatibles", "accesorios_requeridos"):
            valores = getattr(self, nombre)
            if not isinstance(valores, frozenset):
                raise ValueError(f"{nombre}: se requiere frozenset inmutable.")
            for valor in valores:
                identificador(valor, nombre)
        entero(self.kerf_cmm, "kerf", 1)
        entero(self.entrada_minima_cmm, "entrada mínima")
        entero(self.pieza_minima_cmm, "pieza mínima")
        avance = decimal_finito(self.avance_mm_min, "avance")
        if avance <= 0:
            raise ValueError("El avance debe ser positivo.")
        object.__setattr__(self, "avance_mm_min", avance)
        if type(self.habilitada) is not bool:
            raise ValueError("habilitada debe ser un booleano.")


@dataclass(frozen=True)
class Parametros:
    carga_ms: int = 20000
    recarga_ms: int = 20000
    ajuste_ms: int = 6000
    sujecion_ms: int = 8000
    traslado_ms: int = 25000
    cambio_disco_ms: int = 120000
    aproximacion_ms: int = 3000
    pared_referencia_mm: Decimal = Decimal("3.175")
    umbral_remanente_cmm: int = 30000
    penalizacion_largo: int = 1
    penalizacion_pequeno: int = 2

    def __post_init__(self):
        for nombre in (
            "carga_ms",
            "recarga_ms",
            "ajuste_ms",
            "sujecion_ms",
            "traslado_ms",
            "cambio_disco_ms",
            "aproximacion_ms",
        ):
            entero(getattr(self, nombre), nombre)
        entero(self.carga_ms, "carga_ms", 1)  # escala temporal positiva
        for nombre in ("umbral_remanente_cmm", "penalizacion_largo", "penalizacion_pequeno"):
            entero(getattr(self, nombre), nombre, 1)
        pared = decimal_finito(self.pared_referencia_mm, "pared de referencia")
        if pared <= 0:
            raise ValueError("La pared de referencia debe ser positiva.")
        object.__setattr__(self, "pared_referencia_mm", pared)


@dataclass(frozen=True)
class Escenario:
    perfiles: tuple[Perfil, ...]
    piezas: tuple[Pieza, ...]
    inventario: tuple[BarraInventario, ...]
    ofertas: tuple[OfertaCompra, ...]
    maquinas: tuple[Maquina, ...]
    configuraciones: tuple[Configuracion, ...]
    accesorios: frozenset[str] = frozenset()
    parametros: Parametros = field(default_factory=Parametros)


class TipoEvento(str, Enum):
    CARGA = "carga"
    RECARGA = "recarga"
    AJUSTE = "ajuste"
    SUJECION = "sujecion_liberacion"
    TRASLADO = "traslado"
    CAMBIO_DISCO = "cambio_disco"
    CORTE = "corte"
    ENTREGA_EXACTA = "entrega_exacta"


@dataclass(frozen=True)
class Evento:
    tipo: TipoEvento
    pieza_id: str
    barra_id: int
    maquina_id: str | None
    duracion_ms: int


@dataclass(frozen=True)
class Atencion:
    pieza_id: str
    barra_id: int
    configuracion_id: str | None
    restante_antes_cmm: int
    restante_despues_cmm: int


@dataclass(frozen=True)
class BarraPlan:
    id: int  # orden de apertura, independiente de los IDs comerciales
    fuente_id: str
    longitud_inicial_cmm: int
    restante_cmm: int


@dataclass(frozen=True)
class Plan:
    barras: tuple[BarraPlan, ...]
    atenciones: tuple[Atencion, ...]  # orden operativo global, sin reordenamiento
    eventos: tuple[Evento, ...]


@dataclass(frozen=True)
class Evaluacion:
    costo_centavos: int
    tiempo_ms: int
    fragmentacion: int

    def __post_init__(self):
        for nombre in ("costo_centavos", "tiempo_ms", "fragmentacion"):
            entero(getattr(self, nombre), nombre)

    @property
    def objetivos(self) -> tuple[int, int, int]:
        """Orden explícito (C,T,F); distinto del (C,F,T) del motor anterior."""
        return self.costo_centavos, self.tiempo_ms, self.fragmentacion


@dataclass(frozen=True)
class Referencias:
    costo_centavos: int
    tiempo_ms: int
    fragmentacion: int

    def __post_init__(self):
        for nombre in ("costo_centavos", "tiempo_ms", "fragmentacion"):
            entero(getattr(self, nombre), nombre, 1)
