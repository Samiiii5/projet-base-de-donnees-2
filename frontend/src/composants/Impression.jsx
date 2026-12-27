/* Impression sélective : on compose une feuille A4 à part, puis on n'imprime qu'elle. */
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { api } from '../lib/api'
import { agePatient, francs, jour, jourHeure, jourLong, nomPatient, numeroDossier } from '../lib/format'

const Contexte = createContext(null)
/** imprimer({ id_visite, type_document, date_debut, date_fin }) enregistre puis imprime ; reimprimer(url) ; imprimerRecu(visite). */
export const useImpression = () => useContext(Contexte)

function Entete({ centre }) {
  return (
    <header>
      <div><p><b>INSTITUT NATIONAL POLYTECHNIQUE</b></p><p><b>Félix HOUPHOUËT-BOIGNY</b></p><p>{centre.nom}</p><p>{centre.adresse}</p></div>
      <div style={{ textAlign: 'right' }}><p>Centres de Santé</p><p>Imprimé le {jour(new Date())}</p></div>
    </header>
  )
}

function Identite({ patient, visite }) {
  return (
    <div className="identite">
      <div><b>Patient :</b> {nomPatient(patient)}</div><div><b>Dossier :</b> {numeroDossier(patient.id_patient)}</div>
      <div><b>Âge et sexe :</b> {agePatient(patient)}, {patient.sexe === 'F' ? 'féminin' : 'masculin'}</div><div><b>Visite :</b> n° {visite.numero_ordre} du {jour(visite.date)}</div>
      {patient.matricule_ou_carte_etudiant && <div><b>Matricule :</b> {patient.matricule_ou_carte_etudiant}</div>}
      {patient.ecole && <div><b>École :</b> {patient.ecole}</div>}
    </div>
  )
}

const Bloc = ({ titre, children }) => (children ? <><h2>{titre}</h2><p className="libre">{children}</p></> : null)

function FicheVisite({ c }) {
  const k = c.consultation
  return (
    <>
      <h1>Fiche de visite</h1>
      <Identite {...c} />
      <Bloc titre="Type de visite et motif">{[c.visite.type, c.visite.motif].filter(Boolean).join(' : ')}</Bloc>
      <Bloc titre="Symptômes">{k.symptomes}</Bloc>
      <Bloc titre="Antécédents">{[k.antecedents_medicaux, k.antecedents_chirurgicaux_gyneco].filter(Boolean).join('\n')}</Bloc>
      <Bloc titre="Examen physique">{k.examen_physique}</Bloc>
      <Bloc titre="Diagnostic retenu">{[k.diagnostic_retenu, k.autres_pathologies].filter(Boolean).join('\n')}</Bloc>
      <Bloc titre="Actes réalisés">{k.actes_realises}</Bloc>
      {c.prescriptions.length > 0 && <>
        <h2>Conduite à tenir</h2>
        <table>
          <thead><tr><th>Médicament</th><th>Posologie</th><th>Voie</th><th>Durée</th><th>Quantité</th></tr></thead>
          <tbody>{c.prescriptions.map((p) => <tr key={p.id_medicament}><td>{p.medicament} {p.forme_dosage}</td><td>{p.posologie}</td><td>{p.voie_administration}</td><td>{p.duree}</td><td>{p.quantite_prescrite}</td></tr>)}</tbody>
        </table>
      </>}
      <Bloc titre="Conseils">{k.conseils_hygieno_dietetiques}</Bloc>
      <Signature titre="Le praticien" nom={c.praticien} />
    </>
  )
}

function Resultats({ c }) {
  return (
    <>
      <h1>Résultats d'examens</h1>
      <Identite {...c} />
      <table style={{ marginTop: '6mm' }}>
        <thead><tr><th>Examen</th><th>Résultat</th><th>Interprétation</th><th>Réalisé</th></tr></thead>
        <tbody>{c.examens.map((e) => <tr key={e.id_examen}><td>{e.type_examen}<br /><small>{e.specialite_labo}</small></td><td style={{ whiteSpace: 'pre-wrap' }}>{e.resultat}</td><td>{e.interpretation}</td><td>{jourHeure(e.date_examen)}<br /><small>{e.lieu_realisation}</small></td></tr>)}</tbody>
      </table>
      <Signature titre="Le laboratoire" nom={[...new Set(c.examens.map((e) => e.agent_labo))].filter(Boolean).join(', ')} />
    </>
  )
}

