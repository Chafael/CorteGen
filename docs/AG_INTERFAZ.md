> La preparación reutilizable y la verificación final del motor se describen
> en [rendimiento y alternativas](OPTIMIZACION_Y_ALTERNATIVAS.md). La evaluación
> pública de planes externos continúa reproduciendo su traza completa.

# Integración del algoritmo y la app

`python -m streamlit run app.py` abre la aplicación vigente. Utiliza
`cortegen.planificacion.evolucion.ejecutar_ag`; no llama al motor ni al
constructor anteriores. `app_anterior.py` conserva el flujo previo como
referencia, con sus pruebas en `tests/test_app.py`.

La restauración de materiales, fichas, trazabilidad, cancelación y protocolo
vigente se detalla en [RESTAURACION_MODELO.md](RESTAURACION_MODELO.md).

## Recorrido de una ejecución

1. Se cargan perfiles, inventario, ofertas, configuraciones y estados iniciales.
2. Se capturan líneas de varios pedidos y se expanden en piezas físicas con
   IDs distintos, conservando pedido/cliente y precios de venta fijos.
3. Se comprueba cobertura comercial bajo las herramientas disponibles. El
   precio o los objetivos no convierten una combinación incompatible en válida.
4. Se evalúa un plan FFD determinista y se fijan sus referencias positivas C/T/F.
5. Se crea un RNG local con la semilla; se generan P matrices de 4n reales.
6. El constructor interpreta cada matriz, registra eventos y verifica el plan.
7. Cada generación produce P hijos por torneo binario, cruza uniforme y mutación.
8. La selección ambiental conserva P individuos desde padres+hijos por rango y
   crowding. El frente que no cabe se recorta por distancia y desempate sembrado.
9. Cada individuo evaluado actualiza el archivo global de planes no dominados.
10. Al terminar se elige el mayor A del archivo y hasta dos alternativas diversas.

Los torneos comparan primero menor rango y después mayor distancia; empates
completos se sortean. No utilizan A. La cruza aplica probabilidad .90 a la
pareja y .50 por celda; el segundo hijo recibe el otro valor. La mutación
reemplaza independientemente cada gen con probabilidad 1/(4n) por defecto.
No se promete exactamente un gen cambiado ni mejora por cada hijo.

Configuración inicial: P=100, G=200 y semilla=42. Se evalúan P(G+1)=20100
individuos, incluyendo generación cero. Con P impar se sortea el hijo que queda
antes de mutar/evaluar, sin evaluaciones adicionales ocultas. No se aplica el
paro por estancamiento de A. El archivo no participa en
los torneos y no se reserva además una plaza de élite escalar.

## Archivo y recomendación

El archivo conserva planes completos, claves, resultados y generación de
descubrimiento. Agrupa por vector de objetivos para comparar dominancia y
deduplica por firma física dentro del grupo. Un candidato dominado se descarta;
si domina grupos anteriores los retira. Igual vector no implica igual plan.

La firma incluye fuente completa, secuencia global, pieza, barra de apertura y
configuración efectiva. El constructor ya normaliza compras por primera
apertura. Cambiar solo una clave inactiva no crea otra alternativa. Cada unidad
de inventario conserva su identidad. El archivo no se limita a tres durante la
búsqueda; ese número pertenece a la presentación.

Las referencias son positivas y usan el orden (C,T,F). Antes de iniciar el AG
se construye un plan con piezas en orden descendente de longitud (FFD),
respetando las compatibilidades del escenario. Sus C/T/F son las referencias;
si C es cero se usa el precio comercial mínimo, y si F o T son cero se usa 1.
Esta heurística no consume el generador aleatorio del AG. Para recomendar:

```text
A = 1/(1 + C/C_ref) × 1/(1 + F/F_ref) × 1/(1 + T/T_ref)
```

La mayor A recomienda. La segunda opción maximiza distancia al recomendado
en el espacio normalizado; la tercera maximiza su menor distancia a los dos
planes elegidos. Se usa distancia euclídea y se desempata por mayor A e ID.
La regla de presentación no es crowding ni un requisito de NSGA-II.

Si se encuentran menos de tres firmas, se informa la cantidad disponible. Si
hay firmas diferentes con igual C/T/F, se indica el empate. No se inventan
alternativas ni se etiqueta como óptimo global a lo mejor encontrado.

El historial registra la mayor A del archivo y la mejor, promedio y peor A
de los candidatos tras mutación y antes de poda (padres e hijos juntos). En
generación 0 solo se mide la población inicial. El archivo no se usa para
seleccionar padres o supervivientes; A tampoco modifica la búsqueda.

## Navegación por pestañas

La app mantiene cinco pestañas principales: Base de conocimiento (consulta y
selección/importación del escenario), Inventario (existencias editables), Pedidos
(captura/generación del lote), Configuración y ejecución (recursos activos,
tiempos, AG y ejecución) y Resultados (ejecución vigente).
Los widgets tienen claves estables y permanecen montados en las pestañas:
consultar otra vista no descarta las ediciones ni vuelve a lanzar el algoritmo.

