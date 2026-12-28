import { describe, it, expect } from 'vitest';
import { ACABADOS_D, MEDIDAS_D, MUEBLES_D, LAVAMANOS_D, lavamanosDe, medidaDeMueble, mueblesDeMedida } from '../components/banos-muebles/opcion-f/catalogoOpcionD';
import { leerSeleccionD, nombresD, sorprenderD } from '../components/banos-muebles/opcion-f/opcionDLogica';

const MUEBLES_48X43 = ['basico-elevado-48x43', 'basico-elevado-sm-48x43', 'macao-class-48x43', 'valdez-elevado-48x43', 'godai-soporte-48x43', 'macao-life-48x43', 'polock-48x43', 'da-vinci-piso-48x43', 'godai-piso-48x43'];

// Opción F: el selector de medida sale del manifiesto v5 (cabinet_info.medida y basins.*.medida).
describe('Opción F · selector de medida', () => {
  it('una medida está disponible solo si tiene un mueble con un cruce verificado', () => {
    for (const m of MEDIDAS_D) {
      const conCruce = mueblesDeMedida(m.id).some((x) => lavamanosDe(x.id).length > 0);
      expect(m.disponible).toBe(conCruce);
    }
    expect(MEDIDAS_D.find((m) => m.id === '63x48')?.disponible).toBe(true);
  });

  it('cada mueble solo cruza con lavamanos de su misma medida', () => {
    for (const m of MUEBLES_D)
      for (const l of lavamanosDe(m.id)) expect(l.medidaId).toBe(m.medidaId);
  });

  it('48 × 38: Básico elevado (con manija) solo con ECO; con Oslo va el Básico sin manija', () => {
    if (!MEDIDAS_D.find((m) => m.id === '48x38')?.disponible) return; // aún sin publicar en el manifiesto
    expect(mueblesDeMedida('48x38').map((m) => m.id)).toContain('basico-elevado-48x38');
    // firplak.com (2026-12-24): Oslo 48x38 + Básico elevado sin manija; ECO 48x38 + Básico elevado con manija.
    expect(lavamanosDe('basico-elevado-48x38').map((l) => l.id)).toEqual(['eco-48x38']);
    expect(lavamanosDe('basico-elevado-sm-48x38').map((l) => l.id)).toEqual(['oslo-48x38']);
    expect(MUEBLES_D.find((m) => m.id === 'basico-elevado-sm-48x38')?.nombre).toMatch(/sin manija/i);
    // enlace viejo a la pareja retirada: conserva el Oslo y pasa al mueble sin manija
    expect(leerSeleccionD('?mueble=basico-elevado-48x38&lavamanos=oslo-48x38&acabado=nola'))
      .toEqual({ mueble: 'basico-elevado-sm-48x38', lavamanos: 'oslo-48x38', acabado: 'nola' });
    const sel = leerSeleccionD('?mueble=basico-elevado-48x38&lavamanos=eco-48x38&acabado=soder');
    expect(sel).toEqual({ mueble: 'basico-elevado-48x38', lavamanos: 'eco-48x38', acabado: 'soder' });
    const n = nombresD(sel);
    expect(n.lavamanos.medida).toBe('48 × 38 cm');
    expect(n.mueble.medida).toBe('48 × 38 cm');
    expect(LAVAMANOS_D.find((l) => l.id === 'oslo')?.medida).toBe('63 × 48 cm');
  });

  it('48 × 43: enlace viejo Oslo + Básico elevado pasa al sin manija y conserva el Oslo', () => {
    expect(leerSeleccionD('?mueble=basico-elevado-48x43&lavamanos=oslo-48x43&acabado=bali'))
      .toEqual({ mueble: 'basico-elevado-sm-48x43', lavamanos: 'oslo-48x43', acabado: 'bali' });
  });

  it.each(MUEBLES_48X43)('48 × 43: %s con sus lavamanos y 5 acabados, todos con muestra', (mueble) => {
    expect(mueblesDeMedida('48x43').map((m) => m.id).sort()).toEqual([...MUEBLES_48X43].sort());
    // firplak.com + Excel (regla del usuario 2026-12-24): el Básico con manija no va con Oslo; el sin manija no va con Río
    const esperados = mueble === 'basico-elevado-48x43' ? ['quadratto-48x43', 'rio-48x43', 'siena-48x43']
      : mueble === 'basico-elevado-sm-48x43' ? ['oslo-48x43', 'quadratto-48x43', 'siena-48x43']
      : ['oslo-48x43', 'quadratto-48x43', 'rio-48x43', 'siena-48x43'];
    expect(lavamanosDe(mueble).map((l) => l.id).sort()).toEqual(esperados);
    for (const acabado of ['tauari', 'bali', 'nola', 'tambo', 'blanco-calido']) {
      expect(ACABADOS_D.some((a) => a.id === acabado)).toBe(true);
      const sel = leerSeleccionD(`?mueble=${mueble}&lavamanos=siena-48x43&acabado=${acabado}`);
      expect(sel).toEqual({ mueble, lavamanos: 'siena-48x43', acabado });
      expect(nombresD(sel).mueble.medida).toBe('48 × 43 cm');
    }
  });

  it('40 × 30: los cinco muebles de la web, solo con ECO 40x30, en Bali, Nola y Tambo', () => {
    const muebles = ['basico-piso-40x30', 'rayo-40x30', 'basico-piso-sm-40x30', 'basico-elevado-40x30', 'basico-elevado-sm-40x30'];
    expect(MEDIDAS_D.find((m) => m.id === '40x30')?.disponible).toBe(true);
    expect(mueblesDeMedida('40x30').map((m) => m.id).sort()).toEqual([...muebles].sort());
    for (const mueble of muebles) {
      expect(lavamanosDe(mueble).map((l) => l.id)).toEqual(['eco-40x30']);
      for (const acabado of ['bali', 'nola', 'tambo']) {
        const sel = leerSeleccionD(`?mueble=${mueble}&lavamanos=eco-40x30&acabado=${acabado}`);
        expect(sel).toEqual({ mueble, lavamanos: 'eco-40x30', acabado });
        expect(nombresD(sel).mueble.medida).toBe('40 × 30 cm');
      }
    }
  });

  it('Sorpréndeme no cambia de medida', () => {
    for (const m of MUEBLES_D) {
      const s = sorprenderD({ mueble: m.id, lavamanos: lavamanosDe(m.id)[0]?.id ?? '', acabado: 'soder' }, () => 0.5);
      expect(medidaDeMueble(s.mueble)).toBe(m.medidaId);
    }
  });
});
