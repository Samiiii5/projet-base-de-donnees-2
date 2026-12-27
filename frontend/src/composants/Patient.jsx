import { Search, UserRoundSearch } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Case, Choix, cx, Liste, SqueletteListe, Texte, Vide } from '../design-system/ui'
import { api } from '../lib/api'
import { aujourdhui, identite, nomPatient, numeroDossier } from '../lib/format'
import { useDiffere } from '../lib/outils'
import { useListes } from '../lib/session'

export function Initiales({ patient, className }) {
  return (
    <span aria-hidden className={cx('grid size-10 shrink-0 place-items-center rounded-full bg-accent-doux text-sm font-bold text-accent-fort', className)}>
      {patient.nom[0]}{patient.prenoms[0]}
    </span>
  )
}

export function LignePatient({ patient, detail, children, className }) {
  return (
    <div className={cx('flex items-center gap-4', className)}>
      <Initiales patient={patient} />
      <div className="min-w-0 flex-1 text-left">
        <p className="truncate font-semibold">{nomPatient(patient)}</p>
        <p className="truncate text-sm text-encre-2">{detail || [identite(patient), patient.matricule_ou_carte_etudiant].filter(Boolean).join(' · ')}</p>
      </div>
      {children}
    </div>
  )
}

/** Recherche de dossier : une seule barre, résultats au fil de la frappe. */
export function RecherchePatient({ chemin, choisir, grand, siVide, autoFocus, invite = 'Nom, prénoms, matricule, téléphone, école...' }) {
  const [texte, setTexte] = useState('')
  const q = useDiffere(texte.trim())
  const requete = useQuery({ queryKey: ['recherche', chemin, q], queryFn: () => api.get(chemin, { q }), enabled: q.length >= 2 })
  return (
    <div>
      <div className="relative">
        <Search className={cx('pointer-events-none absolute top-1/2 -translate-y-1/2 text-encre-3', grand ? 'left-5 size-5.5' : 'left-3.5 size-4.5')} aria-hidden />
        <input type="search" aria-label="Rechercher un patient" autoFocus={autoFocus} value={texte} onChange={(e) => setTexte(e.target.value)} placeholder={invite} autoComplete="off"
          className={cx('champ', grand ? 'h-16 rounded-carte pl-14 text-lg shadow-carte' : 'pl-10')} />
      </div>
      <div aria-live="polite">
        {q.length >= 2 && (
          <div className={cx('apparition mt-3 overflow-hidden rounded-carte border border-trait bg-carte', grand && 'shadow-carte')}>
            {requete.isPending ? <SqueletteListe lignes={2} /> : requete.data?.length ? (
              <ul className="max-h-[52dvh] divide-y divide-trait overflow-y-auto">
                {requete.data.map((p) => (
                  <li key={p.id_patient}>
                    <button type="button" onClick={() => choisir(p)} className="w-full px-5 py-3.5 transition hover:bg-creux focus-visible:outline-offset-[-2px]">
                      <LignePatient patient={p}><span className="text-xs font-medium text-encre-3 max-sm:hidden">{numeroDossier(p.id_patient)}</span></LignePatient>
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <Vide compact icone={UserRoundSearch} titre={requete.isError ? requete.error.message : 'Aucun dossier trouvé'} action={siVide}>
                {!requete.isError && 'Vérifiez l\'orthographe ou essayez le numéro de téléphone.'}
              </Vide>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

export const PATIENT_VIDE = {
  nom: '', prenoms: '', date_naissance: '', age: '', lieu_naissance: '', sexe: '', profession: '', service_personnel: '', en_cours_scolarisation: false,
  nationalite: 'Ivoirienne', residence_habituelle: '', residence_actuelle: '', statut_conjugal: '', categorie_patient: '', contacts: '',
  protection_sociale: 'NON_ASSURE', num_cmu: '', personne_urgence_nom_contact: '', matricule_ou_carte_etudiant: '', ecole_departement_classe: '',
}
export const depuisPatient = (p) => Object.fromEntries(Object.keys(PATIENT_VIDE).map((c) => [c, p[c] ?? PATIENT_VIDE[c]]))
export const versPatient = (f) => {
  const corps = { ...f, date_naissance: f.date_naissance || null }
  if (f.date_naissance || f.age === '') delete corps.age
  else corps.age = Number(f.age)
  return corps
}

const Section = ({ titre, children }) => (
  <section><h3 className="mb-3 text-sm font-bold text-accent-fort">{titre}</h3><div className="grid gap-4 sm:grid-cols-2">{children}</div></section>
)

/** Champs administratifs. Les constantes (température, poids, tension) restent sur le carnet. */
export function ChampsPatient({ f, changer, remplacer }) {
  const listes = useListes()
  const etudiant = f.categorie_patient === 'Étudiant'
  const personnel = ['Enseignant', 'Personnel administratif et technique'].includes(f.categorie_patient)
  const cmu = ['CMU', 'CMU_AP'].includes(f.protection_sociale)
  const categorie = (v) => remplacer((x) => ({ ...x, categorie_patient: v, en_cours_scolarisation: v === 'Étudiant' || (x.categorie_patient !== 'Étudiant' && x.en_cours_scolarisation) }))
  return (
    <div className="space-y-8">
      <Section titre="Identité">
        <Texte libelle="Nom" requis valeur={f.nom} changer={changer('nom')} maxLength={80} autoComplete="off" />
        <Texte libelle="Prénoms" requis valeur={f.prenoms} changer={changer('prenoms')} maxLength={120} autoComplete="off" />
        <Texte libelle="Date de naissance" type="date" min="1900-01-01" max={aujourdhui()} requis={f.age === '' || f.age == null} valeur={f.date_naissance} changer={changer('date_naissance')} />
        {f.date_naissance ? <Texte libelle="Lieu de naissance" valeur={f.lieu_naissance} changer={changer('lieu_naissance')} />
          : <Texte libelle="Âge, si la date est inconnue" type="number" min={0} max={120} valeur={f.age} changer={changer('age')} />}
        <Choix libelle="Sexe" requis colonnes="grid-cols-2" options={listes.sexes || []} valeur={f.sexe} changer={changer('sexe')} />
        <Texte libelle="Téléphone" type="tel" valeur={f.contacts} changer={changer('contacts')} maxLength={80} autoComplete="off" />
      </Section>
      <Section titre="Situation">
        <Liste libelle="Catégorie" requis valeur={f.categorie_patient} changer={categorie} options={listes.categories} />
        {(etudiant || f.en_cours_scolarisation) && <Texte libelle="Matricule ou carte d'étudiant" valeur={f.matricule_ou_carte_etudiant} changer={changer('matricule_ou_carte_etudiant')} maxLength={40} />}
        {(etudiant || f.en_cours_scolarisation) && <Texte libelle="École, département, classe" valeur={f.ecole_departement_classe} changer={changer('ecole_departement_classe')} maxLength={120} />}
        {!etudiant && <Texte libelle="Profession" valeur={f.profession} changer={changer('profession')} maxLength={100} />}
        {personnel && <Texte libelle="Service de rattachement" valeur={f.service_personnel} changer={changer('service_personnel')} maxLength={100} />}
        {f.categorie_patient && !etudiant && <Case className="self-end" libelle="Actuellement scolarisé(e)" valeur={f.en_cours_scolarisation} changer={changer('en_cours_scolarisation')} />}
      </Section>
      <Section titre="Prise en charge">
        <Liste libelle="Protection sociale" requis vide={null} valeur={f.protection_sociale} changer={changer('protection_sociale')} options={listes.protections} />
        {cmu && <Texte libelle="Numéro CMU" requis valeur={f.num_cmu} changer={changer('num_cmu')} maxLength={40} inputMode="numeric" />}
      </Section>
      <details className="group rounded-carte border border-trait open:pb-5">
        <summary className="flex items-center justify-between rounded-carte px-5 py-4 text-sm font-semibold transition hover:bg-creux">
          Compléter la fiche <span className="text-xs font-medium text-encre-3 group-open:hidden">Résidence, personne à prévenir...</span>
        </summary>
        <div className="grid gap-4 px-5 pt-2 sm:grid-cols-2">
          <Texte className="sm:col-span-2" libelle="Personne à prévenir en cas d'urgence" valeur={f.personne_urgence_nom_contact} changer={changer('personne_urgence_nom_contact')} placeholder="Nom et téléphone" maxLength={150} />
          <Texte libelle="Résidence habituelle" valeur={f.residence_habituelle} changer={changer('residence_habituelle')} />
          <Texte libelle="Résidence actuelle" valeur={f.residence_actuelle} changer={changer('residence_actuelle')} />
          <Texte libelle="Nationalité" valeur={f.nationalite} changer={changer('nationalite')} />
          <Liste libelle="Situation conjugale" vide="Non précisée" valeur={f.statut_conjugal} changer={changer('statut_conjugal')} options={listes.statuts_conjugaux} />
        </div>
      </details>
    </div>
  )
}
