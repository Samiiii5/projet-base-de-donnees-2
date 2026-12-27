import { useQuery } from '@tanstack/react-query'
import { Check, Send, ShieldCheck, X } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { TitrePage } from '../../composants/Cadre'
import { FilSignalement, STATUTS_SIGNALEMENT } from '../../composants/Signalements'
import { Badge, Bouton, Carte, Erreur, Fenetre, Liste, Onglets, Resultat, Texte, useMessage, Vide } from '../../design-system/ui'
import { api } from '../../lib/api'
import { jourHeure } from '../../lib/format'
import { useEnvoi, useRafraichir } from '../../lib/outils'

const clos = (s) => ['RESOLU', 'REJETE'].includes(s.statut)

function Traiter({ s, fermer }) {
  const comptes = useQuery({ queryKey: ['comptes'], queryFn: () => api.get('administration/utilisateurs/') })
  const [texte, setTexte] = useState('')
  const [destinataire, setDestinataire] = useState(String(s.id_auteur))
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  const naviguer = useNavigate()
  const agir = (action, retour) => envoyer(async () => {
    await api.post(`administration/signalements/${s.id}/`, { action, message: texte, id_destinataire: destinataire })
    message(retour)
    await rafraichir('signalements')
    fermer()
  })
  return (
    <Fenetre ouvert fermer={fermer} tiroir protege titre={s.reference || 'Signalement'} sousTitre={`${s.auteur} · ${s.service}${s.centre ? ` · ${s.centre}` : ''} · ${jourHeure(s.date)}`}>
      <div className="space-y-5 px-6 py-5">
        <p className="text-[0.9375rem] leading-relaxed whitespace-pre-wrap">{s.description}</p>
        <FilSignalement s={s} />
        {clos(s) ? <Badge ton={STATUTS_SIGNALEMENT[s.statut][0]}>{STATUTS_SIGNALEMENT[s.statut][1]}</Badge> : (
          <>
            <Bouton variante="secondaire" taille="petit" onClick={() => naviguer('/administration/corriger')}>Corriger un dossier</Bouton>
            <div className="space-y-4 border-t border-trait pt-5">
              <Texte libelle="Message" lignes={3} valeur={texte} changer={setTexte} maxLength={1000} />
              <Liste libelle="Question adressée à" vide={null} valeur={destinataire} changer={setDestinataire} aide="L'auteur de la saisie corrige lui-même les informations médicales."
                options={(comptes.data || []).filter((c) => c.statut_compte === 'ACTIF').map((c) => ({ valeur: String(c.id_utilisateur), libelle: `${c.nom_complet} (${c.centre || 'deux centres'})` }))} />
              <Erreur erreur={erreur} />
              <div className="flex flex-wrap gap-2">
                <Bouton icone={Check} disabled={charge} onClick={() => agir('RESOLU', 'Signalement corrigé')}>Marquer comme corrigé</Bouton>
                <Bouton variante="secondaire" icone={Send} disabled={charge || !texte.trim()} onClick={() => agir('INTERPELLATION', 'Question envoyée')}>Envoyer la question</Bouton>
                <Bouton variante="discret" icone={X} disabled={charge || !texte.trim()} title="Expliquez pourquoi dans le message" onClick={() => agir('REJETE', 'Signalement classé')}>Classer sans suite</Bouton>
              </div>
            </div>
          </>
        )}
      </div>
    </Fenetre>
  )
}

export default function Signalements({ requete }) {
  const [onglet, setOnglet] = useState('ouverts')
  const [choix, setChoix] = useState(null)
  const tous = requete.data || []
  const liste = tous.filter((s) => clos(s) === (onglet === 'clos')).sort((a, b) => b.urgent - a.urgent)
  return (
    <>
      <TitrePage titre="Signalements et corrections" sousTitre="Erreurs remontées par les services, à traiter avant le rapport mensuel.">
        <Onglets libelle="Filtre" actif={onglet} changer={setOnglet} onglets={[{ cle: 'ouverts', libelle: 'À traiter', nombre: tous.filter((s) => !clos(s)).length }, { cle: 'clos', libelle: 'Traités' }]} />
      </TitrePage>
      <Carte className="overflow-hidden">
        <Resultat requete={requete}>
          {() => liste.length ? (
            <ul className="divide-y divide-trait">
              {liste.map((s) => (
                <li key={s.id}>
                  <button type="button" onClick={() => setChoix(s)} className="flex w-full items-center gap-4 px-5 py-4 text-left transition hover:bg-creux focus-visible:outline-offset-[-2px]">
                    <div className="min-w-0 flex-1"><p className="truncate font-semibold">{s.reference || 'Sans référence'}</p><p className="truncate text-sm">{s.description}</p><p className="mt-1 text-xs text-encre-3">{s.service} · {s.centre || 'Deux centres'} · {s.auteur} · {jourHeure(s.date)}</p></div>
                    {s.urgent && !clos(s) && <Badge ton="alerte">Urgent</Badge>}<Badge ton={STATUTS_SIGNALEMENT[s.statut][0]}>{STATUTS_SIGNALEMENT[s.statut][1]}</Badge>
                  </button>
                </li>
              ))}
            </ul>
          ) : <Vide icone={ShieldCheck} titre={onglet === 'clos' ? 'Aucun signalement traité' : 'Aucune erreur à traiter'} />}
        </Resultat>
      </Carte>
      {choix && <Traiter s={choix} fermer={() => setChoix(null)} />}
    </>
  )
}
