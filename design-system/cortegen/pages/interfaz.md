# Interfaz de CorteGen (reglas de página)

Estas reglas mandan sobre `MASTER.md` en lo que se indica. Lo demás se toma del MASTER tal cual.
Generado y ajustado con el skill UI UX Pro Max.

## Qué cambia respecto al MASTER

**Paleta.** El MASTER propone azul `#1E40AF` con ámbar `#D97706`. Lo cambiamos por la paleta
"Industrial slate" del mismo skill (búsqueda `industrial neutral slate --domain color`, tipo de producto
Inventory & Stock Management). Razón: el equipo eligió gris porque en un problema de cortes el gris
neutro deja resaltar los colores de las piezas y de los clientes, y no compite con ellos. Un azul de marca
se confundiría con el azul del primer cliente en las gráficas.

| Uso | Color |
|-----|-------|
| Primario (botón principal, foco, borde de indicadores) | `#334155` |
| Primario oscuro (portada, hover del botón) | `#1E293B` |
| Secundario | `#475569` |
| Fondo | `#F8FAFC` |
| Tarjetas | `#FFFFFF` |
| Fondo tenue (barra lateral, encabezado de tablas) | `#F1F5F9` |
| Bordes y rejilla | `#E2E8F0` |
| Texto | `#0F172A` |
| Texto secundario | `#475569` |
| Éxito (fin del pedido en el taller) | `#047857` |

Contraste: `#0F172A` y `#475569` sobre `#F8FAFC` superan 4.5:1; blanco sobre `#334155` también.

**Colores de datos.** No se tocan: azul, naranja, agua y amarillo para clientes, en orden fijo. Ningún
dato depende solo del color: las barras llevan medida y cliente como texto, y las gráficas tienen leyenda.

## Lo que se conserva del MASTER

- Estilo Data-Dense Dashboard: tarjetas de indicadores en fila, padding de 10 a 12 px, separación de 8 px.
- Tipografía: Fira Sans para texto, títulos y cifras (con números tabulares), en 17 px de base para que se lea
  sin esfuerzo. Fira Code solo en medidas del taller y datos técnicos. Cambiamos los títulos de Fira Code a
  Fira Sans porque la app la usa gente que no es del área y la letra monoespaciada se sentía técnica. Las fuentes van dentro del proyecto en `static/fuentes` (licencia OFL), así la
  interfaz se ve igual sin internet.
- Sombras suaves (`sm` en reposo, `md` al pasar el cursor), sin desplazar el elemento.
- Transiciones de 150 a 300 ms en botones y pestañas; nada cambia de golpe.
- `cursor: pointer` en todo lo que se presiona y anillo de foco visible para teclado.
- Sin emojis como iconos.

## Animación (Taller en vivo)

- Solo se anima una cosa: la barra en la mesa con el disco. Lo demás se redibuja sin movimiento propio.
- La animación arranca solo cuando el usuario presiona Reproducir y se puede pausar o mover con el deslizador.
- Con "reducir movimiento" activado en el sistema, el disco no gira ni hay chispas; el corte se marca con
  una línea fija naranja. El tiempo y las piezas avanzan igual.
- El resumen final se anuncia a lectores de pantalla (`role="status"`).
