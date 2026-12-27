import { useQuery } from '@tanstack/react-query'
import { Heart, Send } from 'lucide-react'
import { useState } from 'react'
import { Logo } from '../composants/Cadre'
import { Bouton, Carte, Choix, cx, Erreur, Texte, Vide } from '../design-system/ui'
import { api } from '../lib/api'
import { useEnvoi, useFormulaire } from '../lib/outils'

const NOTES = ['Très mécontent', 'Mécontent', 'Moyen', 'Satisfait', 'Très satisfait']

export default function Avis() {
  const options = useQuery({ queryKey: ['options'], queryFn: () => api.get('session/options/') })
  const [f, changer] = useFormulaire({ id_centre: null, note_satisfaction: 0, commentaire: '' })
  const [merci, setMerci] = useState(false)
  const { charge, erreur, envoyer } = useEnvoi()
  return (
    <main className="mx-auto max-w-xl px-5 py-12">
      <div className="mb-8 flex items-center gap-3"><Logo /><p className="font-bold">Centres de Santé de l'INP-HB</p></div>
      <Carte className="p-6 sm:p-8">
        {merci ? <Vide icone={Heart} titre="Merci pour votre avis">Il aidera l'équipe à améliorer l'accueil et les soins.</Vide> : (
          <form className="space-y-7" onSubmit={async (e) => { e.preventDefault(); if (await envoyer(() => api.post('avis/', f))) setMerci(true) }}>
            <div>
              <h1 className="text-2xl font-bold tracking-tight">Comment s'est passée votre visite ?</h1>
              <p className="mt-1 text-encre-2">Votre réponse est anonyme : ne donnez ni nom, ni détail médical.</p>
            </div>
            <Choix libelle="Centre visité" requis colonnes="sm:grid-cols-2" options={(options.data?.centres || []).map((c) => ({ valeur: c.id, libelle: c.nom }))} valeur={f.id_centre} changer={changer('id_centre')} />
            <fieldset>
              <legend className="mb-2 text-sm font-semibold">Votre note</legend>
              <div className="grid grid-cols-5 gap-2">
                {NOTES.map((libelle, i) => (
                  <label key={libelle} className={cx('flex flex-col items-center gap-1 rounded-carte border border-trait-fort px-1 py-3 text-center text-xs font-medium text-encre-2 transition focus-within:ring-2 focus-within:ring-accent hover:border-accent has-checked:border-accent has-checked:bg-accent-doux has-checked:text-accent-fort')}>
                    <input type="radio" name="note" required className="sr-only" checked={f.note_satisfaction === i + 1} onChange={() => changer('note_satisfaction')(i + 1)} />
                    <span className="text-2xl font-bold">{i + 1}</span><span className="max-sm:sr-only">{libelle}</span>
                  </label>
                ))}
              </div>
              <p className="mt-2 flex justify-between text-xs text-encre-2 sm:hidden" aria-hidden><span>{NOTES[0]}</span><span>{NOTES[4]}</span></p>
            </fieldset>
            <Texte libelle="Un commentaire ?" lignes={3} maxLength={1000} valeur={f.commentaire} changer={changer('commentaire')} />
            <Erreur erreur={erreur || options.error} />
            <Bouton type="submit" taille="grand" className="w-full" icone={Send} charge={charge} disabled={!f.id_centre || !f.note_satisfaction}>Envoyer mon avis</Bouton>
          </form>
        )}
      </Carte>
    </main>
  )
}
