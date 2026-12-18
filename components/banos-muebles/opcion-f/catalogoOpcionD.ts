/**
 * Opcion D · Mix & Match de la visualizacion Alejandro.
 *
 * Piloto: Vitelli y Tiziano Soder con Oslo/Génova (matriz 2025) y Bari/Siena/
 * Trentino (cruces de firplak.com; Tiziano no lleva Bari). Capas independientes,
 * con la misma cámara y ambiente; la fuente de cada cruce va en el manifiesto.
 * El archivo de renders anterior se conserva para futuras ampliaciones,
 * pero sus productos no se ofrecen sin validar compatibilidad y cámara.
 *
 * Nombres: los de los archivos de render. Las piezas son 63 x 48 cm salvo las que el manifiesto marque
 * con otra medida (`cabinet_info.medida`, `basins.*.medida`; p. ej. Básico elevado + Oslo 48 x 38).
 * Las descripciones solo cuentan lo que se ve en el render.
 * DATO COMERCIAL PENDIENTE: sin precios; se cotiza con un asesor.
 */
import { ARCHIVOS_D, LAVAMANOS_RENDER_D, MUEBLES_RENDER_D, type CajaD } from './rendersOpcionD';
import { CAPAS_PILOTO_D, INFO_MUEBLES_CAPAS_D, LAVAMANOS_CAPAS_D, MUEBLES_CAPAS_D } from './capasPilotoD';

export type { CajaD };

export const RUTA_D = '/images/muebles/opcion-d';

/** URL publicada de una imagen ("lavamanos/oslo"); el nombre lleva la huella de su contenido. */
export function urlD(clave: string): string {
  const archivo = ARCHIVOS_D[clave];
  if (!archivo) throw new Error(`Sin imagen publicada para ${clave}`);
  return `${RUTA_D}/${archivo}`;
}

export type EstadoD = 'cerrado' | 'abierto';

export interface SeleccionD {
  lavamanos: string;
  mueble: string;
  acabado: string;
}

export interface MuebleD {
  id: string;
  nombre: string;
  descripcion: string;
  /** Texto para mostrar: "63 × 48 cm". */
  medida: string;
  /** Id del selector de medida: "63x48". */
  medidaId: string;
}

export interface LavamanosD {
  id: string;
  nombre: string;
  medida: string;
  forma: string;
  griferia: 'Cromo' | 'Negro';
  medidaId: string;
}

export interface AcabadoD {
  id: string;
  nombre: string;
  muestra: string;
}

const MEDIDA_BASE = '63x48';
/** "48x38" → "48 × 38 cm". */
export function textoMedidaD(id: string): string {
  return `${id.replace('x', ' × ')} cm`;
}
const MEDIDA = textoMedidaD(MEDIDA_BASE);

const MUEBLES_ARCHIVO_D: MuebleD[] = [
  { id: 'vitelli', nombre: 'Vitelli', descripcion: 'Elevado · puerta y dos cajones', medida: MEDIDA, medidaId: MEDIDA_BASE },
  { id: 'tiziano', nombre: 'Tiziano', descripcion: 'Elevado · puerta y dos cajones', medida: MEDIDA, medidaId: MEDIDA_BASE },
  { id: 'greco', nombre: 'Greco', descripcion: 'Elevado · un cajón de frente curvo', medida: MEDIDA, medidaId: MEDIDA_BASE },
  { id: 'basico-elevado', nombre: 'Básico elevado', descripcion: 'Elevado · dos puertas', medida: MEDIDA, medidaId: MEDIDA_BASE },
  { id: 'valdez-piso', nombre: 'Valdez', descripcion: 'De piso · puertas, cajón y repisa', medida: MEDIDA, medidaId: MEDIDA_BASE },
  { id: 'macao', nombre: 'Macao', descripcion: 'Elevado · cajón y puerta', medida: MEDIDA, medidaId: MEDIDA_BASE },
  { id: 'misus', nombre: 'Misus', descripcion: 'Elevado · dos cajones', medida: MEDIDA, medidaId: MEDIDA_BASE },
  { id: 'godai', nombre: 'Godai', descripcion: 'Estructura de piso · cubo con cajón', medida: MEDIDA, medidaId: MEDIDA_BASE },
];

