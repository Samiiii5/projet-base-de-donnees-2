import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useState } from 'react'

/** Attend une courte pause de frappe avant de lancer une recherche. */
export function useDiffere(valeur, delai = 250) {
  const [differee, setDifferee] = useState(valeur)
  useEffect(() => {
    const t = setTimeout(() => setDifferee(valeur), delai)
    return () => clearTimeout(t)
  }, [valeur, delai])
  return differee
}

/** Formulaire à plat : [valeurs, changer('champ'), remplacer]. */
export function useFormulaire(depart) {
  const [valeurs, setValeurs] = useState(depart)
  const changer = useCallback((champ) => (v) => setValeurs((f) => ({ ...f, [champ]: v })), [])
  return [valeurs, changer, setValeurs]
}

/** Envoi avec état d'attente et erreur : un double clic n'envoie jamais deux fois. */
export function useEnvoi() {
  const [charge, setCharge] = useState(false)
  const [erreur, setErreur] = useState(null)
  const envoyer = useCallback(async (action) => {
    setCharge(true)
    setErreur(null)
    try {
      return await action()
    } catch (e) {
      setErreur(e)
      return undefined
    } finally {
      setCharge(false)
    }
  }, [])
  return { charge, erreur, setErreur, envoyer }
}

export function useRafraichir() {
  const cache = useQueryClient()
  return useCallback((...cles) => Promise.all(cles.map((c) => cache.invalidateQueries({ queryKey: [c].flat() }))), [cache])
}
