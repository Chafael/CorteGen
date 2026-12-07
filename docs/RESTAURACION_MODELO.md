> La versión 2.2.1 incorpora **Catálogo variado** como escenario inicial, con
> siete materiales. El snapshot original aquí descrito sigue disponible para
> regresión. Ver [base variada](BASE_VARIADA.md).

# Restauración del modelo y cierre de la revisión

Esta versión conserva las cuatro claves p/a/s/h y NSGA-II con J posterior.
Recupera datos y comprobaciones omitidas durante la integración. No reintroduce
niveles de calidad ni una sustitución automática por material «superior».

## Materiales y pedidos

`Material` identifica aleación y temple. Cada pieza, barra física de inventario
y oferta comercial lleva `material_id`. La geometría es independiente: dos
barras pueden compartir perfil y diferir en material. Los remanentes conservan
la fuente y, por tanto, su material. La identidad del material se conserva al
generar pedidos, expandir cantidades, optimizar, verificar y exportar resultados.

La compatibilidad es direccional: material **requerido → disponible**. La
coincidencia exacta está permitida. Cualquier otro par exige una entrada en
`compatibilidad_materiales`, con fundamento y fuentes registradas. No se
infiere transitividad, simetría, jerarquía ni equivalencia por número de serie.
Una regla de sustitución no convierte en compatible una herramienta con otro
material: también se comprueba el material real de la fuente en la configuración.

La base documental acordada contiene 16 referencias Cuprum en **6061-T6**.
Esta restauración conserva ese alcance y no inventa equivalencias entre temples
o aleaciones para producir una matriz más grande. La matriz visible muestra
la diagonal de coincidencia exacta. El cargador admite catálogos explícitos con
más materiales y reglas fundamentadas. Una prueba con regla sintética comprueba
el mecanismo; no constituye una regla del catálogo de producción.

La entrega exacta sin corte también exige perfil y material compatibles. Un
ahorro de longitud no permite entregar un material diferente del solicitado.

## Fichas, matrices y datos documentales

Se restaura el snapshot acordado en `datos/planificacion/catalogo_documental.json`.
Contiene las referencias y matrices documentales originales, incluidas razones
de exclusión. El escenario ejecutable incorpora:

- Perfiles: sección, ancho/diámetro, altura, pared, fabricante, dado y fuentes.
- Máquinas: modelo, RPM, montaje de disco/eje, capacidades por sección, mínimos,
  estado inicial y fuentes.
- Discos: SKU, diámetro, eje, dientes, kerf, RPM máximas, uso y fuentes.
- Configuraciones: pareja máquina–disco declarada, RPM, material admitido, kerf,
  avance equivalente simulado, mínimos y fuentes.

Se conservan cinco máquinas, cinco discos, once configuraciones, 48 ofertas
ilimitadas y 32 barras completas iniciales. El precio, el avance equivalente y
los tiempos auxiliares siguen siendo supuestos académicos intercambiables.
Las RPM no se convierten en un gen ni sustituyen la fórmula del tiempo.

El cargador y el núcleo contrastan las configuraciones declaradas con:

1. Perfil y material solicitados y disponibles.
2. Forma y dimensiones frente a capacidades de máquina. Rectangulares: lado
   mayor como ancho sobre mesa. Redondos: diámetro y admisión explícita.
3. Diámetro y eje de montaje, RPM de máquina/configuración y máximo del disco.
4. Coincidencia del kerf de la configuración con su disco.
5. En cada atención: entrada y pieza mínimas, accesorios, habilitación y espacio
   para la pieza más el kerf específico.

Una importación que contradiga su propia matriz se rechaza. No se mantiene
artificialmente un 1 porque el ID del perfil sea el mismo. Las capacidades se
usan como envolventes del modelo académico según los fundamentos previamente
reunidos; no se presenta la combinación como una homologación industrial.

## Interfaz y trazabilidad

Las cinco pestañas principales se mantienen. En Base de conocimiento se
consultan Materiales, Perfiles, Catálogo de compras, Herramientas y máquinas,
Compatibilidad, Tiempos de referencia y Fuentes documentales.

Compatibilidad separa cuatro matrices: requerido/disponible, máquina/disco,
perfil/configuración y material/configuración. Las fuentes están identificadas
en las fichas y tienen enlaces consultables. Se muestran los accesorios
requeridos y los disponibles; no son variables del AG.

Pedidos e Inventario incluyen Material (aleación–temple). En las versiones de
Streamlit que admiten `format_func`, los selectores de perfil muestran su ficha
legible conservando el ID interno. Las versiones anteriores conservan el ID y
permiten consultar la ficha completa en Base de conocimiento.

La hoja de corte diferencia material requerido y utilizado, aleación, temple,
modelo de máquina, SKU y RPM. El resumen de barras y los remanentes identifican
su material. La vista 3D mantiene su pestaña y su representación esquemática de
longitud; no simula mecánica de perfiles o duración de traslados.

