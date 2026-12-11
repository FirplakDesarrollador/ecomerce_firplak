# Imágenes con IA para baños: carpeta de trabajo

Carpeta del flujo de VIBEWORKFLOW **"Flujo de creación de imágenes con AI para baños"** (entorno FIRPLAK, área Mercadeo).
Las herramientas (Fusion, Blender, Higgsfield) vienen del flujo *"Flujo de creación de renders para Mix & Match con IA"* (`87890707-bd52-40a7-bda6-99f11af439a5`).

```
banos-ia/
├── modelos-3d/              ← fuentes 3D de referencia (la geometría del producto sale de aquí)
│   ├── lavamanos/           ← STL/OBJ/GLB de un solo lavamanos
│   ├── muebles/             ← mueble sin lavamanos
│   ├── kits/                ← mueble + lavamanos ensamblados (o piezas de un kit)
│   └── catalogo.json        ← inventario con tamaño y hash; actualizarlo al agregar archivos
├── raw/                     ← evidencias SIN modificar: lo que entrega el usuario o SharePoint
│   └── AAAA-MM-DD_<producto>_<origen>/
│       ├── 00-solicitud/    ← solo origen SharePoint: copia de la carpeta y del brief de cambios
│       ├── 01-ambiente/     ← referencias de estilo / fondo / stage (imágenes y texto)
│       ├── 02-montaje/      ← referencias de acabados, colores, vista y perspectiva
│       ├── brief.md         ← decisiones textuales con fecha, tal como se dieron
│       └── registro.json    ← índice: archivo, origen, fecha, hash, parte (1 o 2)
├── trabajo/<sesión>/        ← render base, máscaras, propuestas de Parte 1, prompts, registro de créditos
└── entregables/<sesión>/    ← imágenes finales aprobadas (formato y resolución acordados)
```

## Reglas
- **`raw/` es solo de entrada.** Se copia el archivo original con su nombre; nunca se edita ni se reemplaza. Cada ingreso se anota en `registro.json`.
- `<origen>` es `directo` (referencias por chat) o `sharepoint` (carpeta de re-render).
- El producto siempre sale del render real del archivo 3D. La IA ambienta y retoca materiales; no redibuja la pieza.
- Unidades: el STL de Fusion está en mm (escala 0,001). El OBJ de Tiziano está en cm (0,01). Siena importa con Z arriba. Ver `renders-3d/fusion-lavamanos-63x48.config.json` (configuración de `scripts/modelos-3d/render-bulk.py`).

## Catálogo inicial (23-11-2026)
| Tipo | Archivos | Origen |
|---|---|---|
| Lavamanos 63×48 | bari, genova, oslo, parma, quadratto, siena, trentino, oasis-meson | Exportados de Fusion (`renders-3d/fusion-lavamanos-63x48`) |
| Lavamanos vessel | doha 45×33, meca 35×35 | Fusion |
| Kits | doha-meca (ensambles doha y meca, mesón y salpicadero QZ); vitelli-63 + oslo (GLB) | Fusion / `public/models/muebles/vitelli-63.glb` |
| Muebles | tiziano 63×48 (OBJ + MTL, en cm) | `assets-fuente/generativo-63x48/piloto-capas/modelos` |

## Muebles 63×48 de firplak.com (09-12-2026)
Los 18 muebles 63×48 que publica firplak.com (Muebles para lavamanos) se exportaron de Fusion (proyecto Muebles > Muebles Lavamanos) por el MCP de Fusion: `modelos-3d/muebles/<slug>/`, una STL por pieza + `<slug>-completo.stl` + `ensamble.json` (pieza → grupo: acabado / manija / patas / fondo_cajon). Convención: mm, Z arriba, frente hacia -Y, X centrado, Z=0 abajo, Y=0 cara trasera (las piezas ya vienen en posición). Índice producto web → carpeta y URL: `modelos-3d/muebles/muebles-63x48-web.json`; vista rápida: `hoja-contacto-muebles-63x48.png`. Macao Life y Class comparten geometría (`macao-63x48`); Pollock es el de 2026-11-23.

Los binarios no se versionan en git (igual que el resto de `assets-fuente/`); la copia de seguridad la hace OneDrive.

## Lecciones (sesión 2026-11-23, Pollock 63x48 Tauari + Oslo 63x48)
Para minimizar correcciones del usuario (detalle en el flujo VIBEWORKFLOW d5bfdeda):
1. **Producto:** del ensamble "RENDER MBL LVM …" exportar solo piezas del mueble (traen otro lavamanos y duplicados); el lavamanos, de su propio documento. Confirmar con el usuario el render neutro con nombres de pieza antes de seguir.
2. **Ambiente:** con imagen de referencia, editar la referencia (quitar solo lo que se reemplaza). No ofrecer "baño nuevo con su estilo" por defecto. Control de fidelidad antes de mostrar placas.
3. **Acabado:** calibrar ΔE ≤2 en la Parte 1 (no al final). Tauari: hue 0,504 · sat 1,23 · val 0,78.
4. **Sombras:** shadow catcher + oclusión de contacto (`parte-2/componer-final.py`) ya en la propuesta.
5. **Grifería:** preguntar al inicio si hay 3D del SKU Firplak.
6. Scripts reutilizables: `trabajo/2026-11-23_pollock-63x48-tauari-oslo_directo/{base,parte-1,parte-2}`.