/**
 * Piloto por capas: únicamente productos con fuente y cruces verificados, en el orden del registro
 * del catálogo. Una pieza nueva del registro aparece sin tocar este archivo (nombre desde el manifiesto).
 */
export const MUEBLES_D: MuebleD[] = Object.keys(MUEBLES_CAPAS_D).map((id) => {
  const info = INFO_MUEBLES_CAPAS_D[id];
  const archivo = MUEBLES_ARCHIVO_D.find((m) => m.id === id);
  if (info) {
    const medidaId = info.medida || MEDIDA_BASE;
    return { id, nombre: info.nombre, descripcion: info.descripcion, medida: textoMedidaD(medidaId), medidaId };
  }
  return archivo ?? { id, nombre: id, descripcion: '', medida: MEDIDA, medidaId: MEDIDA_BASE };
});

const LAVAMANOS_ARCHIVO_D: LavamanosD[] = [
  { id: 'oslo', nombre: 'Oslo', medida: MEDIDA, forma: 'Poceta rectangular', griferia: 'Cromo', medidaId: MEDIDA_BASE },
  { id: 'genova', nombre: 'Génova', medida: MEDIDA, forma: 'Poceta trapezoidal', griferia: 'Cromo', medidaId: MEDIDA_BASE },
  { id: 'bari', nombre: 'Bari', medida: MEDIDA, forma: 'Poceta de líneas suaves', griferia: 'Cromo', medidaId: MEDIDA_BASE },
  { id: 'siena', nombre: 'Siena', medida: MEDIDA, forma: 'Poceta de frente curvo', griferia: 'Negro', medidaId: MEDIDA_BASE },
  { id: 'parma', nombre: 'Parma', medida: MEDIDA, forma: 'Poceta ovalada a la izquierda', griferia: 'Cromo', medidaId: MEDIDA_BASE },
  { id: 'trentino', nombre: 'Trentino', medida: MEDIDA, forma: 'Poceta con desagüe a la vista', griferia: 'Cromo', medidaId: MEDIDA_BASE },
  { id: 'quadratto', nombre: 'Quadratto', medida: MEDIDA, forma: 'Poceta ovalada · blanco', griferia: 'Cromo', medidaId: MEDIDA_BASE },
  { id: 'quadratto-marfil', nombre: 'Quadratto marfil', medida: MEDIDA, forma: 'Poceta ovalada · marfil', griferia: 'Cromo', medidaId: MEDIDA_BASE },
];
export const LAVAMANOS_D: LavamanosD[] = Object.entries(LAVAMANOS_CAPAS_D).map(([id, capa]) => {
  const archivo = LAVAMANOS_ARCHIVO_D.find((l) => l.id === id);
  const medidaId = capa.medida ?? MEDIDA_BASE;
  return {
    id,
    nombre: capa.nombre ?? archivo?.nombre ?? id,
    medida: textoMedidaD(medidaId),
    medidaId,
    forma: capa.forma ?? archivo?.forma ?? '',
    griferia: capa.faucet === 'Cromo' ? 'Cromo' : 'Negro',
  };
});

/** Orden de la paleta; cada mueble muestra solo los que tiene renderizados. */
export const ACABADOS_D: AcabadoD[] = [
  { id: 'blanco', nombre: 'Blanco', muestra: urlD('acabados/blanco') },
  { id: 'soder', nombre: 'Soder', muestra: urlD('acabados/soder') },
  { id: 'gracia', nombre: 'Gracia', muestra: urlD('acabados/gracia') },
  // Tauarí no está en el archivo de renders anterior: su muestra sale del frente de la capa v4
  // (vitelli-tauari-cerrado, centro de la puerta), con huella de contenido en el nombre.
  { id: 'tauari', nombre: 'Tauarí', muestra: `${RUTA_D}/acabados/tauari.01dacb77.webp` },
  // Nola (2026-12-14, solo Opción F): muestra del centro de la puerta de la capa v5 vitelli-nola, mismo criterio.
  { id: 'nola', nombre: 'Nola', muestra: `${RUTA_D}/acabados/nola.1f93752c.webp` },
  // Bali, Tambo y Blanco cálido (2026-12-18, solo Opción F, Básico elevado 48x43): recorte de la textura entregada por el usuario.
  { id: 'bali', nombre: 'Bali', muestra: `${RUTA_D}/acabados/bali.d78583e0.webp` },
  { id: 'tambo', nombre: 'Tambo', muestra: `${RUTA_D}/acabados/tambo.a07bf072.webp` },
  { id: 'blanco-calido', nombre: 'Blanco cálido', muestra: `${RUTA_D}/acabados/blanco-calido.ed19acd8.webp` },
  { id: 'tribeca', nombre: 'Tribeca', muestra: urlD('acabados/tribeca') },
  { id: 'mitte', nombre: 'Mitte', muestra: urlD('acabados/mitte') },
  { id: 'carbono', nombre: 'Carbono', muestra: urlD('acabados/carbono') },
];