Base de conocimiento separa perfiles, catálogo comercial, herramientas/máquinas,
matriz de compatibilidad y tiempos de referencia en subpestañas de consulta.
La matriz del escenario no se altera al habilitar herramientas para una búsqueda.
Los ajustes de tiempos pertenecen a Configuración y ejecución.

El editor de inventario acepta ID/prefijo, perfil, longitud y cantidad. Una fila
con cantidad 1 conserva su ID; cantidades mayores se expanden en unidades físicas
con sufijos U0001, U0002… Se rechazan cantidades fraccionarias, longitudes no
representables, perfiles desconocidos y colisiones de IDs, incluso con ofertas.
Un inventario vacío es válido: las ofertas mantienen su disponibilidad ilimitada.
Las ediciones se incluyen en el escenario exportado y la firma de la ejecución.
Optimizar nunca descuenta existencias reales ni agrega remanentes iniciales.

Resultados separa Resumen y alternativas, Plan de corte, Visualización 3D,
Operaciones y tiempos, Cotización y Evolución del AG. El selector de alternativa
es común a las seis vistas. La vista 3D se activa dentro de su propia subpestaña,
sin quedar debajo de las tablas. Los indicadores y la comparación se concentran
en Resumen y alternativas; las descargas siguen disponibles para el plan elegido.

## Pedidos y recursos en la interfaz

El editor captura pedido, cliente, perfil, material (aleación–temple), longitud, cantidad y precio de
venta unitario. Una fila puede expandirse en varias piezas; dos pedidos pueden
compartir una barra. El generador de pedidos usa su propio RNG, independiente
del AG. Al reutilizar sin cambios un escenario importado, la app conserva sus
IDs físicos originales; si se editan líneas, se generan IDs nuevos para el lote.

El escenario mantiene barras completas iniciales y ofertas ilimitadas, sin
stock comercial. Los remanentes son estados de barras abiertas y no se vuelven
a agregar como recursos completos. La selección de herramientas permite
deshabilitar configuraciones, respetando la instalación inicial de cada máquina.
Las compatibilidades y mínimos permanecen como datos del escenario.

Los cambios de pedidos, inventario, herramientas o tiempos invalidan la visualización del
resultado previo; es necesario optimizar de nuevo. Cambiar la tarifa no
altera los planes y permite recalcular la recomendación o el informe económico.
Modificar población/generaciones/semilla prepara la siguiente ejecución; los
parámetros de la última se conservan y pueden consultarse con los resultados.

## Representaciones y descargas

- Hoja de corte en orden global, con pedido/cliente, barra, configuración,
  estación, kerf y tramo antes/después de cada atención.
- Diagrama de aprovechamiento de longitud, con pérdidas por operación y
  remanentes finales. El color identifica al pedido.
- Vista 3D esquemática agrupada por barras, con kerf por pieza. No representa
  traslados, estaciones ni cronología del operario: esa información se consulta
  en la hoja y tabla de eventos. Los redondos y demás geometrías no se simulan
  mecánicamente en este visor de longitud.
- Eventos con reloj acumulado cuya suma coincide con T; desglose por tipo.
- Cotización con precio de venta fijo. Las compras se reparten por longitud
  entregada de cada pedido en cada barra; el cargo operativo se reparte por
  tiempo atribuido y los centavos restantes por mayor resto, con empate por ID.
- Evolución de mínimos/promedios de C/T/F, diversidad, tamaño del archivo y
  mejor/promedio/peor A antes de poda. La mayor A archivada queda en el historial.
  No se juntan mínimos de distintos planes en un individuo ficticio.
- JSON con escenario, configuración, referencias, historial y todos los
  planes completos del archivo; CSV de la hoja elegida y Excel de alternativas.

El JSON exportado se puede volver a buscar por consola con `--optimizar`, que
recupera los parámetros y semilla guardados; se pueden sobrescribir P/G/semilla
mediante argumentos. La importación en la app recupera pedidos y recursos;
los controles visibles del AG se configuran para la nueva ejecución.

El resultado económico es ingreso menos desembolso y cargo operativo simulado,
no utilidad contable completa. La tarifa no se convierte en gen ni cuarto
objetivo. El tiempo de cómputo se muestra por separado de T.

## Comprobación

Las pruebas verifican recorte sin protección escalar, rango antes de distancia,
archivo completo, deduplicación, P impar, reproducción por semilla, independencia
respecto de A y escasez real de alternativas. Otras pruebas comprueban
pedidos conjuntos, reparto exacto de centavos, kerf de las figuras, importación,
exportación y repetición de un JSON por consola.

`tests/test_app_planificacion.py` recorre la pantalla real mediante AppTest:
optimizar, cambiar alternativa, abrir 3D, generar varios pedidos
sin otra búsqueda, rechazar falta de herramientas y evitar resultados obsoletos.
Las pruebas anteriores siguen ejecutándose sobre sus módulos y app histórica.

Estas verificaciones no son una demostración de superioridad experimental del
AG. Comparar métodos exige el mismo constructor, datos y presupuesto. El
protocolo y cifras del modelo anterior quedan identificados como históricos.
