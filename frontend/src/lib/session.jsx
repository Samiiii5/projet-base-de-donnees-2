import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, ecrireSession, lireSession } from './api'

const Contexte = createContext(null)
export const useSession = () => useContext(Contexte)

/** Rythme de rafraîchissement des files d'attente. */
export const RYTHME = 6000

export function FournisseurSession({ children }) {
  const [session, setSession] = useState(lireSession)
  const [expiree, setExpiree] = useState(false)
  const cache = useQueryClient()

  const ouvrir = useCallback((nouvelle) => {
    cache.clear() // rien de ce qu'a vu l'agent précédent ne reste en mémoire
    ecrireSession(nouvelle)
    setSession(nouvelle)
    setExpiree(false)
  }, [cache])

  const deconnecter = useCallback(async () => {
    try { await api.post('session/deconnexion/') } catch { /* session déjà fermée ou réseau coupé */ }
    ouvrir(null)
  }, [ouvrir])

  useEffect(() => {
    const terminer = () => { ouvrir(null); setExpiree(true) }
    window.addEventListener('session-terminee', terminer)
    return () => window.removeEventListener('session-terminee', terminer)
  }, [ouvrir])

  const valeur = useMemo(() => ({ session, ouvrir, deconnecter, expiree }), [session, ouvrir, deconnecter, expiree])
  return <Contexte.Provider value={valeur}>{children}</Contexte.Provider>
}

export const useListes = () => useQuery({ queryKey: ['listes'], queryFn: () => api.get('listes/'), staleTime: 300000 }).data || {}

/** File d'attente vivante : se met à jour seule, y compris quand la fenêtre est en arrière-plan. */
export const useFile = (cle, chemin, options) =>
  useQuery({ queryKey: [cle], queryFn: () => api.get(chemin), refetchInterval: RYTHME, refetchIntervalInBackground: true, ...options })
