import { describe, it, expect } from 'vitest';
import {
  ACABADOS_GRIFERIA_D,
  CAPAS_GRIFERIA_D,
  GRIFERIA_INICIAL_D,
  LAVAMANOS_CAPAS_D,
  AMBIENTES_D,
  ZONA_PRODUCTO_D,
  acabadosGriferiaD,
  cajaGriferiaD,
  capaGriferiaD,
  capasSeleccionD,
  elevacionMuebleD,
  encuadreLienzoD,
  escribirGriferiaD,
  leerGriferiaD,
  normalizarGriferiaD,
  zonaMuebleD,
} from '../components/banos-muebles/opcion-f/capasPilotoD';
import { enlaceCotizacionD, nombresD } from '../components/banos-muebles/opcion-f/opcionDLogica';

// Opción F: grifería en capa propia (manifiesto v5 `faucets`), flujo 87890707 rama "Grifería en capa propia".
describe('Opción F · grifería en capa propia', () => {
  it('cada lavamanos publicado tiene grifería en el acabado por defecto', () => {
    expect(GRIFERIA_INICIAL_D).toBe('negro');
    for (const id of Object.keys(LAVAMANOS_CAPAS_D)) expect(capaGriferiaD(id, GRIFERIA_INICIAL_D)).toMatch(/\.webp$/);
  });

  it('la capa del lavamanos y la de grifería son archivos distintos y con huella', () => {
    for (const g of CAPAS_GRIFERIA_D) {
      expect(g.src).not.toBe(LAVAMANOS_CAPAS_D[g.lavamanos].src);
      expect(g.src).toMatch(/v5-griferia-.+\.[0-9a-f]{12}\.webp$/);
    }
  });

  it('solo ofrece acabados con capa publicada para el lavamanos', () => {
    for (const id of Object.keys(LAVAMANOS_CAPAS_D))
      for (const a of acabadosGriferiaD(id)) expect(CAPAS_GRIFERIA_D.some((g) => g.lavamanos === id && g.acabado === a.id)).toBe(true);
    expect(ACABADOS_GRIFERIA_D.map((a) => a.id)).toEqual(expect.arrayContaining(['negro', 'cromo']));
  });

  it('un valor de URL no publicado o un lavamanos sin ese acabado caen al de por defecto', () => {
    expect(normalizarGriferiaD('oslo', 'CROMO ')).toBe('cromo');
    expect(normalizarGriferiaD('oslo', 'oro')).toBe('negro');
    expect(normalizarGriferiaD('oslo', null)).toBe('negro');
    expect(normalizarGriferiaD('no-existe', 'cromo')).toBe('');
    expect(leerGriferiaD('?griferia=Cromo')).toBe('cromo');
    expect(escribirGriferiaD('?lavamanos=oslo', 'oslo', 'oro')).toBe('?lavamanos=oslo&griferia=negro');
    expect(escribirGriferiaD('?griferia=cromo', 'no-existe', 'cromo')).toBe('?');
  });

  it('el texto y la cotización nombran la grifería elegida', () => {
    const sel = { lavamanos: 'oslo', mueble: 'vitelli', acabado: 'soder' };
    expect(nombresD(sel, 'cromo').lavamanos.griferia).toBe('Cromo');
    expect(nombresD(sel).lavamanos.griferia).toBe('Negro');
    expect(decodeURIComponent(enlaceCotizacionD(sel, 'https://x', 'cromo'))).toContain('con grifería en cromo');
  });

  it('la selección de capas incluye la grifería y la zona del producto la contiene', () => {
    expect(capasSeleccionD({ lavamanos: 'bari', mueble: 'vitelli', acabado: 'soder' }, undefined, 'cromo')?.griferia)
      .toBe(capaGriferiaD('bari', 'cromo'));
    expect(ZONA_PRODUCTO_D.top).toBeGreaterThan(0);
    expect(ZONA_PRODUCTO_D.top).toBeLessThan(ZONA_PRODUCTO_D.bottom);
  });

  // [ancho y alto del escenario] medidos en 1280x800, 1366x768, 1512x860, 1600x900 y 1920x1080
  it.each([[1214, 460], [1300, 493], [1446, 548], [1534, 582], [1554, 738]])('el escenario %i×%i muestra entero el producto, del grifo al mueble más alto', (w, h) => {
    const alto = Math.max(w / 1.5, h);
    const arriba = encuadreLienzoD(h, alto);
    expect(arriba + ZONA_PRODUCTO_D.top * alto).toBeGreaterThan(0);
    expect(arriba + ZONA_PRODUCTO_D.bottom * alto).toBeLessThan(h);
    expect(arriba).toBeLessThanOrEqual(0);
    expect(arriba + alto).toBeGreaterThanOrEqual(h);
  });

  const CASOS_PISO = ['da-vinci-piso-48x43', 'godai-piso-48x43'].flatMap((m) =>
    [[1214, 590], [1300, 631], [1446, 702], [1534, 745], [1554, 754], [343, 470], [736, 594]].map(([w, h]) => [m, w, h] as const));
  it.each(CASOS_PISO)('%s a piso en %i×%i: grifo y patas dentro, sin hueco bajo la franja de piso, y los elevados no se mueven', (mueble, w, h) => {
    const alto = Math.max(w / 1.5, h);
    const arriba = encuadreLienzoD(h, alto, mueble);
    const zona = zonaMuebleD(mueble);
    expect(elevacionMuebleD(mueble)).toBeGreaterThan(0);
    expect(zona.bottom).toBeGreaterThan(1);
    expect(arriba + zona.top * alto).toBeGreaterThan(0);
    expect(arriba + zona.bottom * alto).toBeLessThanOrEqual(h);
    for (const a of AMBIENTES_D) expect(arriba + alto * (1 + (a.extension?.height ?? 0) / a.height)).toBeGreaterThanOrEqual(h);
    expect(encuadreLienzoD(h, alto, 'vitelli')).toBe(encuadreLienzoD(h, alto));
  });

  it('la miniatura encuadra solo el grifo (sin el tapón) dentro del marco de producto', () => {
    for (const g of CAPAS_GRIFERIA_D) {
      const m = cajaGriferiaD(g.lavamanos, g.acabado)!;
      const [x0, y0, x1, y1] = m.caja;
      expect(x0).toBeLessThan(x1);
      expect(y0).toBeLessThan(y1);
      expect(y1).toBeLessThanOrEqual(m.resolucion);
      // El tapón queda en la poceta, muy por debajo: la caja del grifo es más baja que la de toda la capa.
      expect(y1 - y0).toBeLessThan(400);
    }
  });
});
