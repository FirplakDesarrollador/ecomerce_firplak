// Opción F: CLON de ../opcion-d con la escena v5 (cámara de catálogo inclinada con teleobjetivo, flujo
// VIBEWORKFLOW dffb6324). Lo único que cambia frente a opcion-d es este manifiesto, la ruta
// (RUTA_ESTUDIO_F en EstudioF) y la letra de la píldora. Opción D (opcion-d + capas-63x48) no se toca.
import manifestJson from '../../../public/images/muebles/capas-63x48-v5/manifest.json';

/** `resolution_y`: alto del recorte de los muebles a piso, más largo hacia abajo que `product_frame`. */
interface PiezaPublicada { src: string; bounds?: number[]; shadow?: string; resolution_y?: number }
type MueblesPublicados = Record<string, Record<string, Partial<Record<'cerrado' | 'abierto', PiezaPublicada>>>>;

/** Ambiente persistente: una placa vacía y una sombra auxiliar por mueble, en el lienzo completo. */
export interface AmbienteCapasD {
  id: string;
  nombre: string;
  descripcion: string;
  src: string;
  thumb: string;
  width: number;
  height: number;
  /** Franja de piso que continúa la placa por debajo del lienzo; solo se ve con un mueble a piso. */
  extension?: { src: string; height: number };
  shadows: Record<string, string>;
  /** Luz propia del ambiente: matrices 3x3 (sRGB) que llevan el producto, renderizado con la luz cálida del
   * Moderno, a la de esta placa. Las genera scripts/mix-match/luz-producto-ambiente-v5.py. */
  luz?: { producto: number[][]; lavamanos: number[][] };
  /** Capas de lavamanos y muebles con las cáusticas suavizadas solo para este ambiente ({original: suave}).
   * Las genera scripts/mix-match/suavizar-causticas-ambiente-v5.py; los demás ambientes usan las originales. */
  capas_suaves?: Record<string, string>;
  /** Accesorios de pared por medida ({medida: capa}), como la toalla o el espejo de aumento: cambian de sitio
   * cuando el mueble crece y no salen en las medidas que no traen capa (p. ej. 155). Los publica
   * scripts/mix-match/publicar-accesorios-v5.py. */
  accesorios?: Record<string, string>;
}

interface ManifestV3 {
  version: number;
  default_environment?: string;
  camera: { camera_rotation: number[] };
  environments?: AmbienteCapasD[];
  environment?: { id: string; src: string; width: number; height: number };
  product_frame: { x: number; y: number; width: number; height: number; resolution: number };
  shadow_frame: { x: number; y: number; width: number; height: number };
  basins: Record<string, { src: string; faucet: string; nombre?: string; forma?: string; medida?: string; bounds?: number[] }>;
  cabinets: MueblesPublicados;
  /** Nombres desde el registro del catálogo (scripts/mix-match/catalogo-mix-match.json). */
  cabinet_info?: Record<string, { nombre: string; descripcion: string; medida: string; elevacion_px?: number }>;
  verified_combinations: Array<{ mueble: string; lavamanos: string; acabado: string; estado: string; fuente: string }>;
  compatibility_source: string;
  /** Parejas que no se ofrecen. `sustituto`: el mueble que la web vende con ese lavamanos (un enlace viejo cae ahí). */
  not_offered?: Array<{ mueble: string; lavamanos: string; motivo: string; sustituto?: { mueble: string } }>;
  /** Grifería en capa propia (encima del lavamanos). `basins[*].src` es el lavamanos SIN grifería. */
  faucets?: {
    /** `modelo`: el acabado es una grifería comercial con su propia forma (Vivaldi, Voga), no un color de la genérica. */
    finishes: Record<string, { nombre: string; muestra: number[]; modelo?: string }>;
    default: string;
    /** `grifo`: caja del grifo solo (sin el tapón), para encuadrar miniaturas.
     * `arriba_px`: la capa sobresale esos px por encima del marco (griferías altas; cajas con y < 0).
     * `retoque`: píxeles del lavamanos que cambian con esta grifería (su sombra y su reflejo). */
    layers: Record<string, Record<string, { src: string; bounds?: number[]; grifo?: number[]; arriba_px?: number; retoque?: string }>>;
  };
}

const manifest = manifestJson as unknown as ManifestV3;

