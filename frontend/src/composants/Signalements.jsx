import { useQuery } from '@tanstack/react-query'
import { Flag, MessageSquareText, Send } from 'lucide-react'
import { useState } from 'react'
import { Badge, Bouton, Case, Erreur, Fenetre, Resultat, Texte, useMessage, Vide } from '../design-system/ui'
import { api } from '../lib/api'
import { jourHeure } from '../lib/format'
import { useEnvoi, useFormulaire, useRafraichir } from '../lib/outils'

export const STATUTS_SIGNALEMENT = {
  NOUVEAU: ['attente', 'Nouveau'], EN_COURS: ['info', 'Question posée'], REPONDU: ['violet', 'Réponse reçue'],
  RESOLU: ['succes', 'Corrigé'], REJETE: ['neutre', 'Classé sans suite'],
}
const ACTIONS = { INTERPELLATION: 'Question', REPONSE: 'Réponse', RESOLU: 'Corrigé', REJETE: 'Classé sans suite' }

export const useSignalements = () =>
  useQuery({ queryKey: ['mes-signalements'], queryFn: () => api.get('signalements/'), refetchInterval: 30000 })

export function FilSignalement({ s }) {
  return (
    <ol className="space-y-3">
      {s.suites.map((x, i) => (
        <li key={i} className="rounded-champ bg-creux px-4 py-3 text-sm">
          <p className="text-xs text-encre-2"><b className="text-encre">{x.auteur}</b> · {ACTIONS[x.action]}{x.destinataire && ` à ${x.destinataire}`} · {jourHeure(x.date)}</p>
          {x.message && <p className="mt-1 whitespace-pre-wrap">{x.message}</p>}
        </li>
      ))}
    </ol>
  )
}

export function SignalerErreur({ ouvert, fermer }) {
  const [f, changer, setF] = useFormulaire({ reference: '', description: '', urgent: false })
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  const valider = async (e) => {
    e.preventDefault()
    const ok = await envoyer(() => api.post('signalements/', f))
    if (!ok) return
    message(ok.message)
    setF({ reference: '', description: '', urgent: false })
    rafraichir('mes-signalements')
    fermer()
  }
  return (
    <Fenetre ouvert={ouvert} fermer={fermer} protege titre="Signaler une erreur" sousTitre="L'administration vous répondra ici même." taille="petit"
      pied={<Bouton type="submit" form="signalement" icone={Send} charge={charge}>Envoyer</Bouton>}>
      <form id="signalement" onSubmit={valider} className="space-y-5 px-6 py-5">
        <Texte libelle="Dossier concerné" valeur={f.reference} changer={changer('reference')} maxLength={80} placeholder="Ex. C261227-004" aide="Numéro d'ordre de la visite ou numéro de dossier" />
        <Texte libelle="Que s'est-il passé ?" requis lignes={4} valeur={f.description} changer={changer('description')} maxLength={1000} aide="N'écrivez aucune information médicale." />
        <Case libelle="C'est urgent" valeur={f.urgent} changer={changer('urgent')} />
        <Erreur erreur={erreur} />
      </form>
    </Fenetre>
  )
}

function Reponse({ s }) {
  const [texte, setTexte] = useState('')
  const { charge, erreur, envoyer } = useEnvoi()
  const rafraichir = useRafraichir()
  return (
    <form className="mt-3 space-y-3" onSubmit={async (e) => {
      e.preventDefault()
      await envoyer(async () => { await api.post(`signalements/${s.id}/reponse/`, { message: texte }); await rafraichir('mes-signalements') })
    }}>
      <Texte libelle="Votre réponse" requis lignes={2} valeur={texte} changer={setTexte} />
      <Erreur erreur={erreur} />
      <Bouton type="submit" taille="petit" icone={Send} charge={charge}>Répondre</Bouton>
    </form>
  )
}

export function MesSignalements({ ouvert, fermer }) {
  const requete = useSignalements()
  return (
    <Fenetre ouvert={ouvert} fermer={fermer} tiroir titre="Messages de l'administration">
      <Resultat requete={requete} vide={<Vide icone={MessageSquareText} titre="Aucun message">Vos signalements et les questions de l'administration apparaîtront ici.</Vide>}>
        {(liste) => (
          <ul className="divide-y divide-trait">
            {liste.map((s) => (
              <li key={s.id} className="px-6 py-5">
                <div className="flex items-start justify-between gap-3">
                  <p className="font-semibold">{s.reference || 'Sans référence'}</p>
                  <Badge ton={STATUTS_SIGNALEMENT[s.statut][0]}>{STATUTS_SIGNALEMENT[s.statut][1]}</Badge>
                </div>
                <p className="mt-0.5 mb-3 text-xs text-encre-3">{s.auteur} · {jourHeure(s.date)}</p>
                <p className="mb-3 text-sm whitespace-pre-wrap">{s.description}</p>
                <FilSignalement s={s} />
                {s.a_repondre && <Reponse s={s} />}
              </li>
            ))}
          </ul>
        )}
      </Resultat>
    </Fenetre>
  )
}

export function BoutonSignaler() {
  const [ouvert, setOuvert] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOuvert(true)}
        className="fixed right-5 bottom-5 z-20 flex items-center gap-2 rounded-full border border-trait bg-carte/95 px-4 py-2.5 text-xs font-semibold text-encre-2 shadow-carte transition hover:border-trait-fort hover:text-encre">
        <Flag className="size-3.5" aria-hidden /> Signaler une erreur
      </button>
      <SignalerErreur ouvert={ouvert} fermer={() => setOuvert(false)} />
    </>
  )
}
