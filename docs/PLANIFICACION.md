> Actualización: el esquema 1.1 restaura materiales y fichas técnicas. Ver
> [restauración y límites](RESTAURACION_MODELO.md) para compatibilidad,
> trazabilidad, cancelación y protocolo del modelo vigente.

# Modelo rectificado: constructor y evaluador

Este núcleo implementa el modelo de cortes acordado y alimenta el motor NSGA-II. Se puede ejecutar y verificar sin Streamlit, sin generar una
población y sin depender del motor anterior.

**Estado:** integrado con NSGA-II y la interfaz actual `app.py`. La búsqueda
utiliza rango y distancia; J recomienda después sobre planes completos
archivados. La interfaz previa se conserva en `app_anterior.py`, con pruebas de
regresión separadas. Consulta [AG e interfaz](AG_INTERFAZ.md) para el flujo actual.

## Ejecutar los ejemplos

Desde la raíz del repositorio, con Python 3.10 o posterior:

```bash
python -m cortegen.planificacion datos/planificacion/ejemplo_estudio.json
python -m cortegen.planificacion datos/planificacion/ejemplo_guia_v3.json
python -m cortegen.planificacion datos/planificacion/catalogo_base.json
```

El núcleo y estos comandos solo requieren la biblioteca estándar. Para las
pruebas y la aplicación original se utiliza `requirements.txt`.

La salida JSON muestra las piezas y sus pedidos, las fuentes, las longitudes
antes y después de cada atención, las configuraciones y todos los eventos. Los
importes son centavos MXN, las longitudes centésimas de mm y las duraciones ms.
`ag_ejecutado: false` evita confundir un cromosoma de referencia con una búsqueda
genética. El campo `esperado` de los ejemplos es información de estudio, no un
resultado que el programa copie ni una regla que altere la evaluación.

| Ejemplo | C en MXN | T en segundos | F | J |
| --- | ---: | ---: | ---: | ---: |
| PDF de estudio, plan mixto | 140.00 | 177.001 | 2 | 0.245362464024 |
| Guía técnica v3 | 350.00 | 257.266 | 2 | 0.228010721924 |

El primer ejemplo usa configuraciones hipotéticas para estudiar compensaciones.
El segundo usa P06, C01 y C02 del contrato anterior y confirma su cuenta numérica.
La actualización NSGA-II + J conserva esa cuenta de recomendación, pero cambia
los mecanismos de búsqueda, supervivencia y archivo: los criterios escalares
antiguos no se incorporan aquí.

## Arquitectura y dependencias

Se usan funciones y estructuras de datos explícitas. No hay un contenedor de
inyección, repositorios ficticios ni clases de servicio sin responsabilidad.

| Módulo | Responsabilidad |
| --- | --- |
| `dominio.py`, `unidades.py` | Entidades inmutables y unidades exactas. |
| `reglas.py` | Compatibilidad parametrizada, cobertura comercial y tiempo de corte. |
| `simulacion.py` | Transiciones de barra/estación y eventos, sobre estado local. |
| `constructor.py` | Caso de uso determinista que interpreta p/a/s/h. |
| `verificacion.py` | Integridad de recursos, piezas y reproducción de la traza. |
| `evaluacion.py` | C/T/F, referencias previas y puntuación J posterior. |
| `entrada_json.py` | Adaptador de entrada: JSON a entidades y conversión de unidades. |
| `__main__.py` | Entrada por consola y salida JSON. |

El dominio no importa Streamlit, pandas, Plotly ni el sistema de archivos. Los
datos de entrada no se modifican. La simulación mutable es local a cada llamada
del constructor; el plan devuelto vuelve a ser inmutable. El verificador
reproduce los eventos con las mismas reglas; por eso las pruebas también
comparan contra cuentas manuales independientes, no solo contra el verificador.

Ejemplo de uso desde Python:

```python
from cortegen.planificacion.constructor import decodificar
from cortegen.planificacion.entrada_json import (
    leer_documento, escenario_desde_dict, claves_desde_dict,
)
from cortegen.planificacion.evaluacion import (
    evaluar, calcular_referencias, puntuar,
)

datos = leer_documento("datos/planificacion/ejemplo_estudio.json")
escenario = escenario_desde_dict(datos)
claves = claves_desde_dict(datos, len(escenario.piezas))
referencias = calcular_referencias(escenario)  # una vez antes de evolucionar
plan = decodificar(escenario, claves)
resultado = evaluar(escenario, plan)
print(resultado.objetivos)  # (14000, 177001, 2), en orden C/T/F
print(puntuar(resultado, referencias))
```

`filas_desde_vector` convierte explícitamente un vector por filas de tamaño 4n
en n filas. No reutiliza la antigua interpretación por bloques p/a/material/
presentación. Las filas mantienen su asociación con los IDs originales, aunque
el orden operativo cambie por p.

## Reglas que comprueba el constructor

- Cada pieza se atiende una vez y conserva pedido, cliente, perfil y longitud.
- El inventario inicial contiene unidades físicas completas. Una unidad solo
  puede abrirse una vez. No hay entrada de remanentes iniciales.
- Cada oferta comercial es ilimitada: comprarla crea otra barra, cobra una vez
  su precio completo y no retira la oferta de las candidatas siguientes.
