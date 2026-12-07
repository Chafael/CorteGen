# Rendimiento y alternativas autorizadas del ejemplo

## Optimización del núcleo

La preparación del escenario se hace una vez por búsqueda. Se validan las
fichas, matrices, identidades y cobertura comercial antes de crear la población.
El contexto preparado indexa piezas, perfiles, precios y fuentes, y calcula
las configuraciones estáticamente admisibles y los tiempos por perfil/configuración.
Cada pieza conserva sus fuentes factibles completas en el mismo orden de ID.

Durante una decodificación solo se comprueban los estados que cambian: barra
abierta, inventario aún disponible y longitud restante con el kerf concreto.
La consulta de configuraciones por pieza/material/remanente tiene una caché
local acotada a 16384 entradas. No guarda estados de barras o estaciones y no
se comparte con otra ejecución. Usar un contexto de otro escenario se rechaza.

Los planes recién creados se resumen directamente para calcular C/T/F. No se
repite la reproducción de toda la secuencia para cada hijo interno. Antes de
entregar el resultado se verifica mediante reproducción la población final y
todo el archivo, sin repetir el mismo ID. La función pública `evaluar` sigue
verificando los planes externos: una importación o plan adulterado no se acepta
por utilizar la ruta rápida del AG.

El registro de J archivado calcula sobre vectores distintos, sin recalcular la
misma puntuación por cada firma equivalente. La búsqueda aleatoria utiliza
la misma preparación y evaluación de planes construidos, para evitar atribuir
al algoritmo una ventaja de implementación del constructor.

No se cambiaron población, generaciones, torneos, operadores, semilla, orden de
candidatos ni política de archivo. No se introdujo una heurística de reparación
ni se redujo el presupuesto de individuos para obtener la mejora de tiempo.

## Medición y límites

`resultados/rendimiento/20_pedidos.json` conserva tres mediciones anteriores y
tres posteriores, con la misma entrada y presupuesto:

- Escenario estricto `catalogo_variado.json`, generador de 20 pedidos, semilla42.
- 78 piezas físicas, P=20, G=10: 220 evaluaciones por repetición.
- Mediana anterior: 8.483 s; posterior: 0.494 s; aproximadamente17.2 veces en
  este entorno. Son mediciones locales sin instrumentación, no una promesa
  proporcional para otros equipos o presupuestos.
- Se compararon población, claves, planes, archivo completo, resultados C/T/F,
  historial, presupuesto y mutaciones: coincidieron exactamente. El JSON
  conserva la huella del resultado comparado.

La revisión anterior es `efad24aeeee9bc9e99da3781ed12cf359d9566ed`.
El script siguiente puede ejecutarse contra ambos checkouts para repetir una
medición y comparar huellas; `--repo` señala cuál se importa:

```bash
python scripts/medir_ejecucion.py --repo /ruta/al/checkout
```

`presupuesto_completo.json` registra además una corrida de esos mismos20 pedidos
con P=100/G=200: 20100 evaluaciones, 31 planes archivados y47.486 s locales.
Esa corrida no tiene una medición anterior con igual presupuesto: no se usa
para afirmar un factor17.2 a ese tamaño. El tiempo operativo T de los planes
no se alteró y sigue siendo distinto del tiempo de cómputo.

## Más alternativas sin equivalencias universales

El escenario inicial ahora es **Ejemplo con sustituciones autorizadas**.
Conserva materiales, perfiles, máquinas, discos y ofertas del catálogo variado.
Usa el mismo constructor y las cuatro claves. Agrega cinco permisos dirigidos:

| Material solicitado | Material disponible aceptado en el ejemplo |
| --- | --- |
| 6060-T5 | 6060-T6 |
| 6063-T5 | 6063-T6 |
| 6060-T5 | 6063-T5 |
| 6060-T5 | 6063-T6 |
| 6060-T6 | 6063-T6 |

**Son supuestos académicos de aceptación del cliente para piezas decorativas
sin función estructural. No son equivalencias de manufactura, una escala de
calidad, ni autorizaciones respaldadas por las fichas de fabricantes.**

La regla guarda `tipo: supuesto_academico`, el texto AC-EJEMPLO-01, su fundamento
y los pedidos a los que aplica. No atribuye esa autorización ficticia a una
fuente oficial: su lista `fuentes` está vacía. Los documentos oficiales siguen
respaldando la identidad de los materiales y las herramientas del catálogo.

El alcance incluye el lote inicial y los IDs del generador: PED-A, PED-B y
PED-01..PED-20. Otros pedidos no heredan esos permisos. Un remanente conserva su
material real y solo puede atender otro pedido si ese pedido también autoriza
la combinación. No se deducen inversas ni transitividad; 6061-T6 y6082-T6
mantienen coincidencia exacta en este ejemplo.

La matriz de consulta permite seleccionar el pedido. Para uno autorizado
muestra siete coincidencias exactas y cinco pares adicionales. La hoja de
corte y sus exportaciones identifican material requerido, utilizado, tipo de
regla, autorización y fundamento de cada sustitución. El AG sigue respetando
perfil, longitud, disponibilidad y configuración de corte compatible.

Se retira únicamente stock simulado Gxx de6060-T5 y6063-T5 para facilitar
observar la elección entre compras del material exacto y existencias de una
alternativa autorizada. Las ofertas siguen ilimitadas y los precios no se
modifican. El catálogo variado estricto y los ejemplos anteriores permanecen
consultables sin activar estos permisos.

El generador reproducible del ejemplo es:

```bash
python scripts/generar_ejemplo_sustituciones.py
```

Las pruebas comprueban resultados idénticos de la optimización, aislamiento del
contexto, rechazo de entradas externas alteradas, alcance por pedido, dirección
de permisos, etiquetado académico y sustituciones efectivas en los planes.
