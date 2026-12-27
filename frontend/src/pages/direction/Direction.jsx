import { useQuery } from '@tanstack/react-query'
import { Banknote, ClipboardPlus, FileDown, FlaskConical, Lightbulb, Menu as IconeMenu, Pill, Route as IconeParcours, Star, Stethoscope, TableProperties, TrendingDown, TrendingUp, UsersRound } from 'lucide-react'
import { useState } from 'react'
import { Navigate, NavLink, Route, Routes, useParams } from 'react-router-dom'
import { Logo, MenuUtilisateur } from '../../composants/Cadre'
import { BoutonSignaler } from '../../composants/Signalements'
import { BadgeStatut, Bouton, BoutonIcone, Carte, cx, Erreur, Onglets, Resultat, Squelette, Tableau, Vide } from '../../design-system/ui'
import { api, ouvrirBlob } from '../../lib/api'
import { aujourdhui, jourHeure, nombre } from '../../lib/format'
import { useEnvoi } from '../../lib/outils'
import { useListes } from '../../lib/session'
import Graphique from './Graphique'

const CATEGORIES = [
  ['suivi', 'Suivi global des parcours patients', IconeParcours], ['accueil', 'Accueil', UsersRound], ['consultations', 'Consultations', Stethoscope],
  ['laboratoire', 'Laboratoire', FlaskConical], ['pharmacie', 'Pharmacie', Pill], ['caisse', 'Caisse', Banknote],
  ['avis', 'Avis patients anonymes', Star], ['rapport', 'Rapport mensuel (tableaux 42 à 47)', TableProperties],
]
const RYTHME_DIRECTION = 30000

function Indicateur({ i }) {
  const Fleche = i.evolution >= 0 ? TrendingUp : TrendingDown
  return (
    <Carte className="p-5">
      <p className="text-sm font-medium text-encre-2">{i.libelle}</p>
      <p className="mt-1.5 text-3xl font-bold tracking-tight">{nombre(i.valeur)}{i.unite && <span className="ml-1 text-lg font-semibold text-encre-3">{i.unite}</span>}</p>
      <p className="mt-1.5 flex min-h-5 items-center gap-1.5 text-xs text-encre-3">{i.evolution !== undefined ? <><Fleche className="size-4" aria-hidden />{i.evolution > 0 && '+'}{i.evolution} % sur un mois</> : i.aide}</p>
    </Carte>
  )
}

const ETAPES = { fait: ['bg-succes', 'fait'], en_cours: ['bg-serie-4', 'en cours'], a_faire: ['bg-trait-fort', 'à faire'], sans_objet: ['border border-trait-fort bg-transparent', 'sans objet'] }

function Parcours({ filtres }) {
  const requete = useQuery({ queryKey: ['parcours', filtres], queryFn: () => api.get('direction/parcours/', filtres), refetchInterval: RYTHME_DIRECTION })
  const point = (etat) => <span className="inline-flex items-center gap-2 text-encre-2"><span className={cx('size-2.5 rounded-full', ETAPES[etat][0])} aria-hidden />{ETAPES[etat][1]}</span>
  return (
    <Carte className="overflow-hidden">
      <div className="px-5 pt-5 pb-3"><h3 className="font-bold">Dernières visites</h3><p className="text-sm text-encre-2">Les patients sont désignés par leur numéro d'ordre.</p></div>
      <Resultat requete={requete} vide={<Vide compact icone={IconeParcours} titre="Aucune visite sur la période" />}>
        {(l) => (
          <Tableau className="max-h-[32rem] overflow-y-auto [&_td]:px-3! [&_th]:px-3! [&_tr>*:first-child]:pl-5!" colonnes={['Visite', 'Arrivée', 'Centre', 'Consultation', 'Laboratoire', 'Pharmacie', 'Caisse', 'Statut']}>
            {l.map((v) => <tr key={v.centre + v.numero_ordre}><td className="font-semibold whitespace-nowrap">{v.numero_ordre}</td><td className="whitespace-nowrap">{jourHeure(v.arrivee)}</td><td className="whitespace-nowrap">{v.centre}</td>{['consultation', 'laboratoire', 'pharmacie', 'caisse'].map((e) => <td key={e} className="whitespace-nowrap">{point(v.etapes[e])}</td>)}<td><BadgeStatut visite={{ statut_visite: v.statut, statut_libelle: v.statut_libelle }} /></td></tr>)}
          </Tableau>
        )}
      </Resultat>
    </Carte>
  )
}

function TableauRapport({ t }) {
  return (
    <Carte className="overflow-hidden">
      <h3 className="px-5 pt-5 font-bold">{t.titre}</h3>
      {t.interpretation && <p className="px-5 pt-1 pb-2 text-sm text-encre-2">{t.interpretation}</p>}
      {t.lignes.length ? (
        <Tableau colonnes={t.colonnes.map((c, i) => ({ titre: c, droite: i > 0 && typeof t.lignes[0][i] === 'number' }))}>
          {t.lignes.map((l, i) => <tr key={i} className={cx(t.total && i === t.lignes.length - 1 && 'bg-accent-doux/60 font-bold')}>{l.map((c, j) => <td key={j} className={cx(typeof c === 'number' && 'text-right tabular-nums')}>{typeof c === 'number' ? nombre(c) : c}</td>)}</tr>)}
        </Tableau>
      ) : <Vide compact titre="Aucun commentaire" />}
    </Carte>
  )
}

