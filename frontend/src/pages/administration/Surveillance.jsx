import { useQuery } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, DatabaseBackup, LogOut, ScrollText } from 'lucide-react'
import { TitrePage } from '../../composants/Cadre'
import { Badge, Bouton, BoutonIcone, Carte, Erreur, Liste, Resultat, Tableau, Texte, useMessage, Vide } from '../../design-system/ui'
import { api } from '../../lib/api'
import { attente, aujourdhui, jourHeure, nombre } from '../../lib/format'
import { useDiffere, useEnvoi, useFormulaire, useRafraichir } from '../../lib/outils'

const TONS = { CREATION: 'succes', MODIFICATION: 'info', SUPPRESSION: 'alerte', FUSION: 'violet', SIGNALEMENT: 'attente', SUIVI_SIGNALEMENT: 'attente', ECHEC_CONNEXION: 'alerte' }
const affichable = (v) => (v === true ? 'oui' : v === false ? 'non' : v === null || v === '' ? 'vide' : Array.isArray(v) ? v.join(', ') : typeof v === 'object' ? `${affichable(v.avant)} → ${affichable(v.apres)}` : String(v))
const mots = (c) => c.replaceAll('_', ' ')
// Un numéro de session est long et sans intérêt pour le lecteur.
const objet = (o) => { const [table, id] = o.split(':'); return `${mots(table).toLowerCase()}${id ? ` ${table === 'SESSION' ? id.slice(0, 6) : id}` : ''}` }

export function Journal() {
  const [f, changer, setF] = useFormulaire({ operation: '', q: '', du: '', au: '', page: 1 })
  const q = useDiffere(f.q)
  const filtres = { ...f, q }
  const requete = useQuery({ queryKey: ['journal', filtres], queryFn: () => api.get('administration/journal/', filtres), placeholderData: (p) => p })
  const filtrer = (c) => (v) => setF((x) => ({ ...x, [c]: v, page: 1 }))
  const d = requete.data
  return (
    <>
      <TitrePage titre="Journal d'audit" sousTitre="Chaque opération est enregistrée et ne peut être ni modifiée ni effacée." />
      <Carte className="overflow-hidden">
        <div className="grid gap-4 border-b border-trait p-5 sm:grid-cols-2 lg:grid-cols-4">
          <Texte libelle="Agent ou objet" type="search" valeur={f.q} changer={filtrer('q')} />
          <Liste libelle="Opération" vide="Toutes" valeur={f.operation} changer={filtrer('operation')} options={d?.operations} />
          <Texte libelle="Du" type="date" max={aujourdhui()} valeur={f.du} changer={filtrer('du')} />
          <Texte libelle="Au" type="date" max={aujourdhui()} valeur={f.au} changer={filtrer('au')} />
        </div>
        <Resultat requete={requete}>
          {({ lignes, total, page, pages }) => lignes.length ? (
            <>
              <Tableau colonnes={['Date', 'Agent', 'Opération', 'Objet', 'Détails']}>
                {lignes.map((l) => (
                  <tr key={l.id} className="align-top">
                    <td className="whitespace-nowrap">{jourHeure(l.date)}</td><td><b className="font-semibold">{l.agent}</b><span className="block text-xs text-encre-3">{l.service}</span></td>
                    <td><Badge ton={TONS[l.operation]}>{l.operation_libelle}</Badge></td><td className="whitespace-nowrap">{objet(l.objet)}</td>
                    <td className="max-w-sm text-xs break-words text-encre-2">{Object.entries(l.details).filter(([c]) => !['id_centre', 'destinataire'].includes(c)).map(([c, v]) => <span key={c} className="block">{mots(c)} : {affichable(v)}</span>)}</td>
                  </tr>
                ))}
              </Tableau>
              <div className="flex items-center justify-between border-t border-trait px-5 py-3 text-sm text-encre-2">
                <span>{nombre(total)} opérations</span>
                <span className="flex items-center gap-2"><BoutonIcone icone={ChevronLeft} libelle="Page précédente" disabled={page <= 1} onClick={() => changer('page')(page - 1)} />Page {page} sur {pages}<BoutonIcone icone={ChevronRight} libelle="Page suivante" disabled={page >= pages} onClick={() => changer('page')(page + 1)} /></span>
              </div>
            </>
          ) : <Vide icone={ScrollText} titre="Aucune opération pour ces critères" />}
        </Resultat>
      </Carte>
    </>
  )
}

export function Sessions() {
  const requete = useQuery({ queryKey: ['sessions'], queryFn: () => api.get('administration/sessions/'), refetchInterval: 10000 })
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  return (
    <>
      <TitrePage titre="Sessions actives" sousTitre="Postes ouverts en ce moment." />
      <Erreur erreur={erreur} className="mb-4" />
      <Carte className="overflow-hidden">
        <Resultat requete={requete}>
          {(l) => <Tableau colonnes={['Agent', 'Service', 'Centre', 'Ouverte depuis', '']}>{l.map((s) => (
            <tr key={s.id}><td className="font-semibold">{s.agent} {s.remplacement && <Badge ton="info" className="ml-1">Remplacement</Badge>}</td><td>{s.service}</td><td>{s.centre}</td><td>{attente(s.ouverte_le)}</td>
              <td className="py-2! text-right">{s.actuelle ? <Badge ton="accent">Votre session</Badge> : <Bouton variante="danger-doux" taille="petit" icone={LogOut} disabled={charge} onClick={() => envoyer(async () => { await api.supprimer(`administration/sessions/${s.id}/`); message(`Session de ${s.agent} fermée`); await rafraichir('sessions') })}>Fermer</Bouton>}</td></tr>
          ))}</Tableau>}
        </Resultat>
      </Carte>
    </>
  )
}

export function Sauvegardes() {
  const requete = useQuery({ queryKey: ['sauvegardes'], queryFn: () => api.get('administration/sauvegardes/') })
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  const creer = () => envoyer(async () => { await api.post('administration/sauvegardes/'); message('Sauvegarde terminée'); await rafraichir('sauvegardes') })
  const taille = (o) => (o > 1e6 ? `${nombre(Math.round(o / 1e5) / 10)} Mo` : `${nombre(Math.round(o / 1000))} Ko`)
  return (
    <>
      <TitrePage titre="Sauvegardes" sousTitre="Copies complètes de la base, conservées sur le serveur."><Bouton icone={DatabaseBackup} charge={charge} onClick={creer}>Sauvegarder maintenant</Bouton></TitrePage>
      <Erreur erreur={erreur} className="mb-4" />
      <Carte className="overflow-hidden">
        <Resultat requete={requete} vide={<Vide icone={DatabaseBackup} titre="Aucune sauvegarde">Faites-en une avant chaque rapport mensuel.</Vide>}>
          {(l) => <Tableau colonnes={['Fichier', 'Date', { titre: 'Taille', droite: true }]}>{l.map((s) => <tr key={s.nom}><td className="font-semibold">{s.nom}</td><td>{jourHeure(s.date)}</td><td className="text-right">{taille(s.taille)}</td></tr>)}</Tableau>}
        </Resultat>
      </Carte>
    </>
  )
}
