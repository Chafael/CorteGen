# CorteGen

Planificación de cortes de perfiles de aluminio con un algoritmo genético multiobjetivo. Proyecto de la Unidad 3 de Fundamentos de Inteligencia Artificial.

## Modelo rectificado: primer incremento

El constructor p/a/s/h y el evaluador por eventos están disponibles en
`cortegen.planificacion`, separados del motor y de Streamlit. Incorporan barras
completas de inventario, compras ilimitadas, remanentes generados durante el
plan y configuraciones de corte compatibles. Documentación y arquitectura:
[docs/PLANIFICACION.md](docs/PLANIFICACION.md).

```bash
python -m cortegen.planificacion datos/planificacion/ejemplo_estudio.json
python -m cortegen.planificacion datos/planificacion/ejemplo_guia_v3.json
```

Estos comandos reproducen individuos conocidos; no ejecutan todavía el AG.
La conexión con NSGA-II y la migración de la interfaz son el siguiente bloque.
**La aplicación y la descripción que siguen corresponden al modelo anterior.**

## Aplicación existente, pendiente de migración

Un taller junta pedidos de varios clientes: piezas de distintos perfiles, medidas y calidades de aluminio. Las piezas salen de barras comerciales que hay que comprar o de retazos que el taller ya tiene guardados. CorteGen decide qué piezas van juntas en cada barra, de qué aleación y presentación sale cada barra, y compara los planes por costo de material, sobrantes que quedan y tiempo de corte.

## Cómo correrlo

Se necesita Python 3.10 o más reciente.

```
pip install -r requirements.txt
streamlit run app.py
```

Se abre en el navegador y sigue lo que pasa en un taller: llega un cliente, se le cotiza, acepta y se cortan sus piezas. Arriba hay cinco secciones:

1. Nuevo pedido: se escribe el cliente y las piezas que quiere (tipo de perfil, medida, cuántas, calidad y precio por pieza). La calidad se elige con su explicación. Hay cinco, de menos a más resistente: Estándar (6063-T5), Estándar templado (6063-T6), Semiestructural (6005-T5), Estructural (6061-T6) y Estructural alta (6082-T6). El orden sigue la resistencia mínima de fluencia de las normas ASTM B221 y B241 (110, 172, 241, 241 y 262 MPa); 6005-T5 y 6061-T6 tienen el mismo nivel porque piden la misma resistencia mínima. Se puede llenar al azar. Al presionar «Cotizar» el algoritmo genético busca cómo cortar y muestra el precio para el cliente, cuántas barras se usan (nuevas y retazos), cuánto cuesta el material y la máquina, la ganancia, el tiempo, los sobrantes que se le entregan al cliente y la comparación contra la forma sencilla de cortar. Se puede elegir entre tres formas de cortar. Una vez cotizado, el botón de abajo cambia a «Realizar pedido», que lo guarda, descuenta del almacén los retazos que usa y abre la sección Pedidos.
2. Pedidos: cada pedido aceptado con su vista 3D, sus cortes dibujados e instrucciones para quien corta, las cuentas, la opción de agregar piezas y «Cómo encontró este plan» (gráfica de evolución, comparación de las tres opciones y datos técnicos).
3. Almacén: la base de conocimiento en tarjetas. Barras nuevas con su largo y precio, retazos guardados con cuántos quedan y calidades de aluminio con su uso y resistencia. Se puede editar.
4. Configuración: datos de la máquina de corte (lo que se come el disco, tiempos y costo por hora), precio sugerido por metro y ajustes del algoritmo.
5. Acerca del proyecto: el problema, cómo se resuelve, variables de decisión, qué se optimiza, reglas, base de conocimiento, estructuras de datos, salidas y, como opción, los 10 casos de rendimiento.

Agregar piezas a un pedido ya aceptado sigue la regla del taller que nos indicaron: si la pieza cabe en uno de los sobrantes del cliente, solo se cobra la pieza; si no cabe, hay que comprar otra barra y se cobra la barra completa. Nunca se baja de calidad. La lógica está en `cortegen/pedido.py` y la prueban `tests/test_pedido.py`.

