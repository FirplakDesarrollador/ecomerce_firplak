import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { AMBIENTES_D, AMBIENTE_INICIAL_D, MUEBLES_CAPAS_D, escribirAmbienteD, leerAmbienteD, matrizLuzD } from '../components/banos-muebles/opcion-f/capasPilotoD';

describe('Opción F: ambientes', () => {
  it('ofrece Moderno (inicial), Nuevo clásico e Industrial', () => {
    expect(AMBIENTES_D.map((a) => a.id)).toEqual(['moderno', 'nuevoclasico', 'industrial']);
    expect(AMBIENTE_INICIAL_D).toBe('moderno');
  });

  it('cada ambiente comparte lienzo y trae fondo, miniatura y la sombra de todos los muebles', () => {
    for (const a of AMBIENTES_D) {
      expect([a.width, a.height]).toEqual([AMBIENTES_D[0].width, AMBIENTES_D[0].height]);
      expect(Object.keys(a.shadows).sort()).toEqual(Object.keys(MUEBLES_CAPAS_D).sort());
      for (const src of [a.src, a.thumb, ...Object.values(a.shadows)]) {
        expect(existsSync(join(process.cwd(), 'public', src)), src).toBe(true);
      }
    }
  });

  it('el enlace compartido conserva el ambiente', () => {
    expect(leerAmbienteD(escribirAmbienteD('', 'nuevoclasico'))).toBe('nuevoclasico');
    expect(leerAmbienteD(escribirAmbienteD('', 'industrial'))).toBe('industrial');
  });

  it('los tres ambientes comparten la misma luz de día sobre el producto (sin matriz propia, mismas capas nítidas)', () => {
    expect(AMBIENTES_D.filter((a) => a.luz).map((a) => a.id)).toEqual([]);
    const [mod, ...otros] = AMBIENTES_D.map((a) => a.capas_suaves ?? {});
    // Muebles y lavamanos: la misma copia en los tres (las griferías nuevas traen su retoque, también compartido).
    for (const o of otros) expect(o).toEqual(mod);
    expect(Object.entries(mod).filter(([k]) => !k.includes('/v5-retoque-')).every(([, v]) => v.includes('v5-suave-0.40r-') || v.includes('v5-gelcoat-'))).toBe(true);
  });
});
