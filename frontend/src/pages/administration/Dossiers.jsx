import { useQuery } from '@tanstack/react-query'
import { Copy, Pencil, Undo2 } from 'lucide-react'
import { useState } from 'react'
import { TitrePage } from '../../composants/Cadre'
import { ChampsPatient, depuisPatient, RecherchePatient, versPatient } from '../../composants/Patient'
import { Badge, BadgeStatut, Bouton, Carte, Confirmation, cx, Erreur, Fenetre, Liste, Resultat, Texte, useMessage, Vide } from '../../design-system/ui'
import { api } from '../../lib/api'
import { francs, identite, jour, nomPatient, numeroDossier } from '../../lib/format'
import { useEnvoi, useFormulaire, useRafraichir } from '../../lib/outils'
import { useListes } from '../../lib/session'

/* --- Doublons ------------------------------------------------------------ */

export function Doublons() {
  const requete = useQuery({ queryKey: ['doublons'], queryFn: () => api.get('administration/doublons/') })
  const [gardes, setGardes] = useState({})
  const [fusion, setFusion] = useState(null)
  const { charge, erreur, setErreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  const parDefaut = (g) => [...g.patients].sort((a, b) => b.nb_visites - a.nb_visites)[0].id_patient
  return (
    <>
      <TitrePage titre="Fusionner les doublons" sousTitre="Choisissez le dossier à conserver : il reçoit les visites de l'autre." />
      <Resultat requete={requete} vide={<Carte><Vide icone={Copy} titre="Aucun doublon détecté" /></Carte>}>
        {(groupes) => (
          <ul className="space-y-5">
            {groupes.map((g) => {
              const cle = g.patients.map((p) => p.id_patient).join('-')
              const garde = gardes[cle] ?? parDefaut(g)
              return (
                <Carte as="li" key={cle} className="p-5">
                  <Badge ton="attente">{g.raison}</Badge>
                  <div className="mt-4 grid gap-3 md:grid-cols-2">
                    {g.patients.map((p) => (
                      <label key={p.id_patient} className={cx('flex gap-3 rounded-champ border p-4 transition', garde === p.id_patient ? 'border-accent bg-accent-doux/60' : 'border-trait hover:border-trait-fort')}>
                        <input type="radio" name={cle} className="mt-1 size-4 accent-accent" checked={garde === p.id_patient} onChange={() => setGardes((x) => ({ ...x, [cle]: p.id_patient }))} />
                        <span className="text-sm">
                          <span className="block text-base font-bold">{nomPatient(p)}</span>
                          <span className="block text-encre-2">{numeroDossier(p.id_patient)} · {identite(p)}</span>
                          <span className="block text-encre-2">{p.date_naissance ? `Né(e) le ${jour(p.date_naissance)}` : 'Date de naissance inconnue'} · {p.matricule_ou_carte_etudiant || 'sans matricule'}</span>
                          <span className="block text-encre-2">{p.contacts || 'Sans téléphone'} · {p.nb_visites} visite{p.nb_visites > 1 && 's'}</span>
                          {garde !== p.id_patient && <Bouton variante="secondaire" taille="petit" className="mt-3" onClick={() => { setErreur(null); setFusion({ garde: g.patients.find((x) => x.id_patient === garde), doublon: p }) }}>Fusionner dans l'autre dossier</Bouton>}
                        </span>
                      </label>
                    ))}
                  </div>
                </Carte>
              )
            })}
          </ul>
        )}
      </Resultat>
      <Confirmation ouvert={!!fusion} fermer={() => setFusion(null)} titre="Fusionner ces dossiers ?" action="Fusionner" danger charge={charge} erreur={erreur}
        onConfirmer={() => envoyer(async () => { await api.post('administration/fusion/', { id_conserve: fusion.garde.id_patient, id_doublon: fusion.doublon.id_patient }); message('Dossiers fusionnés'); await rafraichir('doublons'); setFusion(null) })}>
        {fusion && <p>Le dossier <b className="text-encre">{numeroDossier(fusion.doublon.id_patient)}</b> sera absorbé par <b className="text-encre">{numeroDossier(fusion.garde.id_patient)}, {nomPatient(fusion.garde)}</b>. Cette action est définitive.</p>}
      </Confirmation>
    </>
  )
}

/* --- Corrections --------------------------------------------------------- */

function CorrigerIdentite({ patient, fermer, apres }) {
  const [f, changer, remplacer] = useFormulaire(depuisPatient(patient))
  const { charge, erreur, envoyer } = useEnvoi()
  return (
    <Fenetre ouvert fermer={fermer} protege taille="large" titre="Corriger l'identité" pied={<Bouton type="submit" form="identite" charge={charge}>Enregistrer la correction</Bouton>}>
      <form id="identite" className="px-6 py-6" onSubmit={(e) => { e.preventDefault(); envoyer(async () => { await api.patch(`administration/patients/${patient.id_patient}/`, versPatient(f)); apres() }) }}>
        <ChampsPatient {...{ f, changer, remplacer }} /><Erreur erreur={erreur} className="mt-5" />
      </form>
    </Fenetre>
  )
}

function CorrigerVisite({ visite, fermer, apres }) {
  const listes = useListes()
  const [f, changer] = useFormulaire({ type_visite: visite.type_visite, mode_entree: visite.mode_entree, service_orientation: visite.service_orientation })
  const { charge, erreur, envoyer } = useEnvoi()
  const envoi = (corps) => envoyer(async () => { await api.patch(`administration/visites/${visite.id_visite}/`, corps); apres() })
  return (
    <Fenetre ouvert fermer={fermer} taille="petit" titre={`Visite n° ${visite.numero_ordre}`} pied={<><Bouton variante="danger-doux" disabled={charge} icone={Undo2} onClick={() => envoi({ annuler: true })}>Annuler la visite</Bouton><Bouton type="submit" form="visite" charge={charge}>Enregistrer</Bouton></>}>
      <form id="visite" className="space-y-4 px-6 py-5" onSubmit={(e) => { e.preventDefault(); envoi(f) }}>
        <Liste libelle="Type de visite" vide={null} valeur={f.type_visite} changer={changer('type_visite')} options={listes.types_visite} />
        <Liste libelle="Arrivée" vide={null} valeur={f.mode_entree} changer={changer('mode_entree')} options={listes.modes_entree} />
        <Liste libelle="Service demandé" vide={null} disabled={visite.statut_visite !== 'EN_ATTENTE'} valeur={f.service_orientation} changer={changer('service_orientation')} options={listes.orientations} />
        <Erreur erreur={erreur} />
      </form>
    </Fenetre>
  )
}

function CorrigerPrestation({ prestation, fermer, apres }) {
  const listes = useListes()
  const [f, changer] = useFormulaire({ nature_prestation: prestation.nature_prestation, cout_unitaire: prestation.cout_unitaire, mode_prise_en_charge: prestation.mode_prise_en_charge, montant_recu: prestation.montant_recu })
  const { charge, erreur, envoyer } = useEnvoi()
  return (
    <Fenetre ouvert fermer={fermer} taille="petit" titre="Corriger la prestation" pied={<Bouton type="submit" form="prestation" charge={charge}>Enregistrer la correction</Bouton>}>
      <form id="prestation" className="space-y-4 px-6 py-5" onSubmit={(e) => { e.preventDefault(); envoyer(async () => { await api.patch(`administration/prestations/${prestation.id_prestation}/`, { ...f, cout_unitaire: Number(f.cout_unitaire), montant_recu: Number(f.montant_recu) }); apres() }) }}>
        <Liste libelle="Prestation" vide={null} valeur={f.nature_prestation} changer={changer('nature_prestation')} options={listes.natures} />
        <Texte libelle="Montant (F)" type="number" min={1} requis valeur={f.cout_unitaire} changer={changer('cout_unitaire')} />
        <Liste libelle="Prise en charge" vide={null} valeur={f.mode_prise_en_charge} changer={changer('mode_prise_en_charge')} options={listes.protections} aide="La part structure est recalculée." />
        <Texte libelle="Reçu du patient (F)" type="number" min={0} requis disabled={!prestation.date_facturation} valeur={f.montant_recu} changer={changer('montant_recu')} />
        <Erreur erreur={erreur} />
      </form>
    </Fenetre>
  )
}

export function Corrections() {
  const [patient, setPatient] = useState(null)
  const [fenetre, setFenetre] = useState(null)
  const id = patient?.id_patient
  const requete = useQuery({ queryKey: ['dossier-admin', id], queryFn: () => api.get(`administration/patients/${id}/`), enabled: !!id })
  const message = useMessage()
  const rafraichir = useRafraichir()
  const apres = () => { message('Correction enregistrée'); setFenetre(null); rafraichir('dossier-admin', 'recherche') }
  return (
    <div className="mx-auto max-w-4xl">
      <TitrePage titre="Corriger un dossier" sousTitre="Identité, visites et montants. Les informations médicales sont corrigées par leur auteur.">
        {patient && <Bouton variante="secondaire" onClick={() => setPatient(null)}>Autre patient</Bouton>}
      </TitrePage>
      {!patient ? <RecherchePatient grand chemin="administration/patients/" choisir={setPatient} /> : (
        <Resultat requete={requete}>
          {(d) => (
            <div className="space-y-5">
              <Carte className="flex flex-wrap items-center gap-4 p-5">
                <div className="flex-1"><p className="text-lg font-bold">{nomPatient(d.patient)}</p><p className="text-sm text-encre-2">{numeroDossier(id)} · {identite(d.patient)} · {d.patient.contacts || 'sans téléphone'}</p></div>
                <Bouton variante="secondaire" taille="petit" icone={Pencil} onClick={() => setFenetre({ type: 'identite', valeur: d.patient })}>Corriger l'identité</Bouton>
              </Carte>
              {d.visites.map((v) => (
                <Carte key={v.id_visite} className="p-5">
                  <div className="flex flex-wrap items-center gap-3">
                    <div className="flex-1"><p className="font-semibold">{jour(v.date_heure_arrivee)} · n° {v.numero_ordre}</p><p className="text-sm text-encre-2">{v.type_libelle} · {v.orientation_libelle} · {v.centre}</p></div>
                    <BadgeStatut visite={v} />{v.statut_visite !== 'ANNULEE' && <Bouton variante="discret" taille="petit" icone={Pencil} onClick={() => setFenetre({ type: 'visite', valeur: v })}>Corriger</Bouton>}
                  </div>
                  {v.prestations.length > 0 && <ul className="mt-4 divide-y divide-trait border-t border-trait text-sm">{v.prestations.map((p) => <li key={p.id_prestation} className="flex items-center gap-3 pt-2 pb-1"><span className="flex-1">{p.nature_prestation} : {francs(p.cout_unitaire)}, {p.mode_libelle}</span><span className="text-encre-2">{p.date_facturation ? `Reçu ${francs(p.montant_recu)}` : 'Non encaissé'}</span><Bouton variante="discret" taille="petit" onClick={() => setFenetre({ type: 'prestation', valeur: p })}>Corriger</Bouton></li>)}</ul>}
                </Carte>
              ))}
            </div>
          )}
        </Resultat>
      )}
      {fenetre?.type === 'identite' && <CorrigerIdentite patient={fenetre.valeur} fermer={() => setFenetre(null)} apres={apres} />}
      {fenetre?.type === 'visite' && <CorrigerVisite visite={fenetre.valeur} fermer={() => setFenetre(null)} apres={apres} />}
      {fenetre?.type === 'prestation' && <CorrigerPrestation prestation={fenetre.valeur} fermer={() => setFenetre(null)} apres={apres} />}
    </div>
  )
}
