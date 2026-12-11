import type { Metadata } from 'next';
import EstudioF from '@/components/banos-muebles/opcion-f/EstudioF';

// Opción F: Mix & Match con la UI de la Opción D y la escena v5 (cámara de catálogo inclinada con
// teleobjetivo, flujo VIBEWORKFLOW dffb6324), con su propio manifiesto (capas-63x48-v5).
// Prototipo en revisión: se llega desde el selector de prototipos (letra F).
export const metadata: Metadata = {
  title: 'Mix & Match · Opción F (perspectiva) | Firplak',
  description: 'Propuesta de vista en perspectiva elevada del Mix & Match de lavamanos y muebles.',
  robots: { index: false, follow: false },
};

export default function EstudioMixMatchFPage() {
  return <EstudioF />;
}
