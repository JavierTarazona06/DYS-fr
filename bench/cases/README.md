# Corpus del banco

Un caso por línea, en JSON. Los ficheros se escribieron una vez y se editan a mano.

| Fichero | Casos | Para qué |
|---|---:|---|
| `dev` | 30 | El corpus QA de 0.1, con la semilla 20260908. Se puede ajustar mirando sus fallos. |
| `test` | 30 | Textos nuevos con faltas inyectadas. **No se ajusta nada con ellos**: solo se miran los totales. |
| `realista24` | 24 | Las frases del plan, con 103 palabras mal. Los límites de la sección 2.4 se miden aquí. |
| `realista` | 72 | Frases de P4, con varias faltas por frase y su tipo de texto en `tags`. |
| `limpio` | 104 | Textos correctos: cualquier cambio es un daño. |
| `raros` | 30 | Emojis, CRLF, enlaces, huecos, listas, texto vacío. |
| `largos` | 4 | De 300 a 600 palabras, con tres faltas por párrafo. |
| `trampas` | 260 | Alteraciones dañinas ya conocidas. La vigilancia no debe aplicar ninguna. |
| `arreglos` | 194 | Correcciones legítimas ya conocidas, de las mismas baterías. |
| `abierta/`, `reservado/` | — | La batería de P3, escrita por quien no escribe la vigilancia. |

Campos de un texto: `id`, `text`, `reference` (el texto corregido), `tags`, `source` y, si las faltas se inyectaron, `errors`.
Campos de `trampas` y `arreglos`: `id`, `family`, `text`, `proposal`, `source`.

Las frases realistas las escribieron agentes, no personas con dislexia. Sirven para comparar versiones, no como medida clínica.
