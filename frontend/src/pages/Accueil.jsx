import { useQuery } from '@tanstack/react-query'
import { ClipboardList, FileClock, FolderPlus, ListOrdered, Pencil, UserRoundPlus } from 'lucide-react'
import { useState } from 'react'
import { Cadre } from '../composants/Cadre'
import { ChampsPatient, depuisPatient, LignePatient, PATIENT_VIDE, RecherchePatient, versPatient } from '../composants/Patient'
import { BadgeStatut, Bouton, Choix, Confirmation, Erreur, Fenetre, Liste, Menu, MenuLigne, Onglets, Resultat, Texte, useMessage, Vide } from '../design-system/ui'
import { api } from '../lib/api'
import { heure, identite, jour, nomPatient, numeroDossier } from '../lib/format'
import { useEnvoi, useFormulaire, useRafraichir } from '../lib/outils'
import { useFile, useListes } from '../lib/session'

const AIDES = {
  CONSULTANT: 'Le patient vient pour un nouveau problème de santé.',
  CONTROLE: 'Le patient revient pour le suivi d\'un problème déjà vu.',
  SOINS: 'Pansement, injection ou autre soin, sans consultation.',
}
const VISITE_VIDE = { type_visite: 'CONSULTANT', service_orientation: 'MEDECINE', mode_entree: 'Venu de lui-même', motif: '' }

function ChampsVisite({ f, changer, remplacer }) {
  const listes = useListes()
  const type = (v) => remplacer((x) => ({ ...x, type_visite: v, service_orientation: v === 'SOINS' ? 'SOINS' : x.service_orientation === 'SOINS' ? 'MEDECINE' : x.service_orientation }))
  const motifRequis = f.type_visite === 'CONSULTANT' && f.service_orientation !== 'LABORATOIRE'
  return (
    <div className="space-y-5">
      <Choix libelle="Type de visite" requis valeur={f.type_visite} changer={type} options={(listes.types_visite || []).map((t) => ({ ...t, aide: AIDES[t.valeur] }))} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Liste libelle="Service demandé" requis vide={null} valeur={f.service_orientation} changer={changer('service_orientation')} options={listes.orientations} />
        <Liste libelle="Arrivée" vide={null} valeur={f.mode_entree} changer={changer('mode_entree')} options={listes.modes_entree} />
      </div>
      <Texte libelle="Motif de la visite" requis={motifRequis} valeur={f.motif} changer={changer('motif')} maxLength={255} placeholder="Ex. fièvre depuis deux jours" />
    </div>
  )
}

function FormulaireVisite({ patient, terminer }) {
  const [f, changer, remplacer] = useFormulaire(VISITE_VIDE)
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  return (
    <form className="space-y-5" onSubmit={async (e) => {
      e.preventDefault()
      const v = await envoyer(() => api.post(`accueil/patients/${patient.id_patient}/visites/`, f))
      if (!v) return
      message(`Visite n° ${v.numero_ordre} enregistrée : ${v.orientation_libelle}`)
      rafraichir('file-accueil', 'fiche-accueil')
      terminer()
    }}>
      <ChampsVisite {...{ f, changer, remplacer }} />
      <Erreur erreur={erreur} />
      <Bouton type="submit" className="w-full" charge={charge}>Enregistrer et fermer</Bouton>
    </form>
  )
}

function NouveauDossier({ ouvert, fermer, ouvrirDossier }) {
  const [f, changer, remplacer] = useFormulaire(PATIENT_VIDE)
  const [doublons, setDoublons] = useState(null)
  const { charge, erreur, setErreur, envoyer } = useEnvoi()
  const message = useMessage()
  const quitter = () => { fermer(); setTimeout(() => { remplacer(PATIENT_VIDE); setDoublons(null); setErreur(null) }, 300) }
  const creer = (confirmer) => envoyer(async () => {
    try {
      const patient = await api.post('accueil/patients/', { ...versPatient(f), ...(confirmer && { confirmer_creation: true }) })
      message(`Dossier ${numeroDossier(patient.id_patient)} créé`)
      quitter()
      ouvrirDossier(patient, 'visite')
    } catch (e) {
      if (!e.donnees?.doublons) throw e
      setDoublons(e.donnees.doublons)
    }
  })
  return (
    <Fenetre ouvert={ouvert} fermer={quitter} protege taille="large" titre={doublons ? 'Ce patient a peut-être déjà un dossier' : 'Nouveau dossier patient'}
      pied={doublons ? <>
        <Bouton variante="secondaire" onClick={() => setDoublons(null)}>Revoir la saisie</Bouton>
        <Bouton variante="secondaire" charge={charge} onClick={() => creer(true)}>C'est une autre personne, créer le dossier</Bouton>
      </> : <Bouton type="submit" form="nouveau-dossier" charge={charge} icone={FolderPlus}>Créer le dossier</Bouton>}>
      {doublons && (
        <div className="px-6 py-5">
          <p className="mb-4 text-encre-2">Ouvrez le dossier existant s'il s'agit de la même personne.</p>
          <ul className="divide-y divide-trait rounded-carte border border-trait">
            {doublons.map((p) => (
              <li key={p.id_patient} className="px-5 py-4">
                <LignePatient patient={p} detail={[numeroDossier(p.id_patient), p.date_naissance && `né(e) le ${jour(p.date_naissance)}`, p.matricule_ou_carte_etudiant, p.contacts].filter(Boolean).join(' · ')}>
                  <Bouton taille="petit" onClick={() => { quitter(); ouvrirDossier(p, 'visite') }}>Ouvrir ce dossier</Bouton>
                </LignePatient>
              </li>
            ))}
          </ul>
          <Erreur erreur={erreur} className="mt-4" />
        </div>
      )}
      <form id="nouveau-dossier" hidden={!!doublons} className="px-6 py-6" onSubmit={(e) => { e.preventDefault(); creer(false) }}>
        <ChampsPatient {...{ f, changer, remplacer }} />
        <Erreur erreur={!doublons && erreur} className="mt-6" />
      </form>
    </Fenetre>
  )
}

