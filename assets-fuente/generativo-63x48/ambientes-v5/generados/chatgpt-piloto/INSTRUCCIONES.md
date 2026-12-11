# Piloto ChatGPT por capas — Mix & Match Opción F (Moderno · Vitelli Soder · Oslo)

Flujo VIBEWORKFLOW 87890707, rama "Pase fotorrealista por capas". 2 ediciones en la app de ChatGPT, ejecutadas por Claude en Chrome con los prompts `prompt-1-maestra.txt` y `prompt-2-fondo.txt` (incluyen las condiciones del flujo: registro de píxel, forma y color de producto de catálogo, luz y sombras fijas, sin desenfoque/viñeta/grano que rompan la recombinación).

## Reglas para las dos ediciones
- Sube el **archivo PNG de esta carpeta**, no una captura de la web (la captura trae botones, degradado y otro encuadre, y no se puede alinear con las capas).
- Usa **un chat nuevo** para cada edición.
- Pide formato **horizontal 3:2** y descarga en la máxima resolución que ofrezca.
- No pidas cambios extra en el mismo chat (cada vuelta redibuja un poco más).

## Edición 1 — Imagen maestra
Adjuntar: `entradas/1-maestra-entrada.png`

Prompt:
> Sin modificar arquitectura, colores, composición, encuadre ni cámara, mejora esta imagen para que sea como una foto realista de arquitectura profesional. Añade los detalles faltantes para que sea muy real y corrige errores de iluminación y sombras. Conserva exactamente la forma, el tamaño y la posición del lavamanos blanco (su poceta rectangular, su borde y el desagüe), del mueble de madera con sus cajones y del grifo negro. Formato horizontal 3:2.

Guardar el resultado como: `salidas/1-maestra.png`

## Edición 2 — Fondo vacío
Adjuntar, en este orden: `entradas/2-fondo-entrada.png` y `salidas/1-maestra.png`

Prompt:
> Mejora la PRIMERA imagen para que sea como una foto realista de arquitectura profesional, con el mismo nivel de realismo, la misma luz, el mismo color y los mismos materiales de la SEGUNDA imagen. Sin modificar arquitectura, colores, composición, encuadre ni cámara de la primera imagen. El espacio bajo la pared debe quedar vacío: no agregues mueble, lavamanos ni ningún objeto nuevo. Formato horizontal 3:2.

Guardar el resultado como: `salidas/2-fondo.png`

## Después
Avísale a Claude. Él normaliza al lienzo (1800×1200), mide la deriva (IA-1), recorta mueble y lavamanos de la maestra con sus siluetas 3D, ajusta tonos (IA-2), valida S1-S2/B1-B3 y lo publica en la Opción F para revisión. Si la maestra deforma el lavamanos, aplica la protección de forma.
