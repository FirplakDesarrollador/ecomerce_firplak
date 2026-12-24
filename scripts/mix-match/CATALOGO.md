# Registro del catálogo Mix & Match (Opción D)

`catalogo-mix-match.json` es la única lista de lo que existe en el Mix & Match: ambientes, acabados,
muebles, lavamanos, cruces compatibles (con fuente) y cruces no ofrecidos. De él leen:

| Quién | Qué toma del registro |
|---|---|
| `scripts/modelos-3d/escena-v4.py` | ambientes y su función constructora |
| `scripts/modelos-3d/render-capas-v4.py` | qué capas renderizar y con qué fuente 3D; renderiza solo lo que falta |
| `scripts/mix-match/publicar-capas-v4.py` | manifiesto, cruces, controles y hojas de revisión |
| `pruebas-unitarias/opcionD.test.ts` | expectativas (piezas, cruces, no ofrecidos, conteos) |
| `pruebas-e2e/opcionD.spec.ts` | recorrido de cruces (vía manifiesto) |
| Web (`catalogoOpcionD.ts`) | nombres y orden de muebles y lavamanos (vía manifiesto) |

## Flujo de trabajo

1. Editar `catalogo-mix-match.json` (ver casos abajo).
2. Prueba rápida: `blender -b -P scripts/modelos-3d/render-capas-v4.py -- faltantes --prueba`
   (16 muestras al 50 % en `capas/prueba/`, no toca nada publicado).
3. Lote: `blender -b -P scripts/modelos-3d/render-capas-v4.py -- faltantes`
   Solo renderiza las capas nuevas o cuyas entradas cambiaron (huellas en `capas/huellas.json`).
   `--forzar` re-renderiza todo; `--solo <id>` limita a una pieza.
4. Publicar y controlar: `python scripts/mix-match/publicar-capas-v4.py`
5. Pruebas: `npx vitest run`, `npx tsc --noEmit`, `npx eslint .`,
   `URL_BASE=http://localhost:<puerto> npx playwright test pruebas-e2e/opcionD.spec.ts`.

## Casos

- **Nuevo lavamanos**: agregar en `lavamanos` (STL de Fusion en mm, eje `arriba`) y sus cruces con fuente.
  El render lo ancla por contacto sobre la tapa del grupo de corte y asienta la grifería en su perforación.
  Si no es del primer grupo (`tapa-48`), declara `grupo_corte`; con `fuente.tapon` (STL en el mismo marco)
  el tapón del desagüe sale con el material de la grifería. Solo cruza con muebles de su grupo.
- **Nuevo mueble**: agregar en `muebles` con `fuente` (`obj` con su transformación, o `stl` en mm que se
  ancla al plano de contacto del grupo), `medida`, `grupo_corte`, `acabados`, `estados` y sus cruces. Se
  renderiza su capa y su sombra en cada ambiente. Un `stl` puede ir en piezas (`carpeta` + `piezas`, cada
  una con `veta` `vertical` u `horizontal` y la manija con `material: manija`). Si su tapa difiere del
  grupo, el render falla con el motivo.
- **Nueva medida (grupo de corte)**: agregar en `grupos_corte` el grupo con su `mueble_corte` y sus
  `poceta_limites_m`; sus muebles y lavamanos lo declaran en `grupo_corte`. La web habilita la medida en el
  selector cuando hay muebles de ella y las flechas recorren solo los muebles de la medida elegida.
  Ejemplo: `tapa-48x38` (Básico elevado 48x38 + Eco, 2026-12-11).
- **Nuevo acabado de mueble**: agregar en `acabados` (textura) y en `acabados` de cada mueble que lo
  ofrece, más los cruces con ese acabado. La muestra del selector debe existir en `ACABADOS_D`.
- **Nueva grifería en la Opción F**: entrada en `griferia_acabados` con su `material` y los `lavamanos` que la
  muestran. Si es otra forma (Vivaldi y Voga, 2026-12-22) lleva además `modelo` (`id` y `script` de
  `assets-fuente/banos-ia/modelos-3d/griferias/`, mm, eje de la perforación en el origen) y `lienzo_arriba_px`,
  porque puede ser más alta que el marco. Luego:
  `blender --factory-startup -b -P scripts/modelos-3d/render-capas-v5.py -- griferia --acabado <id>` y
  `python -X utf8 scripts/mix-match/agregar-griferia-v5.py <id> --publicar --sin-hojas`.
  Con `modelo` se publica también un `retoque` por lavamanos (sombra y reflejo de esa grifería sobre la loza).
  Si se regeneran las cáusticas suaves de un ambiente, volver a publicar estas griferías.
- **Nuevo ambiente**: escribir `ambiente_<id>()` en `escena-v4.py` (elementos modelados en 3D, marcas
  `cuarto`/`decoracion`/`acento`, nada en el espacio de montaje ni en la sombra del mueble) y su entrada en
  `rasgos_ambiente()`. Greybox de revisión sin tocar el encuadre:
  `blender -b -P scripts/modelos-3d/escena-v4.py -- revision-ambiente <id> --muestras 128`
  (deja `greybox-<id>.blend`, `-vacio.png`, `-con-producto.png`, `-sin-juntas.png` y sus rasgos).
  Generar y validar la placa (`validar-fondo-v4.py`, flujo VIBEWORKFLOW 87890707) y agregarlo en `ambientes`.
  Solo se renderizan sus sombras. Ejemplo: `salvia` (2026-12-01).
- **Cambio de cámara o vista**: no se hace aquí; es el flujo de reset (VIBEWORKFLOW dffb6324), que crea
  una escena nueva.

## Validador de fondos

`validar-fondo-v4.py` mide líneas (uniones, esquina, repisas, cornisa) contra la línea proyectada desde el 3D
y objetos por plantilla de gradiente contra el greybox sin juntas. Antes de confiar en él en un ambiente
nuevo: greybox contra sí mismo = 0 px y un desplazamiento sintético conocido se mide igual (bug 038).

## Límites conocidos

- Solo estado `cerrado`; cada grupo de corte tiene su mueble de corte (`tapa-48`, `tapa-48x38`).
- Lavamanos con un solo color y grifería negra dentro de su capa: un color nuevo de lavamanos o de
  grifería requiere decidir antes si la grifería pasa a capa propia (cambia manifiesto y UI).
