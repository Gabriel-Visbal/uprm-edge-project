# UPRM Edge - Subproyecto 2

El objetivo del Subproyecto 2 es extender el lexer y el parser del Subproyecto 1 para construir un intérprete de UPRM Edge (`.uedge`). El intérprete debe ejecutar el núcleo común del lenguaje y aplicar las reglas del track Memory-Aware.

## Materiales del Subproyecto 2

- [Instrucciones oficiales](UPRM-Edge-Subproject2-Instructions.pdf). Describen la interfaz de ejecución, las reglas del lenguaje y los criterios de evaluación.
- [Casos del núcleo común](Core%20Files-20261201/). Incluyen 11 programas que cubren números negativos, llamadas, recursión, bucles, aritmética y errores de ejecución.
- [Casos del track Memory-Aware](Memory%20Track%20Files-20261201/). Incluyen 8 programas para verificar el presupuesto de memoria por llamada y los errores cuando se excede.

Los comentarios al inicio de cada programa indican la salida y el resultado esperados.

## Requisitos de ejecución

El evaluador ejecutará el intérprete con `python your_interpreter.py programa.uedge`. La salida del programa va a `stdout` y una ejecución exitosa devuelve el código `0`. Los errores se reportan en `stderr` y devuelven el código `1`.

Para probarlo desde la raíz del repositorio, instala PLY en tu entorno de Python y ejecuta un caso del track Memory-Aware.

```bash
python -m pip install ply==3.11
python your_interpreter.py "Memory Track Files-20261201/01_buffer_report.uedge"
```

## Materiales del Subproyecto 1

- [Lexer y parser](src/) que sirven de punto de partida para el intérprete.
- [Instrucciones del Subproyecto 1](UPRM-Edge-Subproject1-Instructions.pdf) y [guía de selección del track](UPRM-Edge-Track-Selection-Guide.pdf).
- Casos de referencia del lexer y parser para [programas válidos](Valid%20Core%20Programs-20261016/), [programas inválidos](Invalid%20Core%20Programs-20261016/) y [el track de memoria](Memory%20Track-20261016/).

## Forma de trabajo

1. Cree una rama para cada cambio: `feature/nombre-corto` o `fix/nombre-corto`.
2. Mantenga cada cambio enfocado y descríbalo en un pull request.
3. Antes de solicitar revisión, pruebe los programas afectados y anote el resultado en el pull request.
4. No suba archivos temporales, binarios generados ni credenciales.

## Equipo

| Integrante |
| --- |
| Gabriel Visbal |
| Jan Morales |
| Enrique Vilela |
