> Documento histórico del modelo anterior. Para la implementación vigente,
> consulta [PLANIFICACION.md](PLANIFICACION.md) y [AG_INTERFAZ.md](AG_INTERFAZ.md).
> Las cifras y decisiones siguientes no describen la app actual.

# Modelo de CorteGen

Ecuaciones, rangos de valores y estructuras de datos. La sección «Acerca del proyecto» de la interfaz muestra la versión corta.

## Base de conocimiento

Información fija durante la búsqueda:

- Materiales: cada aleación con un nivel de calidad. En los escenarios, 6063-T5 es nivel 1 y 6061-T6 es nivel 2.
- Catálogo comercial: identificador, perfil, aleación, longitud en mm y precio. Se puede comprar cualquier cantidad.
- Inventario de retazos: identificador, perfil, aleación, longitud y unidades. Ya están pagados, así que su precio en el modelo es 0, pero hay pocas unidades.
- Pérdida por corte k (mm), tiempos de carga, corte y ajuste (s) y tarifa de la máquina (MXN por hora).

El pedido (cliente, perfil, longitud, cantidad, aleación mínima y precio de venta por pieza) también queda fijo. Se expande a N piezas con identificador propio.

## Variables de decisión

El cromosoma tiene 4N claves reales:

```
x = [p_1 .. p_N,  a_1 .. a_N,  m_1 .. m_N,  s_1 .. s_N],   0 <= x_k < 1
```

| Clave | Qué decide | Cómo se lee |
|---|---|---|
| p_i | Orden en que se coloca la pieza i | Se ordenan las piezas por p de menor a mayor |
| a_i | Barra donde va la pieza | Opciones: barras abiertas compatibles donde cabe, en orden de creación, y al final "abrir otra" |
| m_i | Aleación de la barra nueva | Opciones: la aleación pedida y las de nivel mayor que tengan una barra o retazo donde quepa |
| s_i | Presentación de la barra nueva | Opciones: longitudes comerciales y retazos disponibles de esa aleación donde cabe la pieza |

Con q opciones, la elegida es la número `floor(x_k * q)`, contando desde 0. Las claves `m_i` y `s_i` solo se leen cuando la pieza i abre una barra.

La cantidad de barras, de cortes y de sobrantes no son variables de decisión: salen de las claves.

## Variables a optimizar

Con B barras usadas, r_j el tramo que sobra en la barra j, N_c cortes y N_a cambios de medida:

```
C = suma de precio(b_j), j = 1..B          (retazos del inventario: precio 0)
F = número de barras con r_j > 0
T = t_carga * B + t_corte * N_c + t_ajuste * N_a
```

Las tres se minimizan. Para calcular N_a, cada barra con cortes tiene un ajuste inicial y uno más por cada cambio entre medidas consecutivas; como se cortan juntas las medidas iguales, N_a de una barra es el número de medidas distintas que se cortan en ella.

El informe económico usa además:

```
Ingreso   = suma de precios de venta de las piezas
Maquinaria = T (horas) * tarifa
Utilidad  = Ingreso - C - Maquinaria
```

## Función de aptitud

```
A = 1/(1 + C/C_ref) * 1/(1 + F/F_ref) * 1/(1 + T/T_ref)
```

Los objetivos se minimizan, por eso entra la inversa, y el 1 evita dividir entre cero. C_ref, F_ref y T_ref son los valores del plan First Fit Decreasing en el mismo pedido. Si FFD tiene costo 0 (todo de retazos) se usa el precio de la barra comercial más barata, y F_ref nunca es menor que 1. El plan FFD tiene aptitud 1/8 = 0.125 cuando sus tres valores son mayores que cero.

Si un plan domina a otro (no es peor en nada y es mejor en algo), su aptitud es mayor, porque cada factor baja cuando su objetivo sube. Lo prueba `tests/test_aptitud_e_informe.py`.

## Restricciones

- Cada pieza aparece exactamente una vez en el plan.
- perfil(barra) = perfil(pieza).
- nivel(aleación de la barra) >= nivel mínimo de la pieza. Se puede subir de calidad, nunca bajar.
- Una pieza cabe en el tramo r si `l = r` (se usa el tramo completo, sin corte) o si `l + k <= r`.
- Balance por barra: `L = suma de piezas + k * cortes + r`, con r >= 0.
- Usos de cada retazo <= unidades en inventario.

El decodificador solo ofrece opciones que cumplen todo esto, así que cualquier cromosoma da un plan válido. `verificar_plan` lo comprueba por separado en cada plan que se muestra.

## Rangos de valores

| Variable | Mínimo | Máximo |
|---|---|---|
| p_i, a_i, m_i, s_i | 0 | menor que 1 |
| C | 0 (todo de retazos) | cada pieza en su barra compatible más cara |
| F | 0 | N (una barra por pieza) |
| T | t_carga (una sola barra sin cortes) | N * (t_carga + t_corte + t_ajuste) |
| A | mayor que 0 | menor que 1 |

Entradas: longitudes y cantidades enteras positivas; precios con máximo dos decimales; pérdida por corte entera no negativa; tiempos positivos con máximo tres decimales; población entera >= 3; generaciones entera >= 0; probabilidades entre 0 y 1; semilla entera no negativa.

## Estructuras de datos

- Cromosoma: `list[float]` de longitud 4N. Se cruza y muta posición por posición.
- `Pieza`, `Fuente` (barra comercial o retazo), `BarraPlan` y `Plan`: dataclasses inmutables en `modelo.py` y `plan.py`.
- Materiales: diccionario `aleación -> nivel`.
- `Problema.candidatas`: para cada pieza, una tupla precalculada con las fuentes compatibles donde cabe. Evita revisar todo el catálogo en cada decodificación.
- Existencias de retazos: diccionario `id -> unidades` que el decodificador va descontando.
- Población: lista de `Individuo` (claves, plan, aptitud, rango y distancia de diversidad).
- Archivo de no dominados: conjunto de vectores (C, F, T).
- Frente exacto: diccionario `máscara de bits -> lista de puntos`, una entrada por subconjunto de piezas.

## Algoritmo

1. Validar datos y configuración.
2. Crear P cromosomas con claves al azar (generación 0).
3. Decodificar y calcular C, F, T y A de cada uno.
4. Clasificar por frentes de dominancia y distancia de diversidad.
5. Repetir G veces: elegir padres por torneo binario, cruzar (uniforme, probabilidad 0.8), mutar (1/(4N) por gen), decodificar y evaluar a los hijos, y quedarse con los mejores P entre padres e hijos sin perder nunca al de mayor aptitud.
6. Mostrar el plan de mayor aptitud y dos alternativas del primer frente.

Presupuesto: P * (G + 1) evaluaciones. Con los valores por defecto, 50 * 201 = 10,050.
