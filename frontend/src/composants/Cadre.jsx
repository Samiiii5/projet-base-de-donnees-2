/* Ossature des postes : barre haute fixe, sans barre latérale. */
import { ArrowLeftRight, LogOut, MessageSquareText, UserRound } from 'lucide-react'
import { useState } from 'react'
import { Bouton, Erreur, Fenetre, Menu, MenuLigne, Texte, useMessage } from '../design-system/ui'
import { api } from '../lib/api'
import { useEnvoi, useFormulaire } from '../lib/outils'
import { useSession } from '../lib/session'
import { BoutonSignaler, MesSignalements, useSignalements } from './Signalements'

const TITRES = { ACCUEIL: 'ACCUEIL', MEDECIN: 'MÉDECIN', LABORATOIRE: 'LABORATOIRE', PHARMACIE: 'PHARMACIE', CAISSE: 'CAISSE', DIRECTION: 'DIRECTION', ADMINISTRATION: 'ADMINISTRATION' }

function PasserLaMain({ ouvert, fermer }) {
  const { ouvrir } = useSession()
  const [f, changer] = useFormulaire({ identifiant: '', mot_de_passe: '' })
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const valider = async (e) => {
    e.preventDefault()
    const session = await envoyer(() => api.post('session/relais/', f))
    if (session) { ouvrir(session); message(`Poste repris par ${session.agent.nom_complet}`) }
  }
  return (
    <Fenetre ouvert={ouvert} fermer={fermer} taille="petit" titre="Passer la main" sousTitre="Un collègue du même service s'identifie, le poste reste ouvert."
      pied={<Bouton type="submit" form="relais" icone={ArrowLeftRight} charge={charge}>Prendre le poste</Bouton>}>
      <form id="relais" onSubmit={valider} className="space-y-4 px-6 py-5">
        <Texte libelle="Identifiant du collègue" requis valeur={f.identifiant} changer={changer('identifiant')} autoComplete="off" autoCapitalize="none" />
        <Texte libelle="Mot de passe" requis type="password" valeur={f.mot_de_passe} changer={changer('mot_de_passe')} autoComplete="off" />
        <Erreur erreur={erreur} />
      </form>
    </Fenetre>
  )
}

export function MenuUtilisateur({ versLeHaut }) {
  const { session, deconnecter } = useSession()
  const [fenetre, setFenetre] = useState(null)
  const enAttente = (useSignalements().data || []).filter((s) => s.a_repondre).length
  return (
    <div className="flex items-center gap-1">
      <Menu droite={!versLeHaut} compact icone={UserRound} libelle="Mon poste" badge={enAttente} ariaLabel="Mon poste">
        <div className="border-b border-trait px-3 pt-2 pb-3">
          <p className="text-sm font-semibold">{session.agent.nom_complet}</p>
          <p className="text-xs text-encre-3">{[session.agent.specialite, session.centre?.nom || 'Les deux centres'].filter(Boolean).join(' · ')}</p>
        </div>
        <div className="pt-1.5">
          <MenuLigne icone={MessageSquareText} badge={enAttente} onClick={() => setFenetre('messages')}>Messages de l'administration</MenuLigne>
          <MenuLigne icone={ArrowLeftRight} aide="Changement d'agent sans fermer le poste" onClick={() => setFenetre('relais')}>Passer la main</MenuLigne>
        </div>
      </Menu>
      <Bouton variante="discret" taille="petit" icone={LogOut} onClick={deconnecter} className="h-10" aria-label="Déconnexion"><span className="max-md:sr-only">Déconnexion</span></Bouton>
      <MesSignalements ouvert={fenetre === 'messages'} fermer={() => setFenetre(null)} />
      <PasserLaMain ouvert={fenetre === 'relais'} fermer={() => setFenetre(null)} />
    </div>
  )
}

export function Logo({ className = 'size-9' }) {
  return <img src="/favicon.svg" alt="" className={className} />
}

export function Cadre({ menus, children }) {
  const { session } = useSession()
  return (
    <div className="min-h-dvh pt-16">
      <header className="fixed inset-x-0 top-0 z-30 h-16 border-b border-trait bg-carte/95 backdrop-blur">
        <div className="mx-auto flex h-full max-w-7xl items-center gap-2 px-4 sm:gap-3 sm:px-6">
          <Logo className="size-8" />
          <div className="leading-tight sm:mr-6">
            <p className="font-extrabold tracking-[0.06em]">{TITRES[session.service]}</p>
            {session.centre && <p className="text-xs text-encre-3 max-sm:hidden">{session.centre.nom}</p>}
          </div>
          <nav aria-label="Actions du poste" className="flex flex-1 items-center gap-1">{menus}</nav>
          <MenuUtilisateur />
        </div>
      </header>
      {children}
      {session.service !== 'ADMINISTRATION' && <BoutonSignaler />}
    </div>
  )
}

export const Contenu = ({ className = '', ...props }) => <main {...props} className={`mx-auto max-w-7xl px-4 pt-8 pb-24 sm:px-6 ${className}`} />

export function TitrePage({ titre, sousTitre, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{titre}</h1>
        {sousTitre && <p className="mt-1 text-encre-2">{sousTitre}</p>}
      </div>
      {children}
    </div>
  )
}
