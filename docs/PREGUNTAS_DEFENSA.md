# Preguntas para la defensa

Preguntas que puede hacer el profesor y la respuesta que daríamos, con el lugar del programa donde se puede demostrar. Las cifras salen de `resultados/protocolo_resumen.json` (10 semillas, población 50, 200 generaciones) y de las pruebas en `tests/`.

## Sobre el problema

**¿Qué problema resuelven?**
Un taller junta pedidos de varios clientes y tiene que sacar las piezas de barras de aluminio que compra o de retazos que ya tiene. Decide qué piezas van juntas, de qué material y presentación sale cada barra, y busca gastar poco, dejar pocos sobrantes y tardar poco.

**¿Por qué esto necesita un algoritmo genético y no una fórmula o un recorrido completo?**
Repartir piezas en barras es un problema de corte de material en una dimensión, pariente del bin packing, que es NP-difícil. Las formas de agrupar N piezas crecen como los números de Bell: 4,140 con 8 piezas, 115,975 con 10 y más de 51 billones con 20, y a cada barra todavía hay que elegirle material y presentación. Nuestro método exacto llega a 12 piezas. Un pedido de 40 u 80 piezas queda fuera de su alcance.

**Si existe un método exacto, ¿para qué lo programaron?**
Para tener contra qué comparar. En pedidos chicos sabemos cuál es la respuesta correcta y podemos decir si el algoritmo genético la encontró. Además está comprobado con un segundo método independiente (enumerar todas las particiones) en `tests/test_referencias.py`.

**¿Por qué no usar la regla sencilla de mayor a menor (First Fit Decreasing)?**
Porque da un solo plan y no mira el tiempo ni los sobrantes. La dejamos como referencia. En el escenario del taller FFD cuesta $2,700, deja 9 sobrantes y tarda 730 s; el algoritmo genético encontró $2,500 de costo, 6 sobrantes y 540 s como mejores valores, y superó a FFD en las 10 semillas. Se ve en cada cotización y en la carrera de cada pedido.

## Sobre las variables de decisión

**¿Cuáles son las variables de decisión?**
Cuatro claves por pieza, entre 0 y 1: `p` (orden en que se coloca), `a` (en qué barra abierta va, o si se abre otra), `m` (de qué aleación es la barra nueva) y `s` (qué longitud comercial se compra o qué retazo se toma). Es lo que el algoritmo mueve; todo lo demás sale de ahí.

**¿La cantidad de barras no es variable de decisión?**
No. Es un resultado: depende de cómo se acomodaron las piezas. Si la pusiéramos como variable, podría contradecir lo que dicen las otras claves.

**¿El tipo de barra no es dato? ¿Por qué lo decide el algoritmo?**
El catálogo es dato (base de conocimiento). Lo que decide el algoritmo es cuál opción del catálogo usar para cada barra, igual que en la recolección de basura se decide qué camión del catálogo sale. Esa elección cambia el costo, los sobrantes y el tiempo.

**¿Por qué el material es una decisión?**
Porque a veces conviene subir de calidad. Si el cliente pide 6063 y hay un retazo de 6061 ya pagado, usarlo cuesta $0 en vez de comprar una barra. También puede salir más barato comprar una sola barra de 6061 para piezas de las dos calidades que dos barras separadas. Se ve en el escenario "El retazo de mejor aleación".

**¿Y si el algoritmo baja la calidad para ahorrar?**
No puede. El decodificador solo ofrece la aleación pedida o mejores. El caso "Nunca bajar de calidad" lo muestra: el retazo de 6063 cabe por longitud, pero la pieza pide 6061 y se compra una barra nueva. Cada plan trae la comprobación "Cada pieza sale de su perfil y de su aleación o una mejor".

**¿Qué rango tiene cada variable?**
Las claves van de 0 a menos de 1. C va de $0 (todo de retazos) a lo que costaría cada pieza en su barra más cara. F va de 0 a N. T va del tiempo de cargar una barra a N veces el ciclo completo. La aptitud va de más de 0 a menos de 1. La sección Modelo calcula estos rangos con los datos cargados.

## Sobre los objetivos y la aptitud

**¿Cuáles son las variables a optimizar y qué se hace con cada una?**
Costo del material comprado (C), cantidad de sobrantes (F) y tiempo operativo (T). Las tres se minimizan. Las ecuaciones están en la sección Modelo.