En la pantalla se habla como en el taller («forma sencilla», «calificación», «sobrantes») y el nombre técnico aparece al lado o en la ayuda de cada dato (First Fit Decreasing, aptitud A).

Pruebas y protocolo de evaluación:

```
python -m pytest
python -m experimentos.ejecutar_protocolo
```

En Windows, si `streamlit` no se reconoce, usar `python -m streamlit run app.py`.

## Estructura

```
CorteGen/
  app.py                    interfaz (Streamlit)
  .streamlit/config.toml    tema gris acero de la interfaz
  requirements.txt
  cortegen/
    modelo.py               base de conocimiento, pedido y validaciones
    plan.py                 secuencia por barra, objetivos C, F, T, comprobaciones e informe económico
    decodificador.py        cromosoma de 4N claves -> plan de corte
    aptitud.py              función de aptitud y rangos de cada variable
    dominancia.py           comparación por dominancia, frentes y distancia de diversidad
    nsga2.py                algoritmo genético programado por nosotros (NSGA-II o aptitud escalar)
    referencias.py          First Fit Decreasing (la forma sencilla), y búsqueda aleatoria y frente exacto para los casos de rendimiento
    pedidos.py              escenarios de ejemplo y pedidos aleatorios
    resultados.py           selección de planes, hoja de corte, informe y exportaciones
    graficas.py             gráficas de la interfaz
    diagnostico.py          medición de los operadores de cruce y mutación
    rendimiento.py          3 casos de buen rendimiento y 7 que los respaldan
    taller.py               línea de tiempo de un plan (operaciones de la sierra y barras en orden de corte)
    taller3d.py             datos del Taller 3D
    pedido.py               las cinco calidades en palabras, sobrantes del cliente y piezas agregadas después de aceptar
    web/taller3d.html       Taller 3D: la mesa corta sola cada barra y al final muestra todas las barras cortadas (Three.js)
  datos/almacen.json        almacén con el que arranca la app (cinco calidades, barras y retazos de ejemplo)
  datos/escenarios.json     escenarios de demostración (los usan las pruebas y los casos de rendimiento)
  docs/MODELO.md            ecuaciones, rangos y estructuras de datos
  design-system/cortegen/   guía de diseño de la interfaz (skill UI UX Pro Max); pages/interfaz.md manda sobre MASTER.md
  static/fuentes/           fuentes Fira Sans y Fira Code (licencia OFL), para que se vea igual sin internet
  static/three/             Three.js 0.187 (licencia MIT), el motor 3D del Taller 3D, sin internet
  .streamlit/config.toml    tema gris pizarra de la interfaz
  docs/PREGUNTAS_DEFENSA.md preguntas que puede hacer el profesor y cómo responderlas
  experimentos/             protocolo de evaluación
  resultados/               salida del protocolo (CSV y JSON)
  tests/                    pruebas automáticas (89)
```

## El modelo en corto

Base de conocimiento: tabla de materiales (aleación y nivel de calidad), catálogo de barras comerciales por perfil, aleación, longitud y precio, inventario de retazos ya pagados, pérdida por corte, tiempos de carga, corte y ajuste, y tarifa de la máquina. Todo eso queda fijo mientras corre la búsqueda.

Variables de decisión. Cada pieza tiene cuatro claves reales entre 0 y 1:

- `p_i`, orden: en qué turno se coloca la pieza.
- `a_i`, barra: en cuál de las barras abiertas compatibles donde cabe se mete, o si se abre otra.
- `m_i`, material: al abrir una barra, qué aleación usar, entre la pedida y las de mejor calidad.
- `s_i`, presentación: al abrir, qué longitud comercial comprar o qué retazo del inventario tomar.

Variables a optimizar, las tres a minimizar:

- C, costo del material comprado. Cada barra que se toca se paga completa; los retazos del inventario cuestan cero porque ya se pagaron.
- F, sobrantes: cuántos tramos quedan y hay que etiquetar y guardar.
- T, tiempo operativo: `t_carga * barras + t_corte * cortes + t_ajuste * cambios de medida`.

