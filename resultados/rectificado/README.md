# Evidencia del piloto del modelo rectificado

Implementación 2.2.0. P=12, G=8; semillas 42–71. Seis familias.
180 corridas de NSGA-II y 180 de búsqueda aleatoria, con 108 evaluaciones por corrida.
Seis planes de la heurística (una evaluación cada uno). No es la corrida de P=100/G=200.

| Escenario | Mediana J NSGA-II | Mediana J azar | J heurística |
| --- | ---: | ---: | ---: |
| perfil_unico | 0.140928 | 0.186009 | 0.116253 |
| pedidos_combinados | 0.140928 | 0.190825 | 0.116253 |
| perfiles_con_cambio | 0.107068 | 0.107068 | 0.107068 |
| borde_kerf | 0.066253 | 0.066253 | 0.066253 |
| inventario_escaso | 0.207895 | 0.250076 | 0.182742 |
| secuencia_medidas | 0.124587 | 0.173758 | 0.111729 |

Menor J es preferible para recomendar. Con este presupuesto, la heurística
supera la mediana del AG en varias familias y hay empates entre métodos.
Se conservan las corridas individuales y la dispersión; no se afirma superioridad
universal ni cobertura completa del frente por parte del AG.

La instancia pequeña certificada tiene dos piezas, 89 nodos y 76 planes completos evaluados.
Su frente exacto C/T/F es [[0, 87866, 0], [32000, 74320, 1]].
Los límites de nodos no se alcanzaron. Este certificado corresponde únicamente
a ese escenario pequeño, que se incluye completo en resumen.json.

resumen.json conserva entradas, referencias, parámetros y huellas SHA-256.
La sensibilidad completa y el presupuesto P=100/G=200 se implementaron como
opciones del protocolo; estas cifras corresponden exclusivamente al piloto base.
Las pruebas recorren además las variantes de sensibilidad de forma independiente.