function resolverAmbientes(m: ManifestV3): AmbienteCapasD[] {
  if (Array.isArray(m.environments) && m.environments.length > 0) return m.environments;
  if (!m.environment) return [];
  const shadows: Record<string, string> = {};
  for (const [mueble, acabados] of Object.entries(m.cabinets)) {
    for (const estados of Object.values(acabados)) {
      if (estados.cerrado?.shadow) {
        shadows[mueble] = estados.cerrado.shadow;
        break;
      }
    }
  }
  return [{
    ...m.environment,
    nombre: 'Estudio',
    descripcion: '',
    thumb: m.environment.src,
    shadows,
  }];
}

/** Una cámara y un marco compartidos por todas las piezas y todos los ambientes. */
export const CAPAS_PILOTO_D = manifest;
export const AMBIENTES_D: AmbienteCapasD[] = resolverAmbientes(manifest);
export const AMBIENTE_INICIAL_D: string = manifest.default_environment ?? AMBIENTES_D[0]?.id ?? '';
export const MUEBLES_CAPAS_D: MueblesPublicados = manifest.cabinets;
export const LAVAMANOS_CAPAS_D: Record<string, { src: string; faucet: string; nombre?: string; forma?: string; medida?: string }> = manifest.basins;
export const INFO_MUEBLES_CAPAS_D = manifest.cabinet_info ?? {};

/** Muebles a piso: su tapa queda más alta que la de los elevados (80 cm). Fracción del alto del lienzo que suben
 * el lavamanos y la grifería; 0 en los elevados. */
export function elevacionMuebleD(mueble: string): number {
  return (INFO_MUEBLES_CAPAS_D[mueble]?.elevacion_px ?? 0) / (AMBIENTES_D[0]?.height || 1);
}

/** Zona ocupada por el producto (unión de los bounds publicados de lavamanos y muebles, grifo incluido)
 * en fracción del lienzo, sin los muebles a piso (ver zonaMuebleD). El escenario la usa para no recortar el producto en pantallas anchas y bajas. */
export const ZONA_PRODUCTO_D = (() => {
  const f = manifest.product_frame;
  const lienzo = AMBIENTES_D[0];
  const bounds = [
    ...Object.values(manifest.basins).map((b) => b.bounds),
    // El grifo ya no va en la capa del lavamanos: sin sus bounds el escenario lo recortaría.
    ...Object.values(manifest.faucets?.layers ?? {}).flatMap((acabados) => Object.values(acabados).map((g) => g.bounds)),
    ...Object.entries(manifest.cabinets).filter(([id]) => elevacionMuebleD(id) === 0).flatMap(([, acabados]) => Object.values(acabados).map((e) => e.cerrado?.bounds)),
  ].filter((b): b is number[] => Array.isArray(b) && b.length === 4);
  const esc = f.width / f.resolution;
  if (!lienzo || bounds.length === 0) return { top: f.y / (lienzo?.height || 1), bottom: (f.y + f.height) / (lienzo?.height || 1) };
  return {
    top: (f.y + Math.min(...bounds.map((b) => b[1])) * esc) / lienzo.height,
    bottom: (f.y + Math.max(...bounds.map((b) => b[3])) * esc) / lienzo.height,
  };
})();

/** Zona del producto para el mueble elegido. Los elevados comparten una sola (el encuadre no salta entre ellos);
 * un mueble a piso usa la suya: más arriba por su tapa y hasta el piso. */
export function zonaMuebleD(mueble: string): { top: number; bottom: number } {
  const elevacion = elevacionMuebleD(mueble);
  if (elevacion === 0) return ZONA_PRODUCTO_D;
  const f = manifest.product_frame;
  const fondo = Math.max(...Object.values(manifest.cabinets[mueble] ?? {}).map((e) => e.cerrado?.bounds?.[3] ?? f.resolution));
  return { top: ZONA_PRODUCTO_D.top - elevacion, bottom: (f.y + fondo * f.width / f.resolution) / AMBIENTES_D[0].height };
}

/** Tope del producto con la grifería por defecto: de aquí se mide el aire de arriba, para que sumar griferías más
 * altas no mueva el encuadre. `ZONA_PRODUCTO_D.top` (la más alta) solo garantiza que ninguna se recorte. */
