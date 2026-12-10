# CorteGen

Planificación conjunta de cortes de perfiles de aluminio mediante NSGA-II.
La app actual utiliza las cuatro claves reales **p/a/s/h**, el constructor por
configuraciones y la simulación de estaciones del modelo rectificado.

## Abrir la app

Desde la raíz del repositorio, con Python 3.10 o posterior:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Abre http://localhost:8501 si el navegador no se abre automáticamente.

La app abre **Ejemplo con sustituciones autorizadas**, con cinco alternativas
académicas aceptadas por los clientes ficticios del ejemplo. La matriz permite
consultar el alcance por pedido. **Catálogo variado** mantiene sus coincidencias
estrictas y se puede seleccionar en Base de conocimiento.

La navegación se divide en cinco pestañas:

| Pestaña | Uso |
| --- | --- |
| **Base de conocimiento** | Consulta perfiles, compras ilimitadas, herramientas, máquinas, compatibilidad y tiempos de referencia. Aquí también se elige o importa el escenario. |
| **Inventario** | Edita barras completas: ID/prefijo, perfil, longitud y cantidad. Cada unidad conserva una identidad física. |
| **Pedidos** | Captura las líneas del lote o genera varios pedidos de ejemplo. |
| **Configuración y ejecución** | Habilita herramientas, ajusta tiempos, parámetros del AG y tarifa. Revisa el resumen y pulsa **Optimizar lote**. |
| **Resultados** | Elige una alternativa y consulta sus distintas representaciones y descargas. |

El flujo habitual es **Pedidos → Configuración y ejecución → Resultados**;
las dos primeras pestañas se pueden consultar en cualquier momento. Cambiar de
pestaña conserva los datos de la sesión. Elegir otro escenario reemplaza las
entradas por las de ese escenario.

Resultados tiene seis subpestañas: **Resumen y alternativas**, **Plan de corte**,
**Visualización 3D**, **Operaciones y tiempos**, **Cotización** y **Evolución del AG**.
La última muestra la mejor, promedio y peor aptitud A de los candidatos
después de la mutación y antes de la poda de cada generación.
Para abrir el visor: **Resultados → Visualización 3D → Mostrar vista 3D**.

Modificar pedidos, inventario, herramientas o tiempos requiere otra búsqueda;
se ocultan los resultados anteriores con un aviso de entradas cambiadas.
Cambiar la tarifa recalcula la cotización sin ejecutar
el AG. Los parámetros iniciales son P=100, G=200, semilla=42; puedes reducirlos
para probar la interfaz.

La vista 3D descuenta el kerf de cada operación. Agrupa la representación por
barra y no reproduce los traslados, estaciones ni duraciones reales; el orden
operativo correcto aparece en la hoja de corte y la tabla de eventos.

## Materiales, fichas y cancelación

Pedidos e Inventario incluyen **material (aleación–temple)**. Las barras,
compras y remanentes conservan esa identidad; perfil y material se comprueban
por separado. **Catálogo variado** contiene: 6061-T6,
6063-T5, 6063-T6, 6060-T5, 6060-T6, 6005A-T6 y 6082-T6. Conserva los 16 perfiles
anteriores y añade cuatro geometrías académicas, con 132 ofertas ilimitadas,
46 barras completas y un lote de 18 piezas que utiliza los siete materiales.
La base documental original de 6061-T6 sigue disponible como Catálogo base.
No se autorizan sustituciones cruzadas sin fundamento específico.
Base de conocimiento muestra las fichas completas, matrices y fuentes.

La búsqueda deja disponible la navegación y el botón **Cancelar búsqueda**.
La cancelación conserva los planes completos de la última generación terminada.
Los resultados distinguen presupuesto solicitado y generaciones completadas.

Los JSON de ejecución y el Excel conservan material, fichas, supuestos y
fuentes; los eventos muestran el estado de disco y medida antes/después.
Importaciones antiguas sin material explícito deben completarlo antes de usarse.

Detalle y límites: [restauración del modelo](docs/RESTAURACION_MODELO.md) y
[base variada y fuentes](docs/BASE_VARIADA.md).

## Qué decide y qué compara

- **p:** orden de incorporación y ejecución de las piezas.
- **a:** reutilizar una barra abierta factible o incorporar otra.
- **s:** fuente completa de inventario o presentación comercial al abrir.
- **h:** configuración máquina/disco compatible con la fuente y pieza.

Se minimizan C (compra adicional), T (tiempo operativo simulado) y F
(fragmentación final: un punto por remanente largo y dos por pequeño).
NSGA-II utiliza rango de no dominación y distancia de amontonamiento para elegir
padres y supervivientes. No protege un máximo escalar de A durante
la evolución.

