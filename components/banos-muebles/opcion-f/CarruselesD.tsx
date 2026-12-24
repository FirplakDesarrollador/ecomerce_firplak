'use client';

import { useEffect, useRef, useState } from 'react';
import Image from 'next/image';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { lavamanosDe, medidaDeMueble, mueblesDeMedida, type SeleccionD } from './catalogoOpcionD';
import { AMBIENTES_D, CAPAS_GRIFERIA_D, CAPAS_PILOTO_D, LAVAMANOS_CAPAS_D, MUEBLES_CAPAS_D, ambienteD, elevacionMuebleD, encuadreLienzoD, matrizLuzD, normalizarGriferiaD } from './capasPilotoD';
import { useDeslizamientoD } from './useDeslizamientoD';

type Fila = 'lavamanos' | 'mueble';
// Todos los ambientes comparten lienzo, cámara y marco de producto.
const LIENZO = AMBIENTES_D[0];
const MARCO = CAPAS_PILOTO_D.product_frame;
const MUEBLES = Object.entries(MUEBLES_CAPAS_D).flatMap(([mueble, acabados]) =>
  Object.entries(acabados).flatMap(([acabado, estados]) => estados.cerrado ? [{
    mueble, acabado, src: estados.cerrado.src, altoRel: (estados.cerrado.resolution_y ?? MARCO.resolution) / MARCO.resolution,
  }] : []));
const LAVAMANOS = Object.entries(LAVAMANOS_CAPAS_D);
const TOTAL_CAPAS = new Set([
  ...AMBIENTES_D.flatMap((a) => [a.src, ...(a.extension ? [a.extension.src] : []), ...MUEBLES.map((m) => a.shadows[m.mueble]).filter(Boolean), ...Object.values(a.accesorios ?? {})]),
  ...MUEBLES.map((m) => m.src), ...LAVAMANOS.map(([, l]) => l.src), ...CAPAS_GRIFERIA_D.flatMap((g) => [g.src, ...(g.retoque ? [g.retoque] : [])]),
]).size;
const VIDRIO_CONTROLES = {
  backgroundColor: 'rgba(15, 23, 42, 0.94)', backdropFilter: 'blur(20px)',
  border: '1px solid rgba(255, 255, 255, 0.14)',
};

function Flecha({ lado, etiqueta, fila, onClick }: {
  lado: 'izq' | 'der'; etiqueta: string; fila: Fila; onClick: () => void;
}) {
  const Icono = lado === 'izq' ? ChevronLeft : ChevronRight;
  return (
    <button type="button" onClick={onClick} aria-label={etiqueta} title={etiqueta}
      className={`absolute z-10 flex h-11 w-11 -translate-y-1/2 cursor-pointer items-center justify-center rounded-full border border-white/20 bg-[#324354]/35 text-white shadow-[0_8px_20px_rgba(0,0,0,0.22)] backdrop-blur-md transition-all duration-200 hover:border-white/35 hover:bg-[#324354]/55 active:scale-95 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white ${lado === 'izq' ? 'left-2 sm:left-4' : 'right-2 sm:right-4'}`}
      style={{ top: fila === 'lavamanos' ? '40%' : '70%' }}>
      <Icono className="h-5 w-5 drop-shadow-[0_1px_3px_rgba(0,0,0,0.35)]" strokeWidth={2} aria-hidden />
    </button>
  );
}

interface CarruselesDProps {
  sel: SeleccionD;
  /** Ambiente activo: cambia solo el nodo de ambiente; las piezas no se recargan ni se mueven. */
  ambiente: string;
  /** Acabado de grifería elegido; se normaliza a los publicados para el lavamanos activo. */
  griferia: string;
  direcciones: Record<Fila, number>;
  animar: boolean;
  onPaso: (fila: Fila, paso: number) => void;
  onCargado: () => void;
}

/** Una sola combinación activa; el ambiente nunca depende de la selección.
 * Todas las piezas comparten cámara y marco, y permanecen precargadas.
 */