export const INICIAL_D: SeleccionD = { lavamanos: 'oslo', mueble: 'vitelli', acabado: 'soder' };

export interface MedidaD {
  id: string;
  nombre: string;
  /** true: hay renders de lavamanos y muebles en esta medida. */
  disponible: boolean;
}

/** Ids del selector superior, de menor a mayor. */
const MEDIDAS_SELECTOR = ['40x30', '48x38', '48x43', '63x48', '79x48', '94x48', '124x48', '151x48'];

/** Muebles publicados de una medida, en el orden del registro. */
export function mueblesDeMedida(medidaId: string): MuebleD[] {
  return MUEBLES_D.filter((m) => m.medidaId === medidaId);
}

/** Medida del selector a la que pertenece un mueble. */
export function medidaDeMueble(mueble: string): string {
  return MUEBLES_D.find((m) => m.id === mueble)?.medidaId ?? MEDIDA_BASE;
}

/** Medidas del selector superior: disponible cuando el manifiesto trae un mueble de esa medida con un
 * cruce verificado; las demás salen como "pronto". */
export const MEDIDAS_D: MedidaD[] = MEDIDAS_SELECTOR.map((id) => ({
  id,
  nombre: id.replace('x', ' × '),
  disponible: mueblesDeMedida(id).some((m) => lavamanosDe(m.id).length > 0),
}));
export const MEDIDA_INICIAL_D = '63x48';

/** Acabados con render para un mueble, en el orden de la paleta. */
export function acabadosDe(mueble: string): AcabadoD[] {
  if (mueble in MUEBLES_CAPAS_D) return ACABADOS_D.filter((a) => a.id in MUEBLES_CAPAS_D[mueble]);
  const vistas = MUEBLES_RENDER_D[mueble] ?? {};
  return ACABADOS_D.filter((a) => a.id in vistas);
}

/** Compatibilidad comercial explícita más disponibilidad de las capas. */
export function lavamanosDe(mueble: string): LavamanosD[] {
  return LAVAMANOS_D.filter((l) => CAPAS_PILOTO_D.verified_combinations.some((c) =>
    c.mueble === mueble && c.lavamanos === l.id));
}

export const TOTAL_COMBINACIONES_D =
  MUEBLES_D.reduce((n, m) => n + lavamanosDe(m.id).length * acabadosDe(m.id).length, 0);

export interface CapaD {
  src: string;
  caja: CajaD;
}

export function capaMuebleD(mueble: string, acabado: string, estado: EstadoD): CapaD | null {
  if (mueble in MUEBLES_CAPAS_D) {
    const capa = MUEBLES_CAPAS_D[mueble]?.[acabado]?.[estado];
    // Marco de cámara completo; no confundir con las cajas recortadas del archivo.
    return capa ? { src: capa.src, caja: [0, 0, 1, 1] } : null;
  }
  const caja = MUEBLES_RENDER_D[mueble]?.[acabado]?.[estado];
  return caja ? { src: urlD(`muebles/${mueble}__${acabado}__${estado}`), caja } : null;
}

export function capaLavamanosD(lavamanos: string): CapaD {
  const capa = LAVAMANOS_CAPAS_D[lavamanos];
  if (capa) return { src: capa.src, caja: [0, 0, 1, 1] };
  const caja = LAVAMANOS_RENDER_D[lavamanos];
  if (!caja) throw new Error(`Sin render para el lavamanos ${lavamanos}`);
  return { src: urlD(`lavamanos/${lavamanos}`), caja };
}