function Categorie({ filtres }) {
  const { code } = useParams()
  const listes = useListes()
  const rangs = Object.fromEntries((listes.centres || []).map((c, i) => [c.id, i]))
  const requete = useQuery({ queryKey: ['stats', code, filtres], queryFn: () => api.get(`direction/statistiques/${code}/`, filtres), refetchInterval: RYTHME_DIRECTION })
  if (!CATEGORIES.some(([c]) => c === code)) return <Navigate to="/direction/suivi" replace />
  const squelette = <div role="status" aria-label="Chargement" className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">{[1, 2, 3, 4].map((i) => <Squelette key={i} className="h-32 rounded-carte" />)}<Squelette className="h-80 rounded-carte sm:col-span-2 xl:col-span-4" /></div>
  return (
    <Resultat requete={requete} squelette={squelette}>
      {(s) => (
        <div className="space-y-5">
          {s.indicateurs.length > 0 && <div className={cx('grid gap-5 sm:grid-cols-2', s.indicateurs.length === 3 ? 'xl:grid-cols-3' : 'xl:grid-cols-4')}>{s.indicateurs.map((i) => <Indicateur key={i.libelle} i={i} />)}</div>}
          {s.interpretation.length > 0 && (
            <Carte className="flex gap-4 border-accent-trait bg-accent-doux/50 p-5">
              <Lightbulb className="size-5 shrink-0 text-accent" aria-hidden />
              <div className="space-y-1.5 text-[0.9375rem] leading-relaxed">{s.interpretation.map((p) => <p key={p}>{p}</p>)}</div>
            </Carte>
          )}
          <div className="grid items-start gap-5 xl:grid-cols-2">{s.graphiques.map((g) => <Graphique key={g.code} g={g} rangs={rangs} />)}</div>
          {code === 'suivi' && <Parcours filtres={filtres} />}
          {s.tableaux.map((t) => <TableauRapport key={t.titre} t={t} />)}
        </div>
      )}
    </Resultat>
  )
}

export default function Direction() {
  const listes = useListes()
  const [centre, setCentre] = useState('')
  const [mois, setMois] = useState(aujourdhui().slice(0, 7))
  const [menu, setMenu] = useState(false)
  const { charge, erreur, envoyer } = useEnvoi()
  const filtres = { centre, mois }
  const exporter = () => envoyer(async () => ouvrirBlob(await api.fichier(`direction/rapport/?${new URLSearchParams(filtres)}`), `Rapport ${mois}${centre ? ` - ${listes.centres.find((c) => String(c.id) === centre)?.nom}` : ''}.docx`))
  return (
    <div className="min-h-dvh lg:pl-64">
      <button type="button" aria-label="Fermer le menu" hidden={!menu} onClick={() => setMenu(false)} className="fixed inset-0 z-30 bg-encre/40 lg:hidden" />
      <aside className={cx('fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-trait bg-carte transition-transform duration-300 lg:translate-x-0', menu ? 'translate-x-0' : '-translate-x-full max-lg:invisible')}>
        <div className="flex h-16 items-center gap-3 border-b border-trait px-5"><Logo className="size-8" /><p className="font-extrabold tracking-[0.06em]">DIRECTION</p></div>
        <nav aria-label="Catégories" className="flex-1 space-y-1 overflow-y-auto p-3">
          {CATEGORIES.map(([code, libelle, Icone]) => (
            <NavLink key={code} to={`/direction/${code}`} onClick={() => setMenu(false)}
              className={({ isActive }) => cx('flex items-center gap-3 rounded-champ px-3 py-3 text-sm font-semibold transition', isActive ? 'bg-accent-doux text-accent-fort' : 'text-encre-2 hover:bg-creux hover:text-encre')}>
              <Icone className="size-5 shrink-0" strokeWidth={1.8} aria-hidden />{libelle}
            </NavLink>
          ))}
        </nav>
        <a href="/avis" target="_blank" rel="noreferrer" className="m-3 flex items-center gap-3 rounded-champ bg-creux px-4 py-3 text-sm font-semibold text-encre-2 transition hover:text-encre"><ClipboardPlus className="size-5 shrink-0" strokeWidth={1.8} aria-hidden />Ouvrir le formulaire d'avis</a>
      </aside>
      <header className="sticky top-0 z-20 border-b border-trait bg-carte/95 backdrop-blur">
        <div className="flex min-h-16 flex-wrap items-center gap-2 px-4 py-2.5 sm:px-6">
          <BoutonIcone icone={IconeMenu} libelle="Catégories" className="lg:hidden" onClick={() => setMenu(true)} />
          <Onglets libelle="Centre" actif={centre} changer={setCentre} onglets={[...(listes.centres || []).map((c) => ({ cle: String(c.id), libelle: c.nom })), { cle: '', libelle: 'Consolidé' }]} />
          <input type="month" aria-label="Mois" value={mois} max={aujourdhui().slice(0, 7)} onChange={(e) => e.target.value && setMois(e.target.value)} className="champ w-42! min-h-0! h-11" />
          <Bouton variante="secondaire" icone={FileDown} charge={charge} onClick={exporter}>Exporter en Word</Bouton>
          <div className="ml-auto"><MenuUtilisateur /></div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 pt-7 pb-24 sm:px-6">
        <Erreur erreur={erreur} className="mb-5" />
        <Routes>
          <Route path=":code" element={<Page filtres={filtres} />} />
          <Route path="*" element={<Navigate to="/direction/suivi" replace />} />
        </Routes>
      </main>
      <BoutonSignaler />
    </div>
  )
}

function Page({ filtres }) {
  const { code } = useParams()
  return <><h1 className="mb-6 text-2xl font-bold tracking-tight">{CATEGORIES.find(([c]) => c === code)?.[1]}</h1><Categorie filtres={filtres} /></>
}