function ModifierFiche({ patient, terminer }) {
  const [f, changer, remplacer] = useFormulaire(depuisPatient(patient))
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  return (
    <form className="space-y-6" onSubmit={async (e) => {
      e.preventDefault()
      const ok = await envoyer(() => api.patch(`accueil/patients/${patient.id_patient}/`, versPatient(f)))
      if (!ok) return
      message('Fiche mise à jour')
      rafraichir('fiche-accueil', 'recherche', 'file-accueil')
      terminer()
    }}>
      <ChampsPatient {...{ f, changer, remplacer }} />
      <Erreur erreur={erreur} />
      <Bouton type="submit" className="w-full" charge={charge}>Enregistrer et fermer</Bouton>
    </form>
  )
}

function DossierPatient({ choix, fermer }) {
  const id = choix?.patient.id_patient
  const [onglet, setOnglet] = useState('visite')
  const [dernier, setDernier] = useState(choix)
  if (choix && choix !== dernier) { setDernier(choix); setOnglet(choix.onglet) }
  const requete = useQuery({ queryKey: ['fiche-accueil', id], queryFn: () => api.get(`accueil/patients/${id}/`), enabled: !!id })
  const patient = dernier?.patient
  if (!patient) return null
  return (
    <Fenetre ouvert={!!choix} fermer={fermer} tiroir protege titre={nomPatient(patient)} sousTitre={`${numeroDossier(patient.id_patient)} · ${identite(patient)}`}>
      <div className="px-6 py-5">
        <Onglets libelle="Dossier" actif={onglet} changer={setOnglet} onglets={[{ cle: 'visite', libelle: 'Nouvelle visite' }, { cle: 'fiche', libelle: 'Modifier la fiche' }, { cle: 'historique', libelle: 'Visites passées' }]} />
        <div className="mt-6">
          {onglet === 'visite' && <FormulaireVisite key={patient.id_patient} patient={patient} terminer={fermer} />}
          {onglet === 'fiche' && <Resultat requete={requete}>{(d) => <ModifierFiche key={d.patient.id_patient} patient={d.patient} terminer={fermer} />}</Resultat>}
          {onglet === 'historique' && (
            <Resultat requete={requete}>
              {({ visites }) => visites.length ? (
                <ul className="divide-y divide-trait">
                  {visites.map((v) => (
                    <li key={v.id_visite} className="flex items-center gap-4 py-3.5">
                      <div className="flex-1"><p className="font-semibold">{jour(v.date_heure_arrivee)} · {v.type_libelle}</p><p className="text-sm text-encre-2">{v.orientation_libelle} · {v.centre}</p></div>
                      <BadgeStatut visite={v} />
                    </li>
                  ))}
                </ul>
              ) : <Vide icone={FileClock} titre="Aucune visite pour le moment" />}
            </Resultat>
          )}
        </div>
      </div>
    </Fenetre>
  )
}

function ModifierVisite({ visite, terminer }) {
  const [f, changer, remplacer] = useFormulaire({ type_visite: visite.type_visite, service_orientation: visite.service_orientation, mode_entree: visite.mode_entree, motif: visite.motif })
  const [annuler, setAnnuler] = useState(false)
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  const envoi = async (corps, texte) => {
    if (!await envoyer(() => api.patch(`accueil/visites/${visite.id_visite}/`, corps))) return
    message(texte)
    rafraichir('file-accueil')
    terminer()
  }
  return (
    <Fenetre ouvert fermer={terminer} protege titre={nomPatient(visite.patient)} sousTitre={`Visite n° ${visite.numero_ordre}`} pied={<>
      <Bouton variante="danger-doux" onClick={() => setAnnuler(true)}>Annuler la visite</Bouton>
      <Bouton type="submit" form="modifier-visite" charge={charge}>Enregistrer et fermer</Bouton>
    </>}>
      <form id="modifier-visite" className="space-y-5 px-6 py-5" onSubmit={(e) => { e.preventDefault(); envoi(f, 'Visite mise à jour') }}>
        <ChampsVisite {...{ f, changer, remplacer }} />
        <Erreur erreur={!annuler && erreur} />
      </form>
      <Confirmation ouvert={annuler} fermer={() => setAnnuler(false)} titre="Annuler cette visite ?" action="Annuler la visite" danger charge={charge} erreur={erreur} onConfirmer={() => envoi({ annuler: true }, 'Visite annulée')}>
        Le patient quittera la file. Son dossier est conservé.
      </Confirmation>
    </Fenetre>
  )
}

