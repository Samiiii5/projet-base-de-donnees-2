import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { SqueletteListe } from './design-system/ui'
import { useSession } from './lib/session'
import Connexion from './pages/Connexion'

const Avis = lazy(() => import('./pages/Avis'))
// Un poste ne télécharge que l'écran de son service.
const ESPACES = {
  ACCUEIL: { chemin: '/accueil', Page: lazy(() => import('./pages/Accueil')) },
  MEDECIN: { chemin: '/medecin', Page: lazy(() => import('./pages/Medecin')) },
  LABORATOIRE: { chemin: '/laboratoire', Page: lazy(() => import('./pages/Laboratoire')) },
  PHARMACIE: { chemin: '/pharmacie', Page: lazy(() => import('./pages/Pharmacie')) },
  CAISSE: { chemin: '/caisse', Page: lazy(() => import('./pages/Caisse')) },
  DIRECTION: { chemin: '/direction', Page: lazy(() => import('./pages/direction/Direction')) },
  ADMINISTRATION: { chemin: '/administration', Page: lazy(() => import('./pages/administration/Administration')) },
}

export default function App() {
  const { session } = useSession()
  const espace = session && ESPACES[session.service]
  return (
    <Suspense fallback={<div className="mx-auto mt-32 max-w-2xl"><SqueletteListe /></div>}>
      <Routes>
        <Route path="/avis" element={<Avis />} />
        {espace ? (
          <>
            <Route path={`${espace.chemin}/*`} element={<espace.Page key={session.jeton} />} />
            <Route path="*" element={<Navigate to={espace.chemin} replace />} />
          </>
        ) : (
          <>
            <Route path="/connexion" element={<Connexion />} />
            <Route path="*" element={<Navigate to="/connexion" replace />} />
          </>
        )}
      </Routes>
    </Suspense>
  )
}
