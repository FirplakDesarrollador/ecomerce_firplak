/** Rutas de la sesion "lavamanos & muebles" (sin datos pesados: lo importa el layout global). */
export const RUTA_LAVAMANOS_MUEBLES = '/categoria-producto/banos/combos-lavamanos-con-mueble';

/**
 * Opcion D (Mix & Match, visualizacion Alejandro). Tiene ruta propia porque usa
 * la UI del home de Alejandro (navbar Loomere, sin header ni footer del sitio) y
 * el layout global solo puede decidirlo por la ruta.
 */
export const RUTA_ESTUDIO_D = `${RUTA_LAVAMANOS_MUEBLES}/mix-match`;

/**
 * Opcion F (Mix & Match en perspectiva de catalogo, escena v5): clon de la Opcion D con su
 * propio manifiesto (capas-63x48-v5). Ruta propia por la misma razon que D (UI de Alejandro).
 */
export const RUTA_ESTUDIO_F = `${RUTA_LAVAMANOS_MUEBLES}/mix-match-f`;