Función de aptitud: `A = 1/(1 + C/C_ref) * 1/(1 + F/F_ref) * 1/(1 + T/T_ref)`. Es la forma vista en clase para objetivos que se minimizan (la inversa con un 1 para no dividir entre cero), con cada objetivo dividido entre el valor que logra la regla First Fit Decreasing en el mismo pedido.

Restricciones: cada pieza sale exactamente una vez; de una barra de su mismo perfil; de su aleación o de una mejor, nunca de una peor; sin pasarse de la longitud de la barra contando los milímetros de cada corte; y sin usar más retazos de los que hay.

Las ecuaciones completas, los rangos de cada variable y las estructuras de datos están en `docs/MODELO.md`; la sección «Acerca del proyecto» de la interfaz trae la versión corta.

## Decisiones y por qué las tomamos

Por qué un algoritmo genético. Repartir piezas en barras es un problema de corte de material en una dimensión, de la familia del bin packing, que es NP-difícil. Las formas de agrupar 20 piezas pasan de 51 billones antes de elegir material y presentación de cada barra. Para pedidos chicos calculamos la solución exacta con programación dinámica, pero ese método recorre todos los subconjuntos de piezas y deja de servir poco después de 12.

Por qué el material es variable de decisión. El cliente pide una calidad mínima, pero a veces conviene darle una mejor: si en el inventario hay un retazo de 6061 ya pagado, sale más barato usarlo para una pieza que pidió 6063 que comprar una barra nueva. También puede convenir comprar una sola barra de 6061 para piezas de las dos calidades en lugar de dos barras. La regla es que se puede subir de calidad pero nunca bajar.

Por qué NSGA-II además de la aptitud. La aptitud resume los tres objetivos en un número, y la usamos para elegir el plan recomendado y para graficar la evolución. Para seleccionar padres, NSGA-II (Deb y otros, 2002) compara por dominancia y conserva planes con compromisos distintos. La interfaz deja usar los dos modos y el protocolo los compara: con 40 piezas, el modo por dominancia superó a First Fit Decreasing en 9 de 10 semillas y el de aptitud en 4 de 10. Las dos formas son coherentes: si un plan domina a otro, su aptitud siempre es mayor.

Por qué claves reales. Bean (1994) propuso representar decisiones con claves aleatorias porque cualquier vector de números se decodifica en una solución válida. Con eso el cruce y la mutación nunca pierden ni duplican piezas, nunca bajan la calidad y nunca gastan un retazo dos veces. Lo comprobamos con 200 pedidos aleatorios.

Por qué el orden dentro de cada barra no lo busca el algoritmo. Una vez que se sabe qué piezas van en una barra, cortar juntas las medidas iguales da el mínimo de cambios de medida. Eso se resuelve ordenando.

Operadores. Torneo binario. Cruce uniforme con probabilidad 0.8 por pareja. Mutación por gen con probabilidad 1/(4N), que en promedio cambia un gen por hijo. Supervivencia elitista de padres e hijos, conservando siempre el plan de mayor aptitud. Población de 50 y 200 generaciones (10,050 evaluaciones). Todo está en `nsga2.py`, sin bibliotecas de optimización.

## Salidas

- Taller 3D: aparece en cada pedido realizado. Corta solo el plan (arranca al verse en pantalla o con el botón «Reproducir los cortes»), una barra a la vez: la barra entra a la mesa, la línea roja va a la medida, baja el disco, se descuenta la pérdida del disco y la pieza sube a la repisa de su barra en un anaquel atrás de la mesa. Lo que queda es el sobrante del cliente. Al terminar se ve el anaquel de frente con todas las barras ya cortadas, una por repisa, con el mismo color por medida que el dibujo del plan. Se puede pausar, cambiar la velocidad y repetir. No deja cortar a mano porque el plan ya está decidido; si algo cambia, se vuelve a cotizar. `tests/test_taller3d.py` comprueba con 61 planes que los cortes que hace la animación dejan exactamente los sobrantes del plan.

