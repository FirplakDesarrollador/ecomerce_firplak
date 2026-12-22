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

  it('cada ambiente con pared blanca lleva el producto a su luz: Industrial neutra, Mid-century cálida (5500 K)', () => {
    expect(AMBIENTES_D.filter((a) => a.luz).map((a) => a.id)).toEqual(['midcentury', 'industrial']);
    for (const a of AMBIENTES_D.filter((x) => x.luz)) {
      for (const m of [a.luz!.producto, a.luz!.lavamanos]) expect(matrizLuzD(m).trim().split(/\s+/)).toHaveLength(20);
    }
    const ind = AMBIENTES_D.find((a) => a.id === 'industrial')!.luz!.producto;
    expect(ind[0][0]).toBeLessThan(1);
    expect(ind[2][2]).toBeGreaterThan(1);
    const mid = AMBIENTES_D.find((a) => a.id === 'midcentury')!.luz!.producto;
    expect(mid[0][0]).toBeGreaterThan(ind[0][0]);   // más cálida que el Industrial
    expect(mid[2][2]).toBeLessThan(ind[2][2]);
  });
});