function BilletAbsence({ c }) {
  const { date_debut: debut, date_fin: fin } = c.document
  const jours = Math.round((new Date(fin) - new Date(debut)) / 86400000) + 1
  const f = c.patient.sexe === 'F'
  return (
    <>
      <h1>Billet d'absence</h1>
      <div className="corps">
        <p>Je soussigné(e), <b>{c.praticien}</b>, certifie avoir reçu ce jour en consultation :</p>
        <p><b>{nomPatient(c.patient)}</b>, {agePatient(c.patient)}{c.patient.matricule_ou_carte_etudiant && <>, matricule <b>{c.patient.matricule_ou_carte_etudiant}</b></>}{c.patient.ecole && <>, {c.patient.ecole}</>}.</p>
        <p>Son état de santé justifie une absence de <b>{jours} {jours > 1 ? 'jours' : 'jour'}</b>, du <b>{jourLong(debut)}</b> au <b>{jourLong(fin)}</b> inclus.</p>
        <p>Ce billet est remis à {f ? "l'intéressée" : "l'intéressé"} pour servir et valoir ce que de droit.</p>
      </div>
      <Signature titre={`Fait le ${jourLong(c.document.date_generation)}`} nom={c.praticien} />
    </>
  )
}

function Recu({ c }) {
  const total = (cle) => c.prestations.reduce((s, p) => s + p[cle], 0)
  return (
    <>
      <h1>Reçu de caisse</h1>
      <Identite patient={c.patient} visite={{ numero_ordre: c.numero_ordre, date: c.date_heure_arrivee }} />
      <table style={{ marginTop: '6mm' }}>
        <thead><tr><th>Prestation</th><th>Montant</th><th>Pris en charge</th><th>Payé</th><th>Reste</th></tr></thead>
        <tbody>
          {c.prestations.map((p) => <tr key={p.id_prestation}><td>{p.nature_prestation}</td><td>{francs(p.cout_unitaire)}</td><td>{francs(p.part_structure)} ({p.mode_libelle})</td><td>{francs(p.montant_recu)}</td><td>{francs(p.reste_a_payer)}</td></tr>)}
          <tr><th>Total</th><th>{francs(total('cout_unitaire'))}</th><th>{francs(total('part_structure'))}</th><th>{francs(total('montant_recu'))}</th><th>{francs(total('reste_a_payer'))}</th></tr>
        </tbody>
      </table>
      <Signature titre="La caisse" />
    </>
  )
}

const Signature = ({ titre, nom }) => <div className="signature"><p>{titre}</p><div /><p><b>{nom}</b></p></div>
const MODELES = { FICHE_VISITE: FicheVisite, RESULTATS: Resultats, BILLET_ABSENCE: BilletAbsence, RECU: Recu }

export function FournisseurImpression({ children }) {
  const [feuille, setFeuille] = useState(null)
  const imprimer = useCallback(async (demande) => {
    const contenu = await api.post('documents/', demande)
    setFeuille({ type: contenu.document.type_document, contenu })
    return contenu
  }, [])
  const reimprimer = useCallback(async (url) => {
    const contenu = await api.get(url.replace(/^\/api\//, ''))
    setFeuille({ type: contenu.document.type_document, contenu })
  }, [])
  const imprimerRecu = useCallback((visite) => setFeuille({
    type: 'RECU', contenu: { ...visite, centre: { nom: visite.centre }, prestations: visite.prestations.filter((p) => p.date_facturation) },
  }), [])

  useEffect(() => {
    if (!feuille) return
    const vider = () => setFeuille(null) // aucune donnée patient ne reste dans la page
    window.addEventListener('afterprint', vider)
    const attente = setTimeout(() => window.print(), 60)
    return () => { clearTimeout(attente); window.removeEventListener('afterprint', vider) }
  }, [feuille])

  const Modele = feuille && MODELES[feuille.type]
  return (
    <Contexte.Provider value={{ imprimer, reimprimer, imprimerRecu }}>
      {children}
      {feuille && createPortal(
        <article className="feuille">
          <Entete centre={feuille.contenu.centre} />
          <Modele c={feuille.contenu} />
          <footer>Document {feuille.contenu.document ? `n° ${feuille.contenu.document.id_document}` : ''} édité par les Centres de Santé de l'INP-HB. Confidentiel.</footer>
        </article>,
        document.getElementById('impression'),
      )}
    </Contexte.Provider>
  )
}