- Línea de tiempo: las operaciones de la sierra se arman con las mismas duraciones de carga, corte y ajuste que la fórmula de T, así que suman exactamente el T de su plan (lo comprueba `tests/test_taller.py`).

- Plan de corte de tres opciones (individuos): barras dibujadas con cada pieza del color de su cliente, retazos marcados, pérdida por corte y sobrantes.
- Hoja de corte: de qué barra sale cada pieza, en qué posición, para qué cliente y si sube de calidad.
- Informe económico: ingreso por cliente, gasto en material, gasto en maquinaria y utilidad, comparado contra First Fit Decreasing.
- Evolución de la aptitud por generación, y de C, F y T.
- Comparación con First Fit Decreasing.
- Casos de rendimiento: 3 principales que muestran buenos resultados y 7 de respaldo que los justifican (ver abajo).
- Exportación a JSON y CSV.

## Resultados del protocolo

Corrimos 10 semillas por pedido con población 50 y 200 generaciones. El detalle está en `resultados/protocolo_resumen.json` y se regenera con el comando de arriba.

En el escenario de taller con dos clientes (20 piezas, dos perfiles, dos aleaciones y retazos), First Fit Decreasing cuesta $2,700, deja 9 sobrantes y tarda 730 s. El algoritmo genético lo superó en las 10 semillas: la mediana de los mejores valores fue $2,500, 6 sobrantes y 540 s, y su mejor aptitud fue 0.1698 contra 0.1577 de la búsqueda aleatoria. En la mediana de las semillas, sus planes superaron a todos los de la búsqueda aleatoria.

En los escenarios de 3 a 9 piezas los tres métodos encuentran el frente exacto casi siempre, así que ahí el algoritmo no aporta ventaja. Lo que sí se vio es que el modo por aptitud pierde planes extremos: recuperó el frente exacto completo en 7 de 10 semillas con 8 piezas y en 5 de 10 con 9, contra 10 y 9 del modo por dominancia.

Al crecer el pedido aparece la diferencia. Con 40 y 80 piezas la búsqueda aleatoria no superó a First Fit Decreasing en ninguna semilla; el algoritmo genético lo superó en 9 de 10 (40 piezas) y en 10 de 10 (80 piezas), donde bajó el costo de $10,000 a $9,600, los sobrantes de 25 a 15 y el tiempo de 2,450 s a 2,300 s (medianas de los mejores valores, que pueden venir de planes distintos).

## Casos de rendimiento

La sección «Acerca del proyecto» ejecuta, como opción, 10 casos con semillas fijas y la configuración por defecto. Tardan alrededor de un minuto y `tests/test_rendimiento.py` comprueba que se cumplan.

Casos principales:

- P1. Pedido grande de 80 piezas: el algoritmo encontró $9,600, 15 sobrantes y 2,310 s, contra $10,000, 25 sobrantes y 2,450 s del método sencillo. Gana en los tres objetivos a la vez.
- P2. Taller con retazos y dos calidades: $2,700, 6 sobrantes y 560 s contra $2,700, 9 sobrantes y 730 s. Usa 2 retazos y 6 piezas salen de un aluminio mejor que el pedido.
- P3. La mejor respuesta posible: en el pedido de 9 piezas encontró los dos planes de la respuesta exacta.

Casos de respaldo:

- R1 (respalda P1). Con 5 semillas distintas, superó al método sencillo en las 5 (40 piezas).
- R2 (respalda P1). Con el mismo esfuerzo (10,050 planes), sus planes superan al 100 % de los encontrados al azar, el azar no supera a ninguno de los suyos y tampoco le gana al método sencillo (80 piezas).
- R3 (respalda P1). La mejor aptitud pasa de 0.1221 en la ronda 0 a 0.1371 con 20 rondas y a 0.1536 con 200, sin bajar nunca.
- R4 (respalda P2). El mismo pedido del taller cuesta $3,620 sin retazos y $2,500 con retazos.
- R5 (respalda P2). De 1,000 planes armados al azar, los 1,000 cumplen todas las reglas: ninguno baja de calidad ni gasta retazos de más.
- R6 (respalda P3). En 5 pedidos chicos generados al azar, con dos perfiles, dos calidades y retazos, encontró la respuesta exacta completa en los 5.
- R7 (respalda P3). Seleccionando por dominancia encontró todas las alternativas en 5 de 5 semillas; seleccionando solo por aptitud, en 1 de 5.

