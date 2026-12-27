import { useQuery } from '@tanstack/react-query'
import { CalendarOff, CircleCheck, FileText, FlaskConical, FolderSearch, History, ListOrdered, Printer, Save, Stethoscope, Trash2 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Navigate, Route, Routes, useNavigate, useParams } from 'react-router-dom'
import { Cadre, Contenu, TitrePage } from '../composants/Cadre'
import { Historique, ResultatExamen } from '../composants/Dossier'
import { useImpression } from '../composants/Impression'
import { Initiales, LignePatient, RecherchePatient } from '../composants/Patient'
import { Badge, BadgeStatut, Bouton, BoutonIcone, Carte, Choix, ChoixRecherche, Erreur, Fenetre, Liste, Menu, MenuLigne, Onglets, Resultat, SqueletteListe, Texte, useMessage, Vide } from '../design-system/ui'
import { api } from '../lib/api'
import { attente, aujourdhui, heure, identite, nomPatient, numeroDossier } from '../lib/format'
import { useEnvoi, useFormulaire, useRafraichir } from '../lib/outils'
import { RYTHME, useFile, useListes, useSession } from '../lib/session'

const CHAMPS = ['symptomes', 'antecedents_medicaux', 'antecedents_chirurgicaux_gyneco', 'modes_de_vie', 'examen_physique', 'diagnostic_retenu', 'autres_pathologies', 'actes_realises', 'conseils_hygieno_dietetiques']
const estValidee = (d) => !!d.consultation?.diagnostic_retenu

/* --- File d'attente ------------------------------------------------------ */

