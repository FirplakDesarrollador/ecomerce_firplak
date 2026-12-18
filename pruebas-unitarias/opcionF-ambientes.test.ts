import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { AMBIENTES_D, AMBIENTE_INICIAL_D, MUEBLES_CAPAS_D, escribirAmbienteD, leerAmbienteD, matrizLuzD } from '../components/banos-muebles/opcion-f/capasPilotoD';

describe('Opción F: ambientes', () => {
  it('ofrece Moderno (inicial), Mid-century e Industrial', () => {
    expect(AMBIENTES_D.map((a) => a.id)).toEqual(['moderno', 'midcentury', 'industrial']);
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
    expect(leerAmbienteD(escribirAmbienteD('', 'midcentury'))).toBe('midcentury');
    expect(leerAmbienteD(escribirAmbienteD('', 'industrial'))).toBe('industrial');
  });

  it('solo el Industrial cambia la luz del producto, hacia neutro', () => {
    expect(AMBIENTES_D.filter((a) => a.luz).map((a) => a.id)).toEqual(['industrial']);
    const luz = AMBIENTES_D.find((a) => a.id === 'industrial')!.luz!;
    for (const m of [luz.producto, luz.lavamanos]) expect(matrizLuzD(m).trim().split(/\s+/)).toHaveLength(20);
    expect(luz.producto[0][0]).toBeLessThan(1);
    expect(luz.producto[2][2]).toBeGreaterThan(1);
  });
});
