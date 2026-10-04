# Resultados guardados

`v01.json` es la línea base: el modo ligero de 0.1 (LanguageTool, spaCy y la puerta final) medido con el mismo evaluador que la versión 2.

```
python -m bench --pipeline bench.legacy_adapter:v01 --h4 --out bench/results/v01.json
```

El JSON no lleva fechas ni tiempos: si el código y LanguageTool no cambian, sale igual byte a byte. `h4_historic` es la medida antigua, en la que LanguageTool corrige su propio examen. No se usa para decidir nada.