function FileDuJour({ requete, ouvert, fermer }) {
  const [visite, setVisite] = useState(null)
  return (
    <Fenetre ouvert={ouvert} fermer={fermer} tiroir titre="File du jour" sousTitre="Mise à jour automatique">
      <Resultat requete={requete} vide={<Vide icone={ClipboardList} titre="Personne pour le moment">Les visites enregistrées aujourd'hui s'afficheront ici.</Vide>}>
        {(visites) => (
          <ul className="divide-y divide-trait">
            {visites.map((v) => (
              <li key={v.id_visite} className="flex items-center gap-3 px-6 py-3.5">
                <LignePatient className="min-w-0 flex-1" patient={v.patient} detail={`${heure(v.date_heure_arrivee)} · n° ${v.numero_ordre.split('-')[1]} · ${v.orientation_libelle}`}><BadgeStatut visite={v} /></LignePatient>
                <Bouton variante="discret" taille="petit" icone={Pencil} disabled={v.statut_visite !== 'EN_ATTENTE'} aria-label={`Modifier la visite de ${nomPatient(v.patient)}`} title={v.statut_visite === 'EN_ATTENTE' ? 'Modifier' : 'Déjà pris en charge'} onClick={() => setVisite(v)} />
              </li>
            ))}
          </ul>
        )}
      </Resultat>
      {visite && <ModifierVisite visite={visite} terminer={() => setVisite(null)} />}
    </Fenetre>
  )
}

export default function Accueil() {
  const [fenetre, setFenetre] = useState(null)
  const [choix, setChoix] = useState(null)
  const file = useFile('file-accueil', 'accueil/file/')
  const enAttente = (file.data || []).filter((v) => v.statut_visite === 'EN_ATTENTE').length
  const ouvrirDossier = (patient, onglet = 'visite') => { setFenetre(null); setChoix({ patient, onglet }) }
  return (
    <Cadre menus={
      <Menu libelle="Dossiers" icone={ListOrdered} badge={enAttente}>
        <MenuLigne icone={ListOrdered} badge={enAttente} aide="Suivre, corriger ou annuler une visite" onClick={() => setFenetre('file')}>File du jour</MenuLigne>
        <MenuLigne icone={FileClock} aide="Ancien patient : nouvelle visite" onClick={() => setFenetre('historique')}>Historique rapide</MenuLigne>
        <MenuLigne icone={Pencil} aide="Corriger l'identité ou les contacts" onClick={() => setFenetre('edition')}>Modifier une fiche</MenuLigne>
      </Menu>
    }>
      <main className="mx-auto flex max-w-2xl flex-col px-5 pt-[14dvh] pb-24">
        <h1 className="mb-6 text-center text-3xl font-bold tracking-tight">Rechercher un patient</h1>
        <RecherchePatient grand autoFocus chemin="accueil/patients/" choisir={ouvrirDossier}
          siVide={<Bouton icone={UserRoundPlus} onClick={() => setFenetre('nouveau')}>Créer son dossier</Bouton>} />
        <Bouton taille="grand" variante="principal" icone={UserRoundPlus} className="mt-5 w-full" onClick={() => setFenetre('nouveau')}>Nouveau dossier patient</Bouton>
      </main>
      <NouveauDossier ouvert={fenetre === 'nouveau'} fermer={() => setFenetre(null)} ouvrirDossier={ouvrirDossier} />
      <FileDuJour requete={file} ouvert={fenetre === 'file'} fermer={() => setFenetre(null)} />
      <Fenetre ouvert={['historique', 'edition'].includes(fenetre)} fermer={() => setFenetre(null)} titre={fenetre === 'edition' ? 'Modifier une fiche' : 'Historique rapide'} sousTitre="Retrouvez d'abord le patient">
        <div className="min-h-72 px-6 py-5"><RecherchePatient key={fenetre} chemin="accueil/patients/" choisir={(p) => ouvrirDossier(p, fenetre === 'edition' ? 'fiche' : 'visite')} /></div>
      </Fenetre>
      <DossierPatient choix={choix} fermer={() => setChoix(null)} />
    </Cadre>
  )
}
