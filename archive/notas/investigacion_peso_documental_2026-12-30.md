# Peso documental: cuánto, dónde y por qué (2026-12-30)

**Motivo:** la documentación creció por acumulación (77 notas, índices y
métricas que se regeneran a mano) y la pregunta es si el volumen ayuda o
está empezando a costar más de lo que ahorra.

## Medición (este repo, 2026-12-30)

| Pieza | Tamaño |
|---|---|
| `archive/notas/` (77 notas + índice) | 12.568 líneas, 3,7 MB |
| Markdown total fuera de `docs/outputs/` | 116 archivos, 16.532 líneas |
| `README.md` | 467 líneas |
| `docs/api/README.md` | 437 líneas |
| `fi/README.md` | 307 líneas (con foto fechada al 2026-12-20) |
| `CONTRIBUTING.md` | 196 líneas |
| Código Python | 295 archivos, 65.596 líneas; docstrings 29,3 % (`interrogate`) |

El archivo de notas es el 76 % de todo el markdown en prosa. Lo demás es
acotado. La pregunta «¿es exagerada?» se responde por partes.

## Lo que la práctica recomienda

- **El mínimo que evita un error caro.** Documentar todo es un costo
  operativo permanente: cada página puede envejecer, y una página vieja es
  peor que ninguna porque se le cree [1](https://medium.com/beer-and-servers-dont-mix/the-documentation-graveyard-bc1ba3872cda).
  La regla práctica: «¿qué es el mínimo que evita que el siguiente cometa
  un error caro?» — y documentar el *porqué* de las decisiones, no el qué
  del código [2](https://www.jamesrossjr.com/blog/software-documentation-best-practices)
  [3](https://dev.to/eabald/good-documentation-explains-the-decision-not-just-the-code-47ja).
- **Cuatro tipos, una página cada uno (Diátaxis).** Tutorial, how-to,
  referencia y explicación responden preguntas distintas; mezclarlas en una
  página es la fuente habitual de la confusión
[7](https://lucasaguiar.xyz/posts/diataxis-technical-documentation-guide-2026/) (vía [4](https://carets.app/articles/diataxis-framework-documentation-four-kinds-readme-markdown)).
El README mezcla los cuatro tipos; la receta es corto y con enlaces
[4](https://carets.app/articles/diataxis-framework-documentation-four-kinds-readme-markdown).
- **Purgar sin piedad.** Lo que nadie lee y nadie mantiene debería salir:
  auditar más de lo que se crea es señal sana [2](https://www.jamesrossjr.com/blog/software-documentation-best-practices).
  Toda nota necesita dueño y fecha de revisión; lo viejo se archiva con
  estado explícito, no conviviendo en silencio con lo vigente
  [5](https://rampstack.co/skills/documentation-strategy).
- **Docs como código, con chequeos de deriva.** Markdown en el repo,
  revisado en el mismo PR, con CI que grite cuando la realidad y el texto
  se separan [6](https://shiftasia.com/column/software-documentation-best-practices-making-systems-easier-to-maintain/).
- **Costo de contexto.** Cada línea de prosa compite con el código en la
  ventana de contexto de quien (o lo que) lee el repo [1](https://medium.com/beer-and-servers-dont-mix/the-documentation-graveyard-bc1ba3872cda).
  En un repo pensado para agentes, el volumen no es gratis.

## Diagnóstico de este repo

**Ya está bien:** docs-as-code con CI anti-deriva (índice de notas,
métricas, contrato), comentarios del porqué exigidos por CONTRIBUTING,
referencia generada desde los datos (`docs/api/`), y el MCP diseñado con
dos herramientas para no pagar 90 fichas de contexto.

**El exceso, con evidencia local:**

1. **El archivo creció sin política de salida ni de formato.** 77 notas,
   12.568 líneas, sin dueño ni fecha de revisión. Mezclan dos tipos:
   decisiones (explicación, envejecen bien) y mediciones fechadas
   (referencia con fecha de vencimiento). Las segundas ya mienten sin
   avisar: notas anteriores citan conteos de workflows (27/19/8) que hoy
   son otros (28/19/9). Es el «falso positivo de confianza» clásico.
2. **La fricción por cambio es el costo visible.** Dos veces una nota o
   una métrica sin regenerar dejó la auditoría web en rojo (documentado
   en `bugs_fase2_aplicada_2026-12-30.md`). El sistema funciona, pero
   cobra peaje en cada PR que toca prosa.
3. **El scaffolding de docstrings está desbalanceado.** CONTRIBUTING
   exige Google completo (`Args`/`Returns`/`Raises`) en lo tocado,
   mientras `interrogate` mide 29,3 % de cobertura en el repo: la carga
   cae sobre quien edita, no donde más se lee. La práctica pide
   proporción: completo en la API pública, una línea («qué + porqué») en
   el helper interno [3](https://dev.to/eabald/good-documentation-explains-the-decision-not-just-the-code-47ja).
4. **El README hace cuatro trabajos** (problema, datos, cómo consumir,
   decisiones, métricas). 467 líneas no es escandaloso, pero cada bloque
   de métricas es otro sitio que regenerar.

## Recomendaciones

**Adoptadas en este cambio** (política en CONTRIBUTING + preámbulo del
índice): mapa de tipos para este repo, archivo congelado (no se
reescriben notas; corrección = nota nueva y breve que cita), cifras
fechadas solo en artefactos generados, nota nueva de una página
(decisión: qué/porqué/alternativa; medición: método, número y comando),
docstring proporcional (el gate ya salta los cortos: o completo o una
línea, sin scaffolding a medias), README como puerta con enlaces.

**Quedan para decidir:** (a) poda anual del archivo por un dueño con
fecha — marcar obsoletas sin borrar evidencia; (b) la foto fechada de
`fi/README.md` (307 líneas con conteos al 2026-12-20): mover el estado a
los artefactos del pipeline y dejar el README en cómo/flujos; (c) si el
trinquete de pydoclint se queda como está (cobertura solo en lo tocado)
o se amplía a API pública completa. No-goal explícito: borrar o
reescribir notas existentes.