function File({ requete, ouvrir }) {
  const [filtre, setFiltre] = useState(null)
  const specialite = requete.data?.ma_specialite
  const actif = filtre ?? (specialite ? 'mienne' : 'tous')
  const toutes = requete.data?.file || []
  const miennes = toutes.filter((v) => v.service_orientation === specialite)
  const visites = actif === 'mienne' ? miennes : toutes
  return (
    <Contenu className="max-w-4xl!">
      <TitrePage titre="Patients à voir" sousTitre="La liste se met à jour toute seule.">
        {specialite && <Onglets libelle="Filtre" actif={actif} changer={setFiltre} onglets={[{ cle: 'mienne', libelle: 'Ma spécialité', nombre: miennes.length }, { cle: 'tous', libelle: 'Tous', nombre: toutes.length }]} />}
      </TitrePage>
      <Carte className="overflow-hidden">
        <Resultat requete={requete}>
          {() => visites.length ? (
            <ul className="divide-y divide-trait">
              {[...visites].sort((a, b) => (b.statut_visite === 'RESULTATS_PRETS') - (a.statut_visite === 'RESULTATS_PRETS')).map((v) => (
                <li key={v.id_visite}>
                  <button type="button" onClick={() => ouvrir(v.id_visite)} className="w-full px-5 py-4 transition hover:bg-creux focus-visible:outline-offset-[-2px]">
                    <LignePatient patient={v.patient} detail={`${v.motif || v.type_libelle} · ${identite(v.patient)}`}>
                      {v.mode_entree === 'Urgence' && <Badge ton="alerte">Urgence</Badge>}
                      <div className="flex flex-col items-end gap-1"><BadgeStatut visite={v} /><span className="text-xs text-encre-3 max-sm:hidden">{v.orientation_libelle} · {attente(v.date_heure_arrivee)}</span></div>
                    </LignePatient>
                  </button>
                </li>
              ))}
            </ul>
          ) : <Vide icone={Stethoscope} titre="Aucun patient en attente">Les patients orientés par l'accueil apparaîtront ici.</Vide>}
        </Resultat>
      </Carte>
    </Contenu>
  )
}

/* --- Impression ---------------------------------------------------------- */

export function BilletAbsence({ visite, ouvert, fermer }) {
  const [f, changer] = useFormulaire({ date_debut: aujourdhui(), date_fin: aujourdhui() })
  const { imprimer } = useImpression()
  const { charge, erreur, envoyer } = useEnvoi()
  return (
    <Fenetre ouvert={ouvert} fermer={fermer} taille="petit" titre="Billet d'absence" sousTitre="Le diagnostic n'y figure pas."
      pied={<Bouton type="submit" form="billet" icone={Printer} charge={charge}>Imprimer</Bouton>}>
      <form id="billet" className="grid grid-cols-2 gap-4 px-6 py-5" onSubmit={async (e) => {
        e.preventDefault()
        if (await envoyer(() => imprimer({ id_visite: visite, type_document: 'BILLET_ABSENCE', ...f }))) fermer()
      }}>
        <Texte libelle="Premier jour" type="date" requis valeur={f.date_debut} changer={changer('date_debut')} />
        <Texte libelle="Dernier jour inclus" type="date" requis min={f.date_debut} valeur={f.date_fin} changer={changer('date_fin')} />
        <Erreur erreur={erreur} className="col-span-2" />
      </form>
    </Fenetre>
  )
}

function Imprimer({ d, examens }) {
  const { imprimer } = useImpression()
  const { charge, envoyer, erreur } = useEnvoi()
  const [billet, setBillet] = useState(false)
  const lancer = (type_document) => envoyer(() => imprimer({ id_visite: d.visite.id_visite, type_document }))
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Bouton variante="secondaire" taille="petit" icone={FileText} disabled={charge} onClick={() => lancer('FICHE_VISITE')}>Fiche de visite</Bouton>
      {examens.some((e) => e.date_examen) && <Bouton variante="secondaire" taille="petit" icone={FlaskConical} disabled={charge} onClick={() => lancer('RESULTATS')}>Résultats d'examens</Bouton>}
      {d.patient.en_cours_scolarisation && <Bouton variante="secondaire" taille="petit" icone={CalendarOff} onClick={() => setBillet(true)}>Billet d'absence</Bouton>}
      <BilletAbsence visite={d.visite.id_visite} ouvert={billet} fermer={() => setBillet(false)} />
      <Erreur erreur={erreur} />
    </div>
  )
}

/* --- Consultation -------------------------------------------------------- */

const Bloc = ({ titre, aide, children }) => (
  <Carte as="section" className="p-5 sm:p-6"><h2 className="font-bold">{titre}</h2>{aide && <p className="text-sm text-encre-2">{aide}</p>}<div className="mt-4 space-y-4">{children}</div></Carte>
)

function Examens({ visite, examens, bloque }) {
  const listes = useListes()
  const rafraichir = useRafraichir()
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const options = useMemo(() => (listes.types_examens || []).map((t) => ({ cle: `${t.specialite}-${t.type}`, libelle: t.type, detail: t.specialite, ...t })), [listes.types_examens])
  const demander = (o) => envoyer(async () => {
    if (examens.some((e) => e.type_examen === o.type && !e.date_examen)) throw new Error('Cet examen est déjà demandé.')
    await api.post(`medecin/visites/${visite}/examens/`, { examens: [{ specialite_labo: o.specialite, type_examen: o.type }] })
    message(`${o.type} : demande envoyée au laboratoire`)
    await rafraichir('examens-visite', 'file-medecin')
  })
  const retirer = (id) => envoyer(async () => { await api.supprimer(`medecin/examens/${id}/`); await rafraichir('examens-visite', 'file-medecin') })
  return (
    <Bloc titre="Examens de laboratoire" aide="La demande part dès que vous choisissez l'examen.">
      {!bloque && <ChoixRecherche libelle="Demander un examen" invite="Ex. TDR paludisme, glycémie..." options={options} choisir={demander} />}
      <Erreur erreur={erreur} />
      {examens.length > 0 && (
        <ul className="divide-y divide-trait rounded-champ border border-trait">
          {examens.map((e) => (
            <li key={e.id_examen} className="px-4 py-3">
              <ResultatExamen e={e}>{!e.date_examen && !bloque && <BoutonIcone icone={Trash2} libelle="Retirer la demande" disabled={charge} onClick={() => retirer(e.id_examen)} className="-my-1.5" />}</ResultatExamen>
            </li>
          ))}
        </ul>
      )}
    </Bloc>
  )
}

function ConduiteATenir({ lignes, setLignes, bloque }) {
  const listes = useListes()
  const options = useMemo(() => (listes.medicaments || []).map((m) => ({ cle: m.id_medicament, libelle: m.nom_medicament, detail: m.forme_dosage })), [listes.medicaments])
  const modifier = (id, champ) => (v) => setLignes((l) => l.map((x) => (x.id_medicament === id ? { ...x, [champ]: v } : x)))
  return (
    <Bloc titre="Conduite à tenir" aide="Transmise à la pharmacie dès la validation.">
      {!bloque && <ChoixRecherche libelle="Ajouter un médicament" invite="Nom du médicament" options={options.filter((o) => !lignes.some((l) => l.id_medicament === o.cle))}
        choisir={(o) => setLignes((l) => [...l, { id_medicament: o.cle, nom: `${o.libelle} ${o.detail}`, posologie: '', voie_administration: 'Orale', duree: '', quantite_prescrite: '' }])} />}
      {lignes.map((l) => {
        const fige = bloque || !!l.date_delivrance
        return (
          <div key={l.id_medicament} className="rounded-champ border border-trait p-4">
            <div className="mb-3 flex items-center justify-between gap-2">
              <p className="font-semibold">{l.nom}</p>
              {l.date_delivrance ? <Badge ton="succes">Déjà délivré</Badge> : !bloque && <BoutonIcone icone={Trash2} libelle={`Retirer ${l.nom}`} className="-my-2" onClick={() => setLignes((x) => x.filter((y) => y !== l))} />}
            </div>
            <fieldset disabled={fige} className="grid gap-3 sm:grid-cols-[2fr_1fr_1fr_6rem]">
              <Texte libelle="Posologie" requis valeur={l.posologie} changer={modifier(l.id_medicament, 'posologie')} placeholder="1 comprimé matin et soir" maxLength={200} />
              <Liste libelle="Voie" vide={null} valeur={l.voie_administration} changer={modifier(l.id_medicament, 'voie_administration')} options={listes.voies} />
              <Texte libelle="Durée" valeur={l.duree} changer={modifier(l.id_medicament, 'duree')} placeholder="5 jours" maxLength={60} />
              <Texte libelle="Quantité" requis type="number" min={1} max={10000} valeur={l.quantite_prescrite} changer={modifier(l.id_medicament, 'quantite_prescrite')} />
            </fieldset>
          </div>
        )
      })}
    </Bloc>
  )
}

function Formulaire({ d, examens, retour }) {
  const { session } = useSession()
  const listes = useListes()
  const message = useMessage()
  const rafraichir = useRafraichir()
  const { visite, patient } = d
  const validee = estValidee(d)
  const auteur = !validee || d.consultation.id_praticien === session.agent.id
  const [edition, setEdition] = useState(!validee)
  const bloque = !edition
  const soins = visite.type_visite === 'SOINS'
  const precedente = d.historique.find((h) => h.consultation)?.consultation
  const [f, changer] = useFormulaire(() => ({
    ...Object.fromEntries(CHAMPS.map((c) => [c, d.consultation?.[c] ?? ''])),
    // Les antécédents déjà connus sont repris, le praticien n'a qu'à les compléter.
    ...(!d.consultation && precedente && { antecedents_medicaux: precedente.antecedents_medicaux, antecedents_chirurgicaux_gyneco: precedente.antecedents_chirurgicaux_gyneco }),
    recherche_tuberculose: d.consultation?.recherche_tuberculose || 'Non recherchée',
    grossesse: visite.grossesse === null ? '' : visite.grossesse ? 'oui' : 'non',
    date_dernieres_regles: visite.date_dernieres_regles || '',
    groupe_sanguin_rhesus: patient.groupe_sanguin_rhesus, electrophorese_hb: patient.electrophorese_hb,
  }))
  const [lignes, setLignes] = useState(() => d.prescriptions.map((p) => ({ ...p, nom: `${p.medicament} ${p.forme_dosage}` })))
  const { charge, erreur, envoyer } = useEnvoi()
  const femme = patient.sexe === 'F' && patient.age >= 10 && patient.age <= 55

  const corps = () => ({
    ...f, grossesse: f.grossesse === '' ? null : f.grossesse === 'oui', date_dernieres_regles: f.date_dernieres_regles || null,
    prescriptions: lignes.map(({ id_medicament, posologie, voie_administration, duree, quantite_prescrite }) => ({ id_medicament, posologie, voie_administration, duree, quantite_prescrite: Number(quantite_prescrite) })),
  })
  const url = `medecin/visites/${visite.id_visite}/consultation/`
  const brouillon = async () => {
    if (lignes.length) return message('Validez la consultation pour transmettre la prescription, ou retirez les médicaments.', 'alerte')
    if (!await envoyer(() => api.put(url, corps()))) return
    message('Saisie enregistrée, le patient reste dans votre file')
    rafraichir('file-medecin', 'dossier')
    retour()
  }
  const valider = async (e) => {
    e.preventDefault()
    if (!await envoyer(() => api.post(url, corps()))) return
    message(lignes.length ? 'Consultation validée, ordonnance transmise à la pharmacie' : 'Consultation validée')
    window.scrollTo({ top: 0, behavior: 'smooth' })
    rafraichir('file-medecin')
    await rafraichir('dossier')
    setEdition(false)
  }

  return (
    <div className="space-y-5">
      {/* Hors du formulaire : la fenêtre du billet d'absence contient le sien. */}
      {bloque && (
        <Carte className="apparition flex flex-wrap items-center gap-4 border-accent-trait bg-accent-doux/50 p-5">
          <CircleCheck className="size-7 text-accent" aria-hidden />
          <div className="flex-1"><p className="font-bold">Consultation validée</p><p className="text-sm text-encre-2">Par {d.consultation?.praticien || session.agent.nom_complet}</p></div>
          {auteur && <Bouton variante="discret" taille="petit" onClick={() => setEdition(true)}>Corriger</Bouton>}
          <div className="w-full"><Imprimer d={d} examens={examens} /></div>
        </Carte>
      )}
      <form onSubmit={valider} className="space-y-5">
        <fieldset disabled={bloque} className="min-w-0 space-y-5">
          <Bloc titre="Interrogatoire">
            {!soins && <Texte libelle="Symptômes" lignes={3} valeur={f.symptomes} changer={changer('symptomes')} />}
            <Texte libelle="Antécédents médicaux" lignes={2} valeur={f.antecedents_medicaux} changer={changer('antecedents_medicaux')} />
            {femme && (
              <div className="grid gap-4 sm:grid-cols-2">
                <Choix libelle="Grossesse en cours" options={[{ valeur: 'oui', libelle: 'Oui' }, { valeur: 'non', libelle: 'Non' }, { valeur: '', libelle: 'Ne sait pas' }]} colonnes="grid-cols-[auto_auto_1fr]" valeur={f.grossesse} changer={changer('grossesse')} />
                <Texte libelle="Date des dernières règles" type="date" max={aujourdhui()} valeur={f.date_dernieres_regles} changer={changer('date_dernieres_regles')} />
              </div>
            )}
            <details>
              <summary className="w-fit text-sm font-semibold text-accent-fort hover:underline">Autres informations</summary>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <Texte libelle="Antécédents chirurgicaux et gynécologiques" lignes={2} valeur={f.antecedents_chirurgicaux_gyneco} changer={changer('antecedents_chirurgicaux_gyneco')} />
                <Texte libelle="Mode de vie" lignes={2} valeur={f.modes_de_vie} changer={changer('modes_de_vie')} placeholder="Tabac, alcool, sport..." />
                <Liste libelle="Recherche de tuberculose" vide={null} valeur={f.recherche_tuberculose} changer={changer('recherche_tuberculose')} options={listes.tuberculose} />
                <Liste libelle="Groupe sanguin" vide="Inconnu" valeur={f.groupe_sanguin_rhesus} changer={changer('groupe_sanguin_rhesus')} options={listes.groupes_sanguins} />
                <Texte libelle="Électrophorèse de l'hémoglobine" valeur={f.electrophorese_hb} changer={changer('electrophorese_hb')} maxLength={20} placeholder="AA, AS, SS..." />
              </div>
            </details>
          </Bloc>
          {!soins && <Bloc titre="Examen physique"><Texte libelle="Constatations" lignes={3} valeur={f.examen_physique} changer={changer('examen_physique')} /></Bloc>}
        </fieldset>
        <Examens visite={visite.id_visite} examens={examens} bloque={bloque} />
        <fieldset disabled={bloque} className="min-w-0 space-y-5">
          <Bloc titre={soins ? 'Soins réalisés' : 'Conclusion'}>
            {!soins && <div className="grid gap-4 sm:grid-cols-2">
              <Texte libelle="Diagnostic retenu" requis valeur={f.diagnostic_retenu} changer={changer('diagnostic_retenu')} maxLength={255} />
              <Texte libelle="Autres pathologies" valeur={f.autres_pathologies} changer={changer('autres_pathologies')} maxLength={255} />
            </div>}
            <Texte libelle="Actes réalisés" requis={soins} lignes={2} valeur={f.actes_realises} changer={changer('actes_realises')} />
          </Bloc>
        </fieldset>
        <ConduiteATenir lignes={lignes} setLignes={setLignes} bloque={bloque} />
        <fieldset disabled={bloque} className="min-w-0 space-y-5">
          <Bloc titre="Conseils au patient"><Texte libelle="Hygiène de vie et alimentation" lignes={2} valeur={f.conseils_hygieno_dietetiques} changer={changer('conseils_hygieno_dietetiques')} /></Bloc>
        </fieldset>
        <Erreur erreur={erreur} />
        {!bloque && (
          <div className="sticky bottom-3 z-20 flex flex-wrap justify-end gap-3 rounded-carte border border-trait bg-carte/95 p-3 shadow-flottant backdrop-blur sm:pr-44">
            {!validee && <Bouton variante="secondaire" icone={Save} disabled={charge} onClick={brouillon}>Enregistrer et continuer plus tard</Bouton>}
            <Bouton type="submit" icone={CircleCheck} charge={charge}>Valider la consultation</Bouton>
          </div>
        )}
      </form>
    </div>
  )
}

function Consultation() {
  const { id } = useParams()
  const naviguer = useNavigate()
  const requete = useQuery({ queryKey: ['dossier', id], queryFn: () => api.get(`medecin/visites/${id}/`), staleTime: Infinity, gcTime: 0 })
  const examens = useQuery({ queryKey: ['examens-visite', id], queryFn: () => api.get(`medecin/visites/${id}/examens/`), refetchInterval: RYTHME })
  const retour = () => naviguer('/medecin')
  return (
    <Contenu>
      <Resultat requete={requete} squelette={<Carte><SqueletteListe lignes={6} /></Carte>}>
        {(d) => (
          <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
            <div>
              <div className="mb-5 flex flex-wrap items-center gap-4">
                <Initiales patient={d.patient} className="size-14 text-lg" />
                <div className="min-w-0 flex-1">
                  <h1 className="text-2xl font-bold tracking-tight">{nomPatient(d.patient)}</h1>
                  <p className="text-encre-2">{identite(d.patient)} · {numeroDossier(d.patient.id_patient)}</p>
                </div>
                <Bouton variante="secondaire" icone={ListOrdered} onClick={retour}>Revenir à la file</Bouton>
              </div>
              <Formulaire key={d.visite.id_visite} d={d} examens={examens.data || d.examens} retour={retour} />
            </div>
            <aside className="space-y-5 lg:sticky lg:top-22 lg:max-h-[calc(100dvh-7rem)] lg:overflow-y-auto" aria-label="Contexte du patient">
              <Carte className="p-5 text-sm">
                <div className="mb-3 flex flex-wrap gap-2"><Badge ton="accent">{d.visite.type_libelle}</Badge>{d.visite.mode_entree !== 'Venu de lui-même' && <Badge ton={d.visite.mode_entree === 'Urgence' ? 'alerte' : 'neutre'}>{d.visite.mode_entree}</Badge>}</div>
                <p className="text-xs font-semibold text-encre-3">Motif</p>
                <p className="mb-3 font-semibold">{d.visite.motif || 'Non précisé'}</p>
                <p className="text-encre-2">Arrivé(e) à {heure(d.visite.date_heure_arrivee)}, n° {d.visite.numero_ordre}</p>
                {d.patient.ecole_departement_classe && <p className="text-encre-2">{d.patient.ecole_departement_classe}</p>}
                {(d.patient.groupe_sanguin_rhesus || d.patient.electrophorese_hb) && <p className="mt-2 font-semibold">{[d.patient.groupe_sanguin_rhesus && `Groupe ${d.patient.groupe_sanguin_rhesus}`, d.patient.electrophorese_hb && `Hb ${d.patient.electrophorese_hb}`].filter(Boolean).join(' · ')}</p>}
              </Carte>
              <Carte className="p-3"><h2 className="px-3 pt-2 pb-1 font-bold">Historique</h2><Historique episodes={d.historique} /></Carte>
            </aside>
          </div>
        )}
      </Resultat>
    </Contenu>
  )
}

/* --- Dossiers et poste --------------------------------------------------- */

function DossierComplet({ patient, fermer }) {
  const requete = useQuery({ queryKey: ['dossier-patient', patient?.id_patient], queryFn: () => api.get(`medecin/patients/${patient.id_patient}/`), enabled: !!patient, gcTime: 0 })
  const [dernier, setDernier] = useState(patient)
  if (patient && patient !== dernier) setDernier(patient)
  return (
    <Fenetre ouvert={!!patient} fermer={fermer} tiroir titre={dernier ? nomPatient(dernier) : ''} sousTitre={dernier && identite(dernier)}>
      <Resultat requete={requete}>{(d) => <Historique episodes={d.historique} className="px-4 py-3" />}</Resultat>
    </Fenetre>
  )
}

export default function Medecin() {
  const naviguer = useNavigate()
  const file = useFile('file-medecin', 'medecin/file/')
  const [fenetre, setFenetre] = useState(null)
  const [patient, setPatient] = useState(null)
  const ouvrir = (id) => { setFenetre(null); naviguer(`/medecin/visite/${id}`) }
  const vues = file.data?.vues_aujourdhui || []
  return (
    <Cadre menus={
      <Menu libelle="Dossiers" icone={FolderSearch}>
        <MenuLigne icone={FolderSearch} aide="Historique complet d'un patient" onClick={() => setFenetre('recherche')}>Rechercher un dossier</MenuLigne>
        <MenuLigne icone={History} badge={vues.length} aide="Corriger ou réimprimer" onClick={() => setFenetre('vues')}>Mes patients du jour</MenuLigne>
      </Menu>
    }>
      <Routes>
        <Route index element={<File requete={file} ouvrir={ouvrir} />} />
        <Route path="visite/:id" element={<Consultation />} />
        <Route path="*" element={<Navigate to="/medecin" replace />} />
      </Routes>
      <Fenetre ouvert={fenetre === 'recherche'} fermer={() => setFenetre(null)} titre="Rechercher un dossier">
        <div className="min-h-72 px-6 py-5"><RecherchePatient chemin="medecin/patients/" choisir={(p) => { setFenetre(null); setPatient(p) }} /></div>
      </Fenetre>
      <DossierComplet patient={patient} fermer={() => setPatient(null)} />
      <Fenetre ouvert={fenetre === 'vues'} fermer={() => setFenetre(null)} tiroir titre="Mes patients du jour">
        {vues.length ? (
          <ul className="divide-y divide-trait">
            {vues.map((v) => <li key={v.id_visite}><button type="button" className="w-full px-6 py-3.5 transition hover:bg-creux" onClick={() => ouvrir(v.id_visite)}><LignePatient patient={v.patient} detail={`${heure(v.date_heure_arrivee)} · ${v.motif}`}><BadgeStatut visite={v} /></LignePatient></button></li>)}
          </ul>
        ) : <Vide icone={History} titre="Aucune consultation validée aujourd'hui" />}
      </Fenetre>
    </Cadre>
  )
}
