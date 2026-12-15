# Resultados guardados

`v01.json` es la línea base: el modo ligero de 0.1 (LanguageTool, spaCy y la puerta final) medido con el mismo evaluador que la versión 2.

El adaptador que la medía se retiró con el código de 0.1. Para repetirla hay que volver al commit `821b8a1`:

```
python -m bench --pipeline bench.legacy_adapter:v01 --h4 --out bench/results/v01.json
```

`e1/` tiene las medidas de la unión y `e2/` las de la auditoría ([docs/audit-2.0.md](../../docs/audit-2.0.md)): `quality.json` es el banco y `installed.json`, el programa instalado.

El JSON del banco no lleva fechas ni tiempos: si el código y LanguageTool no cambian, sale igual byte a byte. `h4_historic` es la medida antigua, en la que LanguageTool corrige su propio examen. No se usa para decidir nada.