JSON conserva datos, reglas, referencias, supuestos y procedencia. Excel incluye
Materiales, Fuentes documentales y Procedencia, además de las hojas de planes.
El JSON no necesita consultar sitios externos para repetir el cálculo.

El esquema 1.1 exige fichas técnicas y materiales explícitos. El esquema 1.0 se
mantiene para los ejemplos abstractos, con material explícito y sin atribuirles
capacidades industriales inexistentes. Una importación antigua que omitió
`material_id` se rechaza con un mensaje de migración: no se adivina un material
para los pedidos ni el stock del usuario. Los ejemplos entregados ya están
actualizados.

## Explicación de estados y eventos

Cada evento conserva disco, medida ajustada y barra colocada antes y después.
Los traslados identifican estación de origen y destino. La tabla muestra esos
cambios junto con pieza, pedido, barra, duración y reloj acumulado. La
verificación vuelve a reproducir la secuencia y rechaza una traza alterada.
El balance de longitud antes/después de cada atención permanece disponible.

Los datos añadidos explican por qué se cobra una operación; no añaden tiempos
que no existían ni modifican las cuentas de los ejemplos publicados.

## Ejecución y cancelación

La búsqueda se ejecuta en un trabajador de la sesión con su escenario
inmutable, configuración, pesos iniciales y firma de entradas. Ese trabajador
no llama a Streamlit. La interfaz consulta el progreso y permite seguir
navegando. No puede iniciar otra búsqueda mientras el trabajo esté activo.

**Cancelar búsqueda** solicita una parada cooperativa al terminar la generación
en curso. Se completa primero la población inicial si aún no ha terminado.
El resultado conserva únicamente individuos con planes completos, el archivo,
las generaciones y evaluaciones realmente terminadas y el motivo de parada.
No se presenta un pedido parcial ni una corrida cancelada como presupuesto
completado. Una generación especialmente costosa puede retrasar la respuesta a
la cancelación; el botón no interrumpe un corte o evaluación a medias.

Cambiar entradas mientras se busca no cambia el escenario del trabajador. Al
terminar, la firma impide presentar sus resultados como si pertenecieran a las
entradas nuevas. Cambiar pesos o tarifa puede recalcular la recomendación o el
informe sobre el archivo de la búsqueda realizada.

El JSON de una corrida cancelada registra el presupuesto solicitado y las
generaciones completadas. La consola reproduce por defecto las generaciones
completadas; `--generaciones` puede sobrescribirlas. No se promete continuar
exactamente una búsqueda cancelada desde su estado del RNG. Cerrar la sesión
o el servidor no es una pausa persistente ni sustituye el botón de cancelación.

## Comparación experimental del mismo modelo

El protocolo histórico se conserva como referencia. El nuevo comando es:

```bash
python -m experimentos.protocolo_rectificado --piloto
python -m experimentos.protocolo_rectificado
python -m experimentos.protocolo_rectificado --sensibilidad
```

El piloto mantiene **30 semillas (42–71)** y seis familias, con **P=12/G=8**
(108 evaluaciones por corrida). El comando sin `--piloto` usa P=100/G=200
(20100 evaluaciones). Los dos comandos no representan el mismo presupuesto.

Familias: perfil único, pedidos combinados, perfiles que exigen estaciones
diferentes, borde de kerf, inventario escaso y repetición/cambio de medidas.

NSGA-II y búsqueda aleatoria usan exactamente el mismo presupuesto de
individuos y el mismo constructor, materiales, estados y evaluación. La
heurística procesa longitudes descendentes, primera barra abierta factible,
fuente de menor desembolso y configuración de menor kerf. Evalúa un único plan:
se informa ese presupuesto y no se lo oculta como otra población evolutiva.

Se exportan corridas individuales, escenarios completos, referencias, pesos,
semillas, parámetros, huellas SHA-256 de los módulos, C/T/F del plan de menor J,
diversidad y tiempos de cómputo. El resumen contiene media, mediana, desviación,
mínimo y máximo de J. Comparar solo J no mide toda la calidad multiobjetivo.

La enumeración exacta recorre decisiones físicas y secuencias con los mismos
estados de estaciones y fuentes. Reconstruye claves que reproducen sus planes.
Solo certifica su frente cuando termina exhaustivamente; si alcanza el límite
de tamaño o nodos, produce un error explícito, no un certificado parcial.

`--sensibilidad` agrega experimentos independientes: tiempos de manipulación,
cambios y corte ×0.5/×2; umbral de remanente 150/300/600 mm; pesos base,
prioridad al costo y prioridad al tiempo. Cada escenario recalcula referencias
antes de buscar. Cambiar pesos después de una sola búsqueda no sustituye este
experimento.

La evidencia del piloto se guarda en `resultados/rectificado`. No demuestra
superioridad universal del AG: con este presupuesto pequeño, la heurística
puede conseguir un menor J y deben conservarse esos resultados. La versión
completa y la sensibilidad completa quedan disponibles mediante los comandos;
no se afirma haber ejecutado sus presupuestos si solo se entregan cifras del
piloto.