**¿Cuál es su función de aptitud?**
`A = 1/(1 + C/C_ref) * 1/(1 + F/F_ref) * 1/(1 + T/T_ref)`. Como los tres objetivos se minimizan, cada uno entra con su inversa y se multiplican; el 1 evita dividir entre cero. Las referencias son los valores de First Fit Decreasing en el mismo pedido, para que un 10 % de ahorro en costo valga igual que un 10 % en tiempo sin inventar pesos.

**¿Por qué dividen entre las referencias?**
Porque los objetivos tienen escalas muy distintas: $2,700 contra 9 tramos contra 730 segundos. Sin dividir, `1/(1 + 2700)` casi no cambia aunque el costo baje mucho, y los sobrantes dominarían la aptitud. Al dividir, el plan FFD vale 0.125 y cualquier plan mejor vale más.

**¿Cómo evoluciona la aptitud?**
En la sección Evolución está la gráfica del máximo y el promedio por generación. En el escenario del taller sube de 0.1467 en la generación 0 a 0.1698. El máximo nunca baja porque el mejor plan siempre sobrevive.

**Si tienen aptitud, ¿para qué NSGA-II?**
Usamos los dos y los comparamos. La aptitud elige el plan recomendado y mide la evolución. NSGA-II selecciona por dominancia y conserva planes con compromisos distintos. Con selección solo por aptitud la población se amontona en un compromiso y pierde los extremos: recuperó el frente exacto completo en 7 de 10 semillas con 8 piezas y en 5 de 10 con 9, contra 10 y 9 con NSGA-II. Con 40 piezas, NSGA-II superó a FFD en 9 de 10 semillas y la selección por aptitud en 4 de 10. La comparación entre los dos modos está en el caso de rendimiento R7.

**¿La aptitud y la dominancia pueden contradecirse?**
No. Si un plan domina a otro, cada factor de su aptitud es igual o mayor y al menos uno es mayor, así que su aptitud es mayor. Hay una prueba que lo revisa con todos los pares de 60 puntos al azar.

**¿Por qué tres objetivos y no solo el costo?**
Porque compiten. En el escenario de 8 piezas quedan tres planes que nadie supera: $1,200 en 300 s, $1,400 en 290 s y $1,600 en 250 s. El más barato mezcla medidas en cada barra y obliga a reajustar el tope más veces.

**El objetivo de sobrantes parece repetir al de costo.**
Muchas veces se mueven juntos. Pero en el escenario de 9 piezas hay dos planes de $2,400: uno deja 4 sobrantes y tarda 390 s, el otro deja 5 y tarda 380 s. Sin F el primero desaparece aunque para el taller significa guardar un tramo menos.

**F cuenta igual un pedazo de 8 cm que uno de 2 m.**
Sí. F mide cuántos tramos hay que etiquetar y guardar. La longitud de cada sobrante se muestra aparte en la tabla y en el dibujo.

**¿Por qué los retazos cuestan cero?**
Porque ya se pagaron en un trabajo anterior. Usarlos no es una compra nueva. Lo que sí cuesta es cada barra comercial que se toca, completa, aunque solo se usen unos centímetros.

## Sobre la representación y el decodificador

**¿Qué es un individuo? ¿Y la población?**
Un individuo es un plan completo para todo el pedido, escrito como 4N números entre 0 y 1. La población son 50 planes distintos para el mismo pedido. No tiene que ver con cuántas piezas o barras hay.

**¿Cómo se convierte una clave en una decisión?**
Con q opciones, la elegida es la número `entero(clave × q)`. Por ejemplo, con dos barras abiertas donde cabe la pieza más la opción de abrir otra son 3 opciones; una clave de 0.7 da `entero(2.1) = 2`, que es abrir otra.

**¿Por qué números reales y no una lista de piezas por barra?**
Con una lista directa, al cruzar dos planes es fácil que una pieza quede repetida o que falte. Con claves (Bean, 1994) cualquier vector se convierte en un plan válido. Lo probamos con 200 pedidos al azar de varios perfiles, aleaciones y retazos: ninguno perdió ni duplicó piezas, bajó de calidad o gastó un retazo dos veces.

**¿Qué estructura de datos usan?**
El cromosoma es una lista de 4N números reales. Piezas, barras y planes son registros inmutables (dataclasses). Las aleaciones son un diccionario aleación → nivel y las existencias de retazos un diccionario que el decodificador va descontando. Para cada pieza se precalcula la lista de barras compatibles donde cabe. Detalle en `docs/MODELO.md`.

