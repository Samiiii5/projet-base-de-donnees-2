/* Lecture du dossier médical : historique et résultats (Corps médical uniquement). */
import { FileClock, Paperclip, Printer } from 'lucide-react'
import { Badge, Bouton, cx, useMessage, Vide } from '../design-system/ui'
import { api, ouvrirBlob } from '../lib/api'
import { jour, jourHeure } from '../lib/format'
import { useImpression } from './Impression'

export function PieceJointe({ examen }) {
  const message = useMessage()
  if (!examen.piece_jointe_url) return null
  return (
    <button type="button" className="mt-1 inline-flex items-center gap-1.5 text-sm font-semibold text-accent hover:underline"
      onClick={() => api.fichier(examen.piece_jointe_url.replace('/api/', '')).then((b) => ouvrirBlob(b), (e) => message(e.message, 'alerte'))}>
      <Paperclip className="size-3.5" aria-hidden /> Voir la pièce jointe
    </button>
  )
}

export function ResultatExamen({ e, children }) {
  return (
    <div className="flex items-start gap-3">
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{e.type_examen}</p>
        {e.date_examen ? (
          <>
            <p className="mt-1 text-sm whitespace-pre-wrap">{e.resultat}</p>
            {e.interpretation && <p className="text-sm text-encre-2">{e.interpretation}</p>}
            <p className="mt-1 text-xs text-encre-3">{jourHeure(e.date_examen)} · {e.lieu_realisation}</p>
            <PieceJointe examen={e} />
          </>
        ) : <p className="text-sm text-encre-2">{e.specialite_labo}</p>}
      </div>
      <Badge point ton={e.date_examen ? 'succes' : 'attente'}>{e.date_examen ? 'Rendu' : 'En attente'}</Badge>
      {children}
    </div>
  )
}

const Ligne = ({ titre, children }) => (children ? <div><dt className="text-xs font-semibold text-encre-3">{titre}</dt><dd className="text-sm whitespace-pre-wrap">{children}</dd></div> : null)

export function Episode({ e, ouvert }) {
  const { reimprimer } = useImpression()
  const message = useMessage()
  const c = e.consultation
  return (
    <details open={ouvert} className="group">
      <summary className="flex items-center gap-3 rounded-champ px-3 py-3 transition hover:bg-creux">
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-semibold">{c?.diagnostic_retenu || e.visite.motif || e.visite.type_libelle}</span>
          <span className="block text-xs text-encre-3">{jour(e.visite.date_heure_arrivee)} · {e.visite.orientation_libelle} · {e.visite.centre}</span>
        </span>
      </summary>
      <dl className="space-y-3 border-l-2 border-accent-trait py-2 pr-2 pl-4 ml-3 mb-3">
        <Ligne titre="Motif">{e.visite.motif}</Ligne>
        <Ligne titre="Symptômes">{c?.symptomes}</Ligne>
        <Ligne titre="Examen physique">{c?.examen_physique}</Ligne>
        <Ligne titre="Diagnostic">{[c?.diagnostic_retenu, c?.autres_pathologies].filter(Boolean).join(' · ')}</Ligne>
        <Ligne titre="Actes réalisés">{c?.actes_realises}</Ligne>
        {e.prescriptions.length > 0 && <Ligne titre="Conduite à tenir">{e.prescriptions.map((p) => `${p.medicament} ${p.forme_dosage} : ${p.posologie}, ${p.duree}`).join('\n')}</Ligne>}
        {e.examens.map((x) => <ResultatExamen key={x.id_examen} e={x} />)}
        <Ligne titre="Praticien">{c?.praticien}</Ligne>
        {e.documents.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {e.documents.map((d) => <Bouton key={d.id_document} variante="secondaire" taille="petit" icone={Printer} onClick={() => reimprimer(d.fichier_url).catch((x) => message(x.message, 'alerte'))}>{d.type_libelle}</Bouton>)}
          </div>
        )}
      </dl>
    </details>
  )
}

export function Historique({ episodes, className }) {
  if (!episodes.length) return <Vide compact icone={FileClock} titre="Première visite connue" />
  return <div className={cx('divide-y divide-trait', className)}>{episodes.map((e) => <Episode key={e.visite.id_visite} e={e} />)}</div>
}