const TOPE_BASE_D = (() => {
  const f = manifest.product_frame;
  const y = Object.values(manifest.faucets?.layers ?? {}).flatMap((acabados) => Object.values(acabados))
    .filter((g) => !g.arriba_px).map((g) => g.bounds?.[1]).filter((v): v is number => typeof v === 'number');
  return y.length ? (f.y + Math.min(...y) * f.width / f.resolution) / AMBIENTES_D[0].height : ZONA_PRODUCTO_D.top;
})();

/** Borde superior del lienzo (px, ≤ 0) dentro de un escenario de `altoEscenario`, con el lienzo a `alto`.
 * Los muebles elevados comparten una zona (el encuadre no salta entre ellos); uno a piso usa la suya. */
export function encuadreLienzoD(altoEscenario: number, alto: number, mueble = ''): number {
  // Regla de tercios: el conjunto grifo + lavamanos + mueble va centrado en el escenario (celda central de la
  // cuadrícula 3x3), en escritorio y en móvil. Límites: el lienzo (con su franja de piso) siempre cubre el
  // escenario, el grifo nunca se recorta y, si cabe, el mueble se ve entero.
  const zona = zonaMuebleD(mueble);
  const tope = TOPE_BASE_D - elevacionMuebleD(mueble);
  const centrado = altoEscenario / 2 - (tope + zona.bottom) / 2 * alto;
  const lienzoTotal = alto * (1 + (AMBIENTES_D[0].extension?.height ?? 0) / AMBIENTES_D[0].height);
  const aireMinimo = -(zona.top - 0.006) * alto; // el grifo nunca se recorta
  const bajo = Math.max(altoEscenario - lienzoTotal, aireMinimo);
  const alto_ = Math.min(0, altoEscenario - (zona.bottom + 0.004) * alto);
  return Math.max(bajo, Math.min(alto_, centrado));
}

export interface AcabadoGriferiaD { id: string; nombre: string; muestra: number[]; modelo?: string }

const GRIFERIAS = manifest.faucets;
/** Acabados de grifería en el orden del manifiesto. */
export const ACABADOS_GRIFERIA_D: AcabadoGriferiaD[] = Object.entries(GRIFERIAS?.finishes ?? {})
  .map(([id, f]) => ({ id, nombre: f.nombre, muestra: f.muestra, modelo: f.modelo }));
export const GRIFERIA_INICIAL_D: string = GRIFERIAS?.default ?? ACABADOS_GRIFERIA_D[0]?.id ?? '';

/** Solo los acabados con capa publicada para ese lavamanos. */
export function acabadosGriferiaD(lavamanos: string): AcabadoGriferiaD[] {
  const capas = GRIFERIAS?.layers[lavamanos] ?? {};
  return ACABADOS_GRIFERIA_D.filter((a) => a.id in capas);
}

/** Conserva el acabado si el lavamanos lo ofrece; si no, el de por defecto (o el primero publicado). */
export function normalizarGriferiaD(lavamanos: string, id: string | null | undefined): string {
  const disponibles = acabadosGriferiaD(lavamanos);
  const limpio = id?.trim().toLowerCase();
  if (disponibles.some((a) => a.id === limpio)) return limpio!;
  return disponibles.some((a) => a.id === GRIFERIA_INICIAL_D) ? GRIFERIA_INICIAL_D : disponibles[0]?.id ?? '';
}

/** Capas de grifería publicadas: una por lavamanos y acabado. */
export const CAPAS_GRIFERIA_D: Array<{ lavamanos: string; acabado: string; src: string; arriba: number; retoque: string | null }> = Object.entries(GRIFERIAS?.layers ?? {})
  .flatMap(([lavamanos, acabados]) => Object.entries(acabados).map(([acabado, g]) => ({
    lavamanos, acabado, src: g.src, arriba: g.arriba_px ?? 0, retoque: g.retoque ?? null,
  })));

/** Px que la capa de esta grifería sobresale por encima del marco de producto y su retoque del lavamanos. */
export function extrasGriferiaD(lavamanos: string, acabado: string): { arriba: number; retoque: string | null } {
  const capa = GRIFERIAS?.layers[lavamanos]?.[normalizarGriferiaD(lavamanos, acabado)];
  return { arriba: capa?.arriba_px ?? 0, retoque: capa?.retoque ?? null };
}