- El remanente es el estado de una barra abierta, no una segunda unidad que
  conserve también su longitud original.
- El orden es ascendente por `(p, ID_pieza)`. Barras abiertas: orden de apertura;
  fuentes completas y configuraciones: ID lexicográfico estable; NEW: al final.
- `floor(u*m)` interpreta cada elección. Se rechazan claves fuera de [0,1),
  booleanos, NaN, infinito y listas vacías. No hay clipping de genes incorrectos.
- s es condicional a NEW; h solo actúa si hay corte. Todos los genes se validan
  incluso cuando no actúan. Las listas no se ordenan por costo ni fitness.
- Se filtra una fuente si permite entrega exacta o al menos una configuración
  disponible. Después h elige entre configuraciones factibles de esa fuente.
- Un corte requiere `longitud + kerf <= restante`. Si la longitud coincide con
  el tramo, se entrega sin corte, kerf, ajuste ni sujeción ficticios.
- La cobertura comercial se comprueba antes de construir. Con compras
  ilimitadas, todo cromosoma válido de un escenario validado puede completarse.

Las compatibilidades perfil/configuración son datos ya aprobados del escenario.
La matriz debe corresponder a las dimensiones del perfil y al montaje de la
configuración; no se recalcula una homologación industrial a partir de tres
números. Se aplican además los mínimos de entrada/pieza, habilitación de máquina
y configuración y disponibilidad de accesorios. La entrega exacta evita los
requisitos de una operación de corte que no existe.

## Tiempo y objetivos

Un operario y eventos secuenciales. Cada estación conserva disco instalado,
medida y tramo colocado. Continuar el mismo tramo no repite la carga; regresar
a un tramo retirado exige recarga. Trasladar exige traslado más recarga, pero
no un cambio de disco automático. Cambiar disco conserva la medida en este
modelo. Recuperar un tramo exacto para entregarlo no desplaza otro tramo.

Valores base en ms: carga 20000, recarga 20000, ajuste 6000, sujeción/liberación
8000, traslado 25000 y cambio de disco 120000. Son parámetros, no constantes
repetidas por los módulos.

```text
t_corte_s = 3 + (60 * altura_mm / avance_mm_min) * (pared_mm / 3.175)
C = suma del precio completo de cada barra comprada
T = suma de duraciones de eventos
F = remanentes largos + 2 * remanentes pequeños
```

Cada evento se redondea al ms con mitad hacia arriba antes de sumar. Remanente
pequeño: `0 < R < 300 mm`; largo: `R >= 300 mm`; cero y barras sin abrir no
suman. Los tiempos de corte y avances son supuestos académicos, no mediciones
de fabricante. Viruta y remanentes se derivan de los cortes; no son genes ni
se agrega otro objetivo de viruta.

Las referencias se calculan del escenario antes de la población: C_ref suma el
mayor precio comercial individualmente factible para cada pieza; T_ref suma el
mayor corte factible desde fuentes completas más una envolvente de eventos;
F_ref es 2n con las penalizaciones base. Si se cambian parámetros, la envolvente
usa máximo(carga, recarga), un ajuste, una sujeción, un traslado y un cambio de
disco por pieza; F_ref usa la mayor penalización por barra. No se actualizan
referencias según individuos, FFD ni generaciones.

`puntuar` calcula J = .50 C/C_ref + .30 T/T_ref + .20 F/F_ref, a doce decimales.
No selecciona padres ni supervivientes. El futuro motor NSGA-II utilizará
dominancia y crowding; J servirá para la recomendación sobre el archivo.

## Datos de referencia y límites de este incremento

`catalogo_base.json` incorpora los 16 perfiles, 11 configuraciones, 48 ofertas
ilimitadas y 32 barras completas del snapshot aprobado. Conserva la matriz como
listas de perfiles admitidos y las fuentes documentales en `procedencia`.
Se distingue entre dimensiones/kerfs documentales y precios/avances simulados.
Los perfiles redondos requieren V-block; el escenario base dispone de él y de
los apoyos declarados. No se añaden marcas ni parámetros de fabricación nuevos.

El JSON usa `schema_version: "1.0"` propio de este adaptador; no es la versión
del algoritmo. Las longitudes de entrada llevan sufijo `_mm`; se convierten a
`_cmm` al entrar. Dinero y tiempos se reciben en centavos y ms. No admite campos
como stock comercial o tipo de remanente inicial. Cada elemento de `piezas` es
una pieza física; la expansión de cantidad de una línea pertenece al adaptador
de pedidos, que se conectará al migrar la aplicación.

La interfaz actual y el motor nuevo usan este contrato. Los ejemplos resueltos
comprueban el constructor; no demuestran rendimiento evolutivo. Las cifras del
protocolo anterior no se reutilizan para atribuir ventajas al nuevo modelo.

## Verificación

```bash
python -m pytest -q tests/planificacion
python -m pytest -q
```

Se comprueban los dos ejemplos resueltos, límites de precisión, entrega exacta,
kerf por configuración, estados de estaciones, cobertura comercial, compras
repetidas, alteraciones de planes y los límites de normalización. Además se
recorren 400 cromosomas del escenario de estudio y 60 de un lote con todos los
perfiles del catálogo; estos recorridos comprueban invariantes, no constituyen
una comparación experimental de algoritmos.