**¿Qué hereda el hijo de sus padres?**
Hereda claves, no barras completas, y es la debilidad que reconocemos. Las claves `a`, `m` y `s` significan "la opción número tal", y las opciones cambian según lo que se colocó antes. Lo medimos: con 9 piezas cerca de 60 % de las barras del hijo ya existían en algún padre; con 40 u 80 piezas, entre 10 % y 12 %. Aun así supera a la búsqueda aleatoria, así que la selección sí guía la búsqueda. El siguiente paso sería un cruce que copie barras enteras.

**¿Por qué el orden de corte dentro de la barra no lo decide el algoritmo?**
Porque cortar juntas las medidas iguales da siempre el mínimo de ajustes, y eso se resuelve ordenando. El algoritmo genético se queda con lo que no tiene regla simple.

## Sobre el algoritmo

**¿Lo programaron ustedes o es una librería?**
Lo programamos. `cortegen/nsga2.py` y `cortegen/dominancia.py` tienen la clasificación por frentes, la distancia de diversidad, el torneo, el cruce, la mutación y la supervivencia. Solo usan `random` de Python. Las librerías externas son para la interfaz y las gráficas.

**¿Cómo es la selección?**
Torneo binario: se toman dos individuos al azar y pasa el mejor. Con NSGA-II, el de mejor rango y, si empatan, el que está en una zona menos poblada. Con selección por aptitud, el de mayor aptitud.

**¿Qué es el rango? ¿Y la distancia de diversidad?**
Rango 1 son los planes que nadie supera en los tres objetivos a la vez; rango 2, los que solo superan los de rango 1, y así. La distancia mide qué tan solos están dentro de su frente; se prefiere a los aislados para no perder alternativas.

**¿Cómo es el cruce?**
Uniforme, con probabilidad 0.8 por pareja. Cada gen del hijo 1 viene del padre A o del B con probabilidad 0.5 y el hijo 2 recibe el contrario.

**¿Por qué mutación de 1/(4N)?**
Para que en promedio cambie un gen por hijo sin importar el tamaño del pedido. Con 20 piezas son 80 genes y la probabilidad por gen es 1/80.

**¿Hay elitismo?**
Sí. Padres e hijos compiten juntos y sobreviven los mejores 50, y el plan de mayor aptitud nunca se pierde. Por eso la curva del máximo de aptitud nunca baja; hay una prueba que lo verifica en los dos modos.

**¿Cuándo se detiene?**
Al completar las generaciones configuradas (200 por defecto). Un presupuesto fijo permite comparar de forma pareja con la búsqueda aleatoria: 10,050 evaluaciones cada uno.

**¿Por qué 200 generaciones y población 50?**
Al pasar a cuatro claves por pieza el espacio creció. En nuestras pruebas, con 100 generaciones algunas semillas se quedaban con un solo plan en el escenario del taller; con 200 encontraron dos o tres. Tarda alrededor de 3 segundos.

**¿Garantiza el óptimo?**
No, y no lo afirmamos. Es una metaheurística. En el escenario de 9 piezas encontró el frente exacto completo en 9 de 10 semillas.

**¿Por qué con otra semilla sale otro resultado?**
Porque la población inicial, los torneos, el cruce y la mutación usan números aleatorios. Con la misma semilla el resultado se repite exactamente, y por eso reportamos 10 semillas.

## Sobre los resultados

**¿Cómo saben que el algoritmo sirve y no es suerte?**
Lo comparamos con probar planes al azar usando el mismo decodificador y el mismo número de evaluaciones. Desde 20 piezas los planes del algoritmo genético superan a todos los de la búsqueda aleatoria (mediana de 10 semillas) y la aleatoria no supera a ninguno de los suyos. Con 40 y 80 piezas la aleatoria no superó a FFD en ninguna semilla.

**En la demostración, la búsqueda aleatoria le gana a uno de sus planes. ¿Entonces no sirve?**
Puede pasar en una corrida. Con la semilla 42 en el escenario del taller, la búsqueda aleatoria encontró un plan de $2,500, 7 sobrantes y 630 s, que supera al de $2,500, 8 sobrantes y 660 s del algoritmo genético. Pero el plan recomendado del algoritmo (aptitud 0.1698) es mejor que todos los de la aleatoria (máximo 0.1601), y en 10 semillas la mediana de cobertura es 100 % a favor del algoritmo y 0 % al revés. Por eso reportamos 10 semillas y no una sola corrida.

**¿Cómo demuestran que el sistema rinde bien y no fue una corrida con suerte?**
La sección «Acerca del proyecto» tiene, como opción, 3 casos principales y 7 que los respaldan. Por ejemplo, el pedido de 80 piezas gana al método sencillo en los tres objetivos (P1), y eso se repite con 5 semillas distintas (R1), no lo logra probar al azar con el mismo esfuerzo (R2) y mejora conforme avanzan las rondas (R3). Los 10 casos se ejecutan en el momento, delante del profesor.

