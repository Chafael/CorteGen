> El catálogo estricto de esta guía permanece disponible. La app abre ahora
> [el ejemplo con alternativas académicas autorizadas](OPTIMIZACION_Y_ALTERNATIVAS.md).

# Base de conocimiento variada

La variedad se había establecido como objetivo del proyecto. Los documentos
posteriores concretaron solo 6061-T6 y la primera restauración reprodujo esa
limitación. El escenario vigente debe permitir estudiar materiales distintos
sin reducir la compatibilidad a una jerarquía de calidad.

## Escenario inicial

El escenario **Catálogo variado** está disponible en Base de conocimiento (`datos/planificacion/catalogo_variado.json`).
Contiene siete combinaciones de aleación y temple:

| Material | Fuente de identidad y temple |
| --- | --- |
| 6061-T6 | S01, catálogo Cuprum previamente documentado |
| 6063-T5 | MAT6063, ficha Hydro 6063, pp. 1–2 |
| 6063-T6 | MAT6063, ficha Hydro 6063, pp. 1–2 |
| 6060-T5 | MAT6060, ficha Hydro 6060, p. 1 |
| 6060-T6 | MAT6060, ficha Hydro 6060, p. 1 |
| 6005A-T6 | MAT6005A, ficha Hydro 6005A, p. 1, perfil hueco T6 |
| 6082-T6 | MAT6082, ficha Hydro 6082, p. 1, perfil hueco T6 |

Se conservan los 16 perfiles Cuprum y sus 48 ofertas/32 barras de escenario.
Se añaden cuatro geometrías académicas G01–G04: dos cuadrados huecos de medidas
distintas, un rectangular hueco y un redondo hueco. Sus dimensiones nominales
se inspiran en P02/P06/P10/P15, respectivamente. Los cuatro admiten ofertas de
los siete materiales en esta simulación. Se distinguen de los dados originales
con fabricante «Escenario académico» y referencia SIM-Gxx.

Totales: **20 perfiles, 132 ofertas, 46 barras completas, 18 piezas y nueve
pedidos**. Los siete materiales aparecen en las piezas solicitadas, las
existencias iniciales y las ofertas. Las compras siguen siendo ilimitadas;
el inventario es finito y los remanentes iniciales permanecen vacíos.

No se atribuye a Cuprum ni Hydro la venta de esos nuevos SKU, dimensiones,
precios o existencias. Las fichas acreditan las identidades del material y su
uso en familias de extrusión. Las condiciones comerciales y geometrías del
escenario son datos académicos explícitos. El catálogo original permanece
como **Catálogo base** para consultar sus fichas y repetir los ejemplos.

## Dos compatibilidades distintas

**Pedido frente a barra:** la matriz requerido/disponible es de 7 × 7. Se
permiten las siete coincidencias exactas. Los otros 42 pares permanecen en cero:
no hay una equivalencia del uso final acreditada para autorizar sustituciones.
Un 6063-T6 no atiende un pedido 6063-T5 por costar menos, tener el mismo perfil
o poder cortarse con el mismo disco. Tampoco se combinan sus piezas en una
misma barra. El material del remanente se hereda de la fuente.

**Material frente a herramienta/configuración:** se conservan las once
configuraciones de aluminio. Las fichas de discos declaran aplicación genérica
a aluminio; las fuentes de materiales documentan las aleaciones de extrusión.
Se adopta ese cruce como inferencia del modelo académico, junto con montaje,
RPM, sección, dimensiones, accesorios, mínimos y kerf. No es una homologación
por aleación ni una validación de productividad.

No se introducen ceros artificiales por aleación para forzar cambios de máquina.
Las diferencias de geometría y configuración siguen pudiendo exigirlos. No se
inventan avances o velocidades diferentes por temple: los tiempos equivalentes
se conservan por configuración. Ambas matrices están separadas en la interfaz.

## Cómo afecta al AG

El cromosoma sigue teniendo cuatro claves por pieza. Al formar sus opciones,
el constructor excluye barras y remanentes con material incompatible. La
clave de fuente elige entre las presentaciones compatibles restantes. La clave
de herramienta decide entre configuraciones factibles para la barra real.

El lote inicial y el generador conservan el material de cada pieza. Los
precios comerciales incluyen coeficientes distintos y explícitamente simulados,
que no representan una escala técnica de calidad. Se puede estudiar inventario
escaso para un material, compra de otra presentación compatible, reutilización
dentro de cada grupo, costo y cambios de estación sin alterar lo solicitado.

En Pedidos, «Perfiles y materiales disponibles» permite consultar las
combinaciones con cobertura comercial antes de ejecutar. Los perfiles P01–P16
conservan ofertas en 6061-T6; G01–G04 ofrecen los siete materiales del escenario.

## Reproducción y comprobación

```bash
python scripts/generar_catalogo_variado.py
python -m cortegen.planificacion datos/planificacion/catalogo_variado.json --optimizar --poblacion 12 --generaciones 3
```

El generador conserva las fuentes oficiales y sus IDs en el JSON. Regenerarlo
no cambia aleatoriamente precios ni stock. Las pruebas verifican preservación
del catálogo anterior, siete materiales realmente usados, cumplimiento de las
18 piezas, rechazo de otro temple aunque sea más barato, y el flujo de la app.

Los resultados experimentales guardados en `resultados/rectificado` corresponden
al escenario original y al presupuesto documentado allí. No se los presenta
como una evaluación de esta nueva base variada; las comprobaciones de esta
entrega son de integración y consistencia, sin afirmar rendimiento superior.

## Fuentes oficiales consultadas

- MAT6063 — [Hydro, Alloy 6063, revisión 06/2026](https://www.hydro.com/globalassets/01-products--services/extruded-profiles/americas/ena-resources/alloy-data-sheets/hydro_2026_data_sheet_6063-rev-062026.pdf).
- MAT6060 — [Hydro, EN AW-6060, revisión 03/2023](https://www.hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/hydro-en-aw-6060.pdf).
- MAT6005A — [Hydro, EN AW-6005A, revisión 03/2023](https://www.hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/hydro-en-aw-6005a.pdf).
- MAT6082 — [Hydro, EN AW-6082, revisión 03/2023](https://www.hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/hydro-en-aw-6082.pdf).

Consulta documental: 7 de diciembre de 2026. Las fuentes de Cuprum y de las
herramientas se mantienen en el escenario y el snapshot documental previo.