export default function CarruselesD({ sel, ambiente, griferia, direcciones, animar, onPaso, onCargado }: CarruselesDProps) {
  const escenario = useRef<HTMLDivElement>(null);
  const [tam, setTam] = useState({ w: 0, h: 0 });
  const [error, setError] = useState(false);
  const cargadas = useRef(new Set<string>());
  const toque = useRef<{ x: number; y: number; fila: Fila } | null>(null);

  useDeslizamientoD(escenario, 'mueble', `${sel.mueble}__${sel.acabado}`, direcciones.mueble, animar);
  // La fila del lavamanos lleva su grifería: `lavamanos__acabado` desliza ambas al cambiar de lavamanos
  // y funde solo la grifería en el sitio al cambiar su acabado.
  const grifo = normalizarGriferiaD(sel.lavamanos, griferia);
  useDeslizamientoD(escenario, 'lavamanos', `${sel.lavamanos}__${grifo}`, direcciones.lavamanos, animar);

  useEffect(() => {
    const el = escenario.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => setTam({ w: entry.contentRect.width, h: entry.contentRect.height }));
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const cargada = (src: string) => {
    cargadas.current.add(src);
    if (cargadas.current.size === TOTAL_CAPAS) onCargado();
  };
  const fallo = () => { setError(true); onCargado(); };
  // El lienzo SIEMPRE cubre el escenario (nada de huecos ni relleno desenfocado). Va anclado abajo; si en
  // una pantalla ancha y baja (p. ej. portátil de 14") eso deja el grifo fuera, se baja el lienzo lo justo
  // para mostrar la zona del producto con aire arriba: lo que se pierde es piso bajo el mueble, que ya
  // queda bajo el degradado del texto. EstudioF fija una altura mínima del escenario para que quepa entero.
  const AR = LIENZO.width / LIENZO.height;
  // Sin acercar en móvil: con el lienzo justo cubriendo el escenario el producto queda proporcionado (regla de tercios).
  const ancho = Math.max(tam.w, tam.h * AR);
  const alto = ancho / AR;
  const arriba = encuadreLienzoD(tam.h, alto, sel.mueble);
  // Muebles a piso: la tapa es más alta, así que lavamanos y grifería suben juntos. El lienzo y ellos se mueven suave.
  const elevacion = elevacionMuebleD(sel.mueble);
  const suave = animar ? 'transition-[top,transform] duration-500 ease-out motion-reduce:transition-none' : '';
  const subido = { transform: `translateY(${-elevacion * 100}%)` };
  const marco = {
    left: `${MARCO.x / LIENZO.width * 100}%`, top: `${MARCO.y / LIENZO.height * 100}%`,
    width: `${MARCO.width / LIENZO.width * 100}%`, height: `${MARCO.height / LIENZO.height * 100}%`,
  };
  // Luz del ambiente sobre el producto: filtro de color, sin duplicar capas. Moderno y Mid-century no lo llevan.
  const luz = ambienteD(ambiente).luz;
  const filtro = (tipo: 'producto' | 'lavamanos') => (luz ? `url(#luz-${ambienteD(ambiente).id}-${tipo})` : undefined);
  // Cáusticas más suaves en el producto: algunos ambientes traen su propia copia de cada capa.
  const suaves = ambienteD(ambiente).capas_suaves;
  const deAmbiente = (src: string) => suaves?.[src] ?? src;
  const capa = (src: string, tipo: string, id: string, activa: boolean, seleccion = id, altoRel = 1, arriba = 0) => (
    <div key={seleccion} aria-hidden data-capa={tipo} data-pieza={id} data-seleccion={seleccion} data-activa={activa}
      className="pointer-events-none absolute"
      style={{ ...(tipo === 'sombra' ? { left: 0, top: 0, width: '100%', height: `${altoRel * 100}%` } : { ...marco, top: `${(MARCO.y - MARCO.height * arriba) / LIENZO.height * 100}%`, height: `${MARCO.height / LIENZO.height * 100 * altoRel}%` }), opacity: activa ? 1 : 0, transform: 'translate3d(0, 0, 0)' }}>
      <Image src={src} alt="" fill unoptimized priority sizes="630px" onLoad={() => cargada(src)} onError={fallo} />
    </div>
  );

  return (
    <div ref={escenario} data-escena-capas className="absolute inset-0 touch-pan-y select-none overflow-clip"
      onPointerDown={(e) => {
        if ((e.target as HTMLElement).closest('button')) return;
        const rect = e.currentTarget.getBoundingClientRect();
        toque.current = { x: e.clientX, y: e.clientY, fila: e.clientY - rect.top < rect.height * .55 ? 'lavamanos' : 'mueble' };
      }}
      onPointerUp={(e) => {
        const t = toque.current;
        toque.current = null;
        if (!t) return;
        const dx = e.clientX - t.x, dy = e.clientY - t.y;
        if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy) * 1.2) onPaso(t.fila, dx < 0 ? 1 : -1);
      }}
      onPointerCancel={() => { toque.current = null; }}>
      <div data-marco-ambiente className={`pointer-events-none absolute left-1/2 -translate-x-1/2 ${suave}`}
        style={{ width: ancho, height: alto, top: tam.h ? arriba : undefined, bottom: tam.h ? undefined : 0 }}>
        <svg aria-hidden width="0" height="0" className="absolute">
          {AMBIENTES_D.flatMap((a) => a.luz ? (['producto', 'lavamanos'] as const).map((tipo) => (
            <filter key={`${a.id}-${tipo}`} id={`luz-${a.id}-${tipo}`} x="0" y="0" width="100%" height="100%" colorInterpolationFilters="sRGB">
              <feColorMatrix type="matrix" values={matrizLuzD(a.luz![tipo])} />
            </filter>
          )) : [])}
        </svg>
        {/* Un nodo persistente por ambiente (placa + sombras de cada mueble en su lienzo completo).
            El entrante se funde encima; el saliente se oculta al terminar, sin trasladar nada. */}
        {AMBIENTES_D.map((a) => {
          const activo = a.id === ambiente;
          return (
            <div key={a.id} data-ambiente={a.id} data-activa={activo}
              className={`absolute inset-0 transition-opacity motion-reduce:transition-none ${activo ? 'z-[1] opacity-100 duration-500' : 'z-0 opacity-0 delay-500 duration-0'}`}>
              <Image data-capa="ambiente" data-activa={activo} src={a.src} alt="" fill unoptimized priority sizes="100vw"
                onLoad={() => cargada(a.src)} onError={fallo} />
              {a.extension && (
                <div data-capa="piso" className="absolute inset-x-0 top-full" style={{ height: `${a.extension.height / a.height * 100}%` }}>
                  <Image src={a.extension.src} alt="" fill unoptimized priority sizes="100vw" onLoad={() => cargada(a.extension!.src)} onError={fallo} />
                </div>
              )}
              {MUEBLES.map((m) => a.shadows[m.mueble] && capa(a.shadows[m.mueble], 'sombra', m.mueble, sel.mueble === m.mueble && sel.acabado === m.acabado, `${m.mueble}__${m.acabado}`,
                m.altoRel > 1 ? 1 + (a.extension?.height ?? 0) / a.height : 1))}
              {/* Accesorios de pared de la medida elegida: un nodo por archivo, así que no parpadean al cambiar
                  de mueble (ni entre medidas que comparten capa); solo se funden al cambiar de sitio. */}
              {[...new Set(Object.values(a.accesorios ?? {}))].map((src) => {
                const visible = a.accesorios?.[medidaDeMueble(sel.mueble)] === src;
                return (
                  <div key={src} aria-hidden data-capa="accesorio" data-activa={visible}
                    className="pointer-events-none absolute inset-0 transition-opacity duration-500 motion-reduce:transition-none"
                    style={{ opacity: visible ? 1 : 0 }}>
                    <Image src={src} alt="" fill unoptimized priority sizes="100vw" onLoad={() => cargada(src)} onError={fallo} />
                  </div>
                );
              })}
            </div>
          );
        })}
        {/* Piezas compartidas por todos los ambientes, encima de ellos.
            Muebles, lavamanos y grifería en contextos de apilamiento propios (z-[1], z-[2], z-[3]) para
            que cada uno permanezca por encima del anterior incluso durante los fundidos de acabado. */}
        <div className="absolute inset-0 z-[2]">
          <div className="absolute inset-0 z-[1]" style={{ filter: filtro('producto') }}>
            {MUEBLES.map((m) => capa(deAmbiente(m.src), 'mueble', m.mueble, sel.mueble === m.mueble && sel.acabado === m.acabado, `${m.mueble}__${m.acabado}`, m.altoRel))}
          </div>
          <div className={`absolute inset-0 z-[2] ${suave}`} style={{ filter: filtro('lavamanos'), ...subido }}>
            {LAVAMANOS.map(([id, l]) => capa(deAmbiente(l.src), 'lavamanos', id, sel.lavamanos === id))}
            {/* Sombra y reflejo de la grifería elegida sobre su lavamanos: se mueven y funden con ella, con la luz del lavamanos. */}
            {CAPAS_GRIFERIA_D.map((g) => g.retoque && capa(deAmbiente(g.retoque), 'griferia', g.lavamanos, sel.lavamanos === g.lavamanos && grifo === g.acabado, `${g.lavamanos}__${g.acabado}`))}
          </div>
          {/* Grifería (grifo + tapón) en su propio contexto, siempre encima del lavamanos.
              z-index en línea: con el servidor corriendo Tailwind no generó `z-[3]` (bug 008) y la grifería
              quedaba con z-index auto, pintada DEBAJO del mueble y del lavamanos. */}
          <div className={`absolute inset-0 ${suave}`} style={{ zIndex: 3, filter: filtro('producto'), ...subido }} data-contexto="griferia">
            {CAPAS_GRIFERIA_D.map((g) => capa(deAmbiente(g.src), 'griferia', g.lavamanos, sel.lavamanos === g.lavamanos && grifo === g.acabado, `${g.lavamanos}__${g.acabado}`,
              1 + g.arriba / MARCO.resolution, g.arriba / MARCO.resolution))}
          </div>
        </div>
      </div>
      <div aria-hidden className="pointer-events-none absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-black/80 to-transparent" />
      {/* Sin flechas en una fila con una sola pieza (p. ej. 48 × 38): no habría a dónde pasar. */}
      {lavamanosDe(sel.mueble).length > 1 && <>
        <Flecha lado="izq" fila="lavamanos" etiqueta="Lavamanos anterior" onClick={() => onPaso('lavamanos', -1)} />
        <Flecha lado="der" fila="lavamanos" etiqueta="Lavamanos siguiente" onClick={() => onPaso('lavamanos', 1)} />
      </>}
      {mueblesDeMedida(medidaDeMueble(sel.mueble)).length > 1 && <>
        <Flecha lado="izq" fila="mueble" etiqueta="Mueble anterior" onClick={() => onPaso('mueble', -1)} />
        <Flecha lado="der" fila="mueble" etiqueta="Mueble siguiente" onClick={() => onPaso('mueble', 1)} />
      </>}
      {error && <div role="alert" style={VIDRIO_CONTROLES} className="glass-panel-dark absolute inset-x-4 top-4 z-20 rounded-xl p-4 text-sm text-white">
        No se pudieron cargar todas las piezas. <button type="button" className="min-h-11 px-3 underline" onClick={() => window.location.reload()}>Volver a cargar</button>
      </div>}
    </div>
  );
}