**¿Los retazos de verdad ayudan o solo complican el modelo?**
Ayudan. El mismo pedido del taller cuesta $3,620 sin retazos y $2,500 con ellos (caso R4). Y el ahorro no viene de romper reglas: de 1,000 planes armados al azar, los 1,000 respetan la calidad y las existencias (caso R5).

**¿Y en pedidos chicos?**
Ahí no hay ventaja: con 3 a 9 piezas la búsqueda aleatoria encuentra prácticamente lo mismo. Lo reportamos tal cual. El algoritmo se justifica cuando el pedido crece.

**¿Cuánto mejora con un pedido grande?**
Con 80 piezas FFD cuesta $10,000, deja 25 sobrantes y tarda 2,450 s. Los mejores valores del algoritmo genético fueron $9,600 (mediana; $9,400 en la mejor semilla), entre 14 y 17 sobrantes según la semilla y 2,300 s de mediana.

**¿Qué ganancia deja el pedido?**
La cotización y la pestaña «Cuentas» de cada pedido tienen el informe: ingreso por cliente, gasto en material, gasto en maquinaria (tiempo por tarifa) y utilidad. En el escenario del taller el plan recomendado deja $423.33 de utilidad contra $409.17 del plan FFD, y la gráfica compara los tres planes con FFD.

**¿Qué pasa si meto una pieza que no cabe, un perfil que no existe o una aleación que no se vende?**
Las entradas inválidas se rechazan con un mensaje que dice qué renglón está mal, y las pruebas automáticas (`tests/test_modelo_y_cortes.py`) revisan esos casos: calidad que sube y nunca baja, retazos que se acaban, pérdida de 0 mm y medidas que no caben.

**¿Por qué dos piezas de 3000 mm no salen de una barra de 6000?**
Porque el disco se come 3 mm al separarlas. Con pérdida de 0 mm sí salen; las pruebas automáticas revisan los dos casos.

## Sobre la interfaz

**¿Qué muestra el Taller en vivo y de dónde salen sus tiempos?**
Es una simulación del taller: carga de cada barra, ajuste del tope, corte y la pieza cayendo en la caja de su cliente. Usa exactamente los tiempos de carga, corte y ajuste de la fórmula de T, así que la animación de cada plan dura lo mismo que su T. Hay una prueba que lo revisa con 100 planes al azar.

**¿Por qué una animación y no solo el diagrama de barras?**
El diagrama dice qué piezas salen de cada barra, pero no se ve por qué un plan tarda menos. En la carrera se nota: el plan del algoritmo carga menos barras y cambia menos veces la medida del tope. Revisamos programas comerciales de corte y proyectos similares, y todos muestran solo diagramas estáticos.

**¿Para qué sirve el Taller 3D si ya está el diagrama?**
Para ver el plan como se haría en la mesa, antes de aceptarlo. Corta solo, barra por barra, descontando los 3 mm del disco en cada corte, y al final pone todas las barras cortadas una junto a otra para compararlas. Los sobrantes que quedan son exactamente los que dice F. No deja cortar a mano porque el plan ya lo decidió el algoritmo; si el cliente cambia algo, se vuelve a cotizar.

**¿Por qué no usaron una herramienta 3D ya hecha?**
La buscamos. Los programas de corte que tienen API devuelven su propio plan y un diagrama plano, y los visores 3D para Streamlit solo muestran un modelo fijo, sin línea de corte. Usamos Three.js, que es la biblioteca 3D más usada en el navegador, y armamos la escena con los datos de nuestro plan.

**¿Qué pasa si el cliente pide otra pieza después de aceptar?**
En el pedido, «Agregar piezas» busca primero un sobrante del cliente donde quepa (el más chico que sirva, para no desperdiciar los grandes). Si cabe, solo se cobra la pieza. Si no cabe en ninguno, se compra la barra compatible más barata y se cobra completa, porque así se vende en el taller; lo que sobre de esa barra también es del cliente y sirve para las siguientes piezas. Nunca se baja de calidad.

**¿Por qué los sobrantes se le entregan al cliente?**
Porque el cliente paga las barras que se usan en su pedido. Los retazos del almacén que usa el pedido sí se descuentan del almacén al aceptarlo.

## Qué no hace

Una máquina, cortes en una dimensión, sin fechas de entrega y sin pasar automáticamente los sobrantes al inventario del siguiente pedido. Son límites que fijamos para que el proyecto fuera comprobable.
