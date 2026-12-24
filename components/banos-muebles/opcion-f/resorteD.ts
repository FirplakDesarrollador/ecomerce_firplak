/** Resorte críticamente amortiguado, en píxeles y segundos. Sin rebote. */
export const DURACION_DESLIZAMIENTO_D = 650;
const FRECUENCIA = 18;

export function estadoResorteD(desde: number, hasta: number, velocidad: number, segundos: number) {
  const diferencia = desde - hasta;
  const impulso = velocidad + FRECUENCIA * diferencia;
  const decaimiento = Math.exp(-FRECUENCIA * segundos);
  return {
    x: hasta + (diferencia + impulso * segundos) * decaimiento,
    velocidad: (velocidad - FRECUENCIA * impulso * segundos) * decaimiento,
  };
}

export function fotogramasResorteD(desde: number, hasta: number, velocidad: number, distancia: number, sombra: boolean) {
  return Array.from({ length: 61 }, (_, i) => {
    const offset = i / 60;
    const x = i === 60 ? hasta : estadoResorteD(desde, hasta, velocidad, offset * DURACION_DESLIZAMIENTO_D / 1000).x;
    return {
      offset,
      // La placa de sombra conserva su proyección en pared/piso; trasladarla
      // desplazaría también la oclusión ambiental y produciría bandas visibles.
      transform: sombra ? 'translate3d(0, 0, 0)' : `translate3d(${x}px, 0, 0)`,
      opacity: sombra ? opacidadSombraD(x, desde, hasta, offset * DURACION_DESLIZAMIENTO_D, distancia) : 1,
    };
  });
}

const suavizado = (v: number) => { const c = Math.min(1, Math.max(0, v)); return c * c * (3 - 2 * c); };

/** La sombra no viaja con el mueble (su placa es de todo el lienzo): la entrante aparece solo cuando el
 * mueble ya casi asentó, y la saliente se apaga en los primeros 160 ms, para no dejar la estela del
 * contorno del mueble anterior ni un recorte desplazado del nuevo. */
export function opacidadSombraD(x: number, desde: number, hasta: number, ms: number, distancia: number) {
  if (hasta === 0) return suavizado(1 - Math.abs(x) / (distancia * .025));
  // Saliente: parte de la opacidad que tenía (si aún entraba, no reaparece de golpe).
  return (1 - suavizado(ms / 160)) * suavizado(1 - Math.abs(desde) / (distancia * .025));
}