El archivo conserva planes completos no dominados encontrados durante toda la
búsqueda. **A = 1/(1+C/C_ref) × 1/(1+F/F_ref) × 1/(1+T/T_ref)** recomienda por su mayor valor sobre ese
archivo. Las otras dos opciones se eligen por separación normalizada, sin
rellenar con copias cuando se encuentran menos de tres planes físicos.

Las compras tienen disponibilidad ilimitada y cada unidad se cobra una vez. El
inventario inicial contiene barras completas limitadas. Los sobrantes aparecen
durante el plan y son reutilizables. Ningún plan ahorra entregando menos piezas.
Las referencias proceden de un plan FFD determinista y se fijan antes de crear la población y no se recalculan durante
la evolución. Todos los individuos parten del mismo inventario inicial.

Pérdidas, costos y eventos se comprueban en unidades exactas: centésimas de mm,
centavos y milisegundos. Catálogos y tiempos son datos intercambiables del
experimento; los avances, precios y tiempos supuestos no son mediciones de un
taller ni una validación industrial.

## Ejecutar por consola

Reproducir el individuo conocido de la guía:

```powershell
python -m cortegen.planificacion datos/planificacion/ejemplo_estudio.json
```

Buscar con el AG, por ejemplo con un presupuesto corto:

```powershell
python -m cortegen.planificacion datos/planificacion/catalogo_base.json --optimizar --poblacion 20 --generaciones 10
```

Repetir una ejecución exportada con su escenario, parámetros y semilla:

```powershell
python -m cortegen.planificacion cortegen_ejecucion.json --optimizar
```

La reproducción requiere la misma implementación y versión de Python. El tiempo
de cómputo se mide aparte y puede cambiar; no pertenece a T.

## Arquitectura

| Ruta | Responsabilidad |
| --- | --- |
| `app.py` | Entrada mínima de la app actual. |
| `cortegen/interfaz/` | Pantallas y figuras; invoca los casos de uso. |
| `cortegen/planificacion/dominio.py`, `reglas.py` | Datos y restricciones del modelo. |
| `constructor.py`, `simulacion.py`, `verificacion.py` | Construcción, estados y traza operativa. |
| `evaluacion.py` | C/T/F, referencias FFD y A posterior. |
| `evolucion.py`, `recomendacion.py` | NSGA-II, archivo completo y elección final. |
| `pedidos.py`, `salidas.py`, `entrada_json.py` | Adaptadores de pedidos, reportes y JSON. |
| `cortegen/operadores.py`, `dominancia.py` | Operadores y comparación reutilizables. |
| `datos/planificacion/` | Catálogo aprobado y ejemplos reproducibles. |
| `tests/planificacion/`, `tests/test_app_planificacion.py` | Pruebas del núcleo y de la app actual. |

El núcleo no depende de pandas, Streamlit ni Plotly. El estado mutable de barras
solo vive dentro de la simulación de un individuo. La interfaz no calcula
aptitudes, costos ni reglas de compatibilidad.

Detalles: [modelo y constructor](docs/PLANIFICACION.md) y
[algoritmo e interfaz](docs/AG_INTERFAZ.md).

## Pruebas

```powershell
python -m pytest -q
```

`openpyxl` forma parte de las dependencias para la exportación Excel y sus pruebas.
Los recorridos de prueba no constituyen una demostración de optimalidad ni una
comparación experimental de rendimiento.

## Código anterior

`app_anterior.py` conserva la interfaz anterior para consulta y regresión;
`tests/test_app.py` verifica esa versión. La aplicación vigente se abre con
`app.py`. Los módulos anteriores del taller, el protocolo y sus cifras quedan
como referencia histórica; no certifican el comportamiento del modelo nuevo.

## Protocolo del modelo vigente

```bash
python -m experimentos.protocolo_rectificado --piloto
python -m experimentos.protocolo_rectificado --sensibilidad
```

El piloto usa P=12/G=8 y 30 semillas en seis familias; el comando sin `--piloto`
usa P=100/G=200. NSGA-II y azar tienen el mismo presupuesto. La heurística y la
enumeración exacta pequeña utilizan también el modelo nuevo. No confundir este
protocolo con `experimentos.ejecutar_protocolo`, que conserva el modelo histórico.

## Rendimiento y ejemplo flexible

La preparación y las consultas repetidas se reutilizan durante una búsqueda,
sin cambiar el presupuesto ni las decisiones del AG. La población y el archivo
entregados se verifican; los planes externos siguen requiriendo verificación.

Se incluyen mediciones locales con20 pedidos/78 piezas y un ejemplo con cinco
sustituciones dirigidas autorizadas como **supuestos académicos por pedido**.
Los demás escenarios conservan sus reglas. Detalle, cifras y límites:
[optimización y alternativas](docs/OPTIMIZACION_Y_ALTERNATIVAS.md).