/** «en cromo» para un color de la grifería genérica; «Vivaldi cromo» para una grifería con nombre propio. */
export function fraseGriferiaD(nombre: string): string {
  return ACABADOS_GRIFERIA_D.find((a) => a.nombre === nombre)?.modelo ? nombre : `en ${nombre.toLowerCase()}`;
}

export function capaGriferiaD(lavamanos: string, acabado: string): string | null {
  return GRIFERIAS?.layers[lavamanos]?.[normalizarGriferiaD(lavamanos, acabado)]?.src ?? null;
}

/** Caja del grifo (sin tapón) en el marco de producto, con su resolución; para encuadrar miniaturas. */
export function cajaGriferiaD(lavamanos: string, acabado: string): { caja: number[]; resolucion: number } | null {
  const capa = GRIFERIAS?.layers[lavamanos]?.[normalizarGriferiaD(lavamanos, acabado)];
  const caja = capa?.grifo ?? capa?.bounds;
  return caja && caja.length === 4 ? { caja, resolucion: manifest.product_frame.resolution } : null;
}

export function nombreGriferiaD(lavamanos: string, acabado: string): string | null {
  const id = normalizarGriferiaD(lavamanos, acabado);
  return ACABADOS_GRIFERIA_D.find((a) => a.id === id)?.nombre ?? null;
}

/** Grifería compartida por enlace (?griferia=); un valor no publicado cae al acabado por defecto. */
export function leerGriferiaD(search: string): string {
  return new URLSearchParams(search).get('griferia')?.trim().toLowerCase() ?? GRIFERIA_INICIAL_D;
}

export function escribirGriferiaD(search: string, lavamanos: string, acabado: string): string {
  const p = new URLSearchParams(search);
  const id = normalizarGriferiaD(lavamanos, acabado);
  if (id) p.set('griferia', id); else p.delete('griferia');
  return `?${p.toString()}`;
}

/** Matriz de feColorMatrix (4x5) a partir de una 3x3; el alfa no cambia. */
export function matrizLuzD(m: number[][]): string {
  return [...m.map((f) => [...f, 0, 0]), [0, 0, 0, 1, 0]].map((f) => f.join(' ')).join('  ');
}

/** Los parámetros de URL nunca se convierten en rutas: solo se aceptan ids publicados. */
export function normalizarAmbienteD(id: string | null | undefined): string {
  const limpio = id?.trim().toLowerCase();
  return AMBIENTES_D.some((a) => a.id === limpio) ? limpio! : AMBIENTE_INICIAL_D;
}

export function ambienteD(id: string): AmbienteCapasD {
  return AMBIENTES_D.find((a) => a.id === normalizarAmbienteD(id))!;
}

export function combinacionVerificadaD(mueble: string, lavamanos: string, acabado: string, estado = 'cerrado') {
  return manifest.verified_combinations.some((c) =>
    c.mueble === mueble && c.lavamanos === lavamanos && c.acabado === acabado && c.estado === estado);
}

/** Capas de una selección en un ambiente. El fondo depende solo del ambiente; la sombra, del mueble y el ambiente. */
export function capasSeleccionD(sel: { mueble: string; lavamanos: string; acabado: string }, ambiente = AMBIENTE_INICIAL_D, griferia = GRIFERIA_INICIAL_D) {
  if (!combinacionVerificadaD(sel.mueble, sel.lavamanos, sel.acabado)) return null;
  const cabinet = MUEBLES_CAPAS_D[sel.mueble]?.[sel.acabado]?.cerrado;
  const basin = LAVAMANOS_CAPAS_D[sel.lavamanos];
  const amb = ambienteD(ambiente);
  const sombra = amb.shadows[sel.mueble];
  return cabinet && basin && sombra ? {
    ambiente: amb.src,
    lavamanos: basin.src,
    griferia: capaGriferiaD(sel.lavamanos, griferia),
    mueble: cabinet.src,
    sombra,
  } : null;
}

/** Ambiente compartido por enlace (?ambiente=); tolera mayúsculas y valores inválidos. */
export function leerAmbienteD(search: string): string {
  return normalizarAmbienteD(new URLSearchParams(search).get('ambiente'));
}

export function escribirAmbienteD(search: string, ambiente: string): string {
  const p = new URLSearchParams(search);
  p.set('ambiente', normalizarAmbienteD(ambiente));
  return `?${p.toString()}`;
}
