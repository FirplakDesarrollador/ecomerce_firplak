import type { Metadata } from 'next';
import { redirect } from 'next/navigation';
import { VITELLI_63 } from '@/components/banos-muebles/catalogoMuebles';
import ConfiguradorVitelliA from '@/components/banos-muebles/opcion-a/ConfiguradorVitelliA';
import MixMatchB from '@/components/banos-muebles/opcion-b/MixMatchB';
import EstudioC from '@/components/banos-muebles/opcion-c/EstudioC';
import EstudioE from '@/components/banos-muebles/opcion-e/EstudioE';
import SelectorOpcion, { type OpcionExperiencia } from '@/components/banos-muebles/SelectorOpcion';
import { RUTA_ESTUDIO_D, RUTA_ESTUDIO_F } from '@/components/banos-muebles/rutas';

// Destino de "lavamanos & muebles" en el menu de la landing. Sesion de
// muebles de bano con seis formatos en revision:
//   ?opcion=a (por defecto) configurador 3D del Vitelli 63
//   ?opcion=b               Mix & Match sobre renders fotorrealistas
//   ?opcion=c               Estudio Mix & Match (propuesta Ricardo; el landing
//                           "Ricardo" abre esta opcion)
//   ?opcion=d               redirige a ./mix-match: Mix & Match de piezas sueltas
//                           con la UI del home de Alejandro (ruta propia: sin
//                           header ni footer del sitio)
//   ?opcion=e               Mix & Match isometrico: muebles, lavamanos y griferia
//                           con sus acabados, cierre suave, aireador y precio por pieza
//   ?opcion=f               redirige a ./mix-match-f: la UI de D con la escena v5
//                           (camara de catalogo inclinada con teleobjetivo)
export const metadata: Metadata = {
  title: 'Lavamanos y muebles · Arma tu mueble de baño | Firplak',
  description:
    'Combina el mueble, el lavamanos y el acabado que más te gusten y míralo armado al instante.',
};

function opcionDe(valor: string | undefined): Exclude<OpcionExperiencia, 'd'> | 'd' {
  const v = valor?.toLowerCase();
  return v === 'b' || v === 'c' || v === 'd' || v === 'e' || v === 'f' ? v : 'a';
}

export default async function CombosLavamanosConMueblePage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const activa = opcionDe(typeof params.opcion === 'string' ? params.opcion : undefined);
  if (activa === 'd' || activa === 'f') {
    // Enlaces viejos (?opcion=d&lavamanos=…): conservan la combinacion.
    const ruta = activa === 'f' ? RUTA_ESTUDIO_F : RUTA_ESTUDIO_D;
    const resto = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) if (k !== 'opcion' && typeof v === 'string') resto.set(k, v);
    const q = resto.toString();
    redirect(q ? `${ruta}?${q}` : ruta);
  }
  return (
    <>
      <SelectorOpcion activa={activa} />
      {activa === 'e' ? <EstudioE /> : activa === 'c' ? <EstudioC /> : activa === 'b' ? <MixMatchB /> : <ConfiguradorVitelliA mueble={VITELLI_63} />}
    </>
  );
}