## Por qué el Taller 3D

Revisamos cómo muestran los cortes los programas que ya existen: optimizadores comerciales como OptiCutter, CutLogic 1D, AutoBarSizer o 1DNest, y proyectos de algoritmos genéticos para el corte de material publicados en GitHub. Todos presentan el resultado como un diagrama estático de barras segmentadas, un reporte o una gráfica. No encontramos uno que simule el trabajo del taller. Por eso lo agregamos: el diagrama dice qué se corta, y el 3D lo muestra cortándose en la mesa.

Para el corte en 3D buscamos algo ya hecho que se pudiera consumir. No lo encontramos: los optimizadores con API (por ejemplo AutoBarSizer, de Fraunhofer) entregan el plan y, cuando mucho, un diagrama HTML plano, y los visores 3D para Streamlit solo muestran un modelo fijo. Además, ninguno trabajaría con el plan de nuestro algoritmo. Por eso usamos Three.js, la biblioteca 3D estándar del navegador, y armamos el visor nosotros. Va dentro del proyecto, así que funciona sin internet.

## Diseño de la interfaz

El diseño sale del skill UI UX Pro Max. Para un tablero con muchos datos recomendó el estilo Data-Dense Dashboard: indicadores en fila, tarjetas compactas y cifras en Fira Code para que los números se comparen en columna. Su paleta por defecto era azul con ámbar, pero la cambiamos por la gris pizarra del mismo skill, porque el gris no compite con los colores de los clientes y de las piezas, que son los que importan al leer un corte. La decisión y los colores exactos están en `design-system/cortegen/pages/interfaz.md`.

Después de leer los requerimientos otra vez, organizamos la interfaz alrededor del pedido (capturar, cotizar, aceptar y revisar), con letra base de 17 px, títulos en Fira Sans y recuadros que dicen qué hacer. Quitamos lo que no se pidió y solo confundía: el paso a paso del cromosoma, la demostración de cruce y mutación, las gráficas de la población, la comparación con búsqueda aleatoria y frente exacto, los 27 casos límite, los escenarios de ejemplo y las animaciones 2D (un solo plan y la carrera contra la forma sencilla), que repetían lo que ya muestra el 3D. Lo técnico que sí se pidió (variables, fórmulas, estructuras de datos) quedó en «Acerca del proyecto».

También seguimos sus reglas de accesibilidad: contraste mínimo de 4.5:1, anillo de foco visible al navegar con teclado, transiciones de menos de 300 ms y, si el sistema tiene activado "reducir movimiento", el disco del taller deja de girar y no suelta chispas.

## Límites que conocemos

- Precios, tiempos y tarifas son valores de ejemplo y se pueden cambiar en la interfaz.
- El tiempo es una estimación del procedimiento que definimos, no una medición de un taller.
- Los retazos que quedan no se agregan solos al inventario del siguiente pedido.
- El cruce hereda poco cuando el pedido crece: medimos que entre 27 % y 49 % de las barras de un hijo ya existían en sus padres con 20 piezas, y entre 10 % y 12 % con 40 u 80. Las claves de barra, material y presentación significan "la opción número tal", y esas opciones cambian según lo que se colocó antes. Aun así el algoritmo supera a la búsqueda aleatoria.
- Una máquina, cortes en una dimensión y sin fechas de entrega.

## Referencias

Bean, J. C. (1994). Genetic algorithms and random keys for sequencing and optimization. ORSA Journal on Computing, 6(2), 154-160. https://doi.org/10.1287/ijoc.6.2.154

Deb, K., Pratap, A., Agarwal, S. y Meyarivan, T. (2002). A fast and elitist multiobjective genetic algorithm: NSGA-II. IEEE Transactions on Evolutionary Computation, 6(2), 182-197. https://doi.org/10.1109/4235.996017
