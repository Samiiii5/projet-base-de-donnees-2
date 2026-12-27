import { useQuery } from '@tanstack/react-query'
import { Banknote, CircleAlert, CirclePlus, Plus, Printer, ReceiptText, Trash2, Wallet } from 'lucide-react'
import { useState } from 'react'
import { Cadre, Contenu, TitrePage } from '../composants/Cadre'
import { useImpression } from '../composants/Impression'
import { LignePatient } from '../composants/Patient'
import { Badge, Bouton, BoutonIcone, Carte, Erreur, Fenetre, Liste, Menu, MenuLigne, Resultat, Tableau, Texte, Vide } from '../design-system/ui'
import { api } from '../lib/api'
import { aujourdhui, francs, heure, jour, nomPatient } from '../lib/format'
import { useEnvoi, useFormulaire, useRafraichir } from '../lib/outils'
import { useFile, useListes } from '../lib/session'

const du = (p) => (p.date_facturation ? p.reste_a_payer : p.cout_unitaire - p.part_structure)
const total = (visite) => visite.prestations.reduce((s, p) => s + du(p), 0)
const nomCouverture = (listes, code) => listes.protections?.find((p) => p.valeur === code)?.libelle || code

function AjouterPrestation({ visite, terminer }) {
  const listes = useListes()
  const [f, changer, remplacer] = useFormulaire({ nature_prestation: '', cout_unitaire: '' })
  const { charge, erreur, envoyer } = useEnvoi()
  return (
    <form className="apparition space-y-3 rounded-carte bg-creux p-4" onSubmit={async (e) => {
      e.preventDefault()
      const maj = await envoyer(() => api.post(`caisse/visites/${visite.id_visite}/prestations/`, { nature_prestation: f.nature_prestation, cout_unitaire: Number(f.cout_unitaire), mode_prise_en_charge: visite.patient.protection_sociale }))
      if (maj) terminer(maj)
    }}>
      <div className="grid items-end gap-3 sm:grid-cols-[1fr_10rem_auto]">
        <Liste libelle="Prestation" requis valeur={f.nature_prestation} options={listes.natures} changer={(v) => remplacer({ nature_prestation: v, cout_unitaire: listes.tarifs?.natures[v] || '' })} />
        <Texte libelle="Montant (F)" type="number" min={1} requis valeur={f.cout_unitaire} changer={changer('cout_unitaire')} />
        <Bouton type="submit" charge={charge}>Ajouter</Bouton>
      </div>
      <Erreur erreur={erreur} />
    </form>
  )
}

function Encaisser({ depart, fermer }) {
  const listes = useListes()
  const [visite, setVisite] = useState(depart)
  const [modes, setModes] = useState({})
  const [verses, setVerses] = useState({})
  const [ajout, setAjout] = useState(!depart.prestations.some((p) => du(p) > 0 || !p.date_facturation))
  const [fait, setFait] = useState(null)
  const { charge, erreur, envoyer } = useEnvoi()
  const { imprimerRecu } = useImpression()
  const rafraichir = useRafraichir()
  const taux = listes.tarifs?.couverture || {}

  const lignes = visite.prestations.filter((p) => !p.date_facturation || p.reste_a_payer > 0).map((p) => {
    const mode = modes[p.id_prestation] ?? p.mode_prise_en_charge
    const part = p.date_facturation ? p.part_structure : Math.floor((p.cout_unitaire * (taux[mode] ?? 0)) / 100)
    const reste = p.cout_unitaire - part - p.montant_recu
    return { ...p, mode, part, reste, verse: verses[p.id_prestation] ?? String(reste) }
  })
  const somme = lignes.reduce((s, l) => s + Number(l.verse || 0), 0)

  const maj = () => rafraichir('file-caisse', 'visites-caisse', 'recettes', 'restes')
  const retirer = (id) => envoyer(async () => {
    await api.supprimer(`caisse/prestations/${id}/`)
    setVisite((v) => ({ ...v, prestations: v.prestations.filter((p) => p.id_prestation !== id) }))
    maj()
  })
  const valider = async (e) => {
    e.preventDefault()
    const ok = await envoyer(() => api.post(`caisse/visites/${visite.id_visite}/encaisser/`, { lignes: lignes.map((l) => ({ id_prestation: l.id_prestation, mode_prise_en_charge: l.mode, montant_verse: Number(l.verse || 0) })) }))
    if (ok) { setFait(ok); maj() }
  }

  if (fait) return (
    <Fenetre ouvert fermer={fermer} taille="petit" titre="Encaissement enregistré" pied={<><Bouton variante="secondaire" icone={Printer} onClick={() => imprimerRecu(fait.visite)}>Imprimer le reçu</Bouton><Bouton onClick={fermer}>Patient suivant</Bouton></>}>
      <div className="px-6 py-8 text-center"><p className="text-encre-2">{nomPatient(visite.patient)}</p><p className="mt-1 text-4xl font-bold tracking-tight text-accent-fort">{francs(fait.encaisse)}</p>{total(fait.visite) > 0 && <p className="mt-3 text-sm font-semibold text-attente">Reste à payer : {francs(total(fait.visite))}</p>}</div>
    </Fenetre>
  )
  return (
    <Fenetre ouvert fermer={fermer} taille="large" titre={nomPatient(visite.patient)} sousTitre={`n° ${visite.numero_ordre} · ${nomCouverture(listes, visite.patient.protection_sociale)}${visite.patient.num_cmu ? ` ${visite.patient.num_cmu}` : ''}`}
      pied={<><p className="mr-auto">Le patient paie <b className="ml-1 text-2xl tracking-tight">{francs(somme)}</b></p><Bouton type="submit" form="encaissement" icone={Banknote} charge={charge} disabled={!lignes.length || !listes.tarifs}>Encaisser</Bouton></>}>
      <div className="space-y-4 px-6 py-5">
        <form id="encaissement" onSubmit={valider} className="space-y-3">
          {lignes.map((l) => (
            <div key={l.id_prestation} className="grid items-end gap-4 rounded-carte border border-trait p-4 sm:grid-cols-[1.1fr_1.2fr_1fr_auto]">
              <div className="self-center"><p className="font-bold">{l.nature_prestation}</p><p className="text-sm text-encre-2">{francs(l.cout_unitaire)}</p></div>
              <Liste libelle="Prise en charge" vide={null} disabled={!!l.date_facturation} valeur={l.mode} options={listes.protections}
                changer={(v) => { setModes((m) => ({ ...m, [l.id_prestation]: v })); setVerses((x) => ({ ...x, [l.id_prestation]: undefined })) }}
                aide={`Part à recouvrer : ${francs(l.part)}`} />
              <Texte libelle="Payé par le patient (F)" type="number" min={0} max={l.reste} requis valeur={l.verse} changer={(v) => setVerses((x) => ({ ...x, [l.id_prestation]: v }))} aide={`À payer : ${francs(l.reste)}`} />
              {l.date_facturation ? <Badge ton="attente" className="mb-7">Reste dû</Badge> : <BoutonIcone icone={Trash2} libelle={`Retirer ${l.nature_prestation}`} className="mb-6" disabled={charge} onClick={() => retirer(l.id_prestation)} />}
            </div>
          ))}
          {!lignes.length && !ajout && <Vide compact icone={ReceiptText} titre="Rien à encaisser" />}
          <Erreur erreur={erreur} />
        </form>
        {ajout ? <AjouterPrestation visite={visite} terminer={(v) => { setVisite(v); setAjout(false); maj() }} /> : <Bouton variante="discret" taille="petit" icone={Plus} onClick={() => setAjout(true)}>Ajouter une prestation</Bouton>}
      </div>
    </Fenetre>
  )
}

function ListeVisites({ ouvert, fermer, cle, chemin, titre, sousTitre, action, choisir }) {
  const requete = useQuery({ queryKey: [cle], queryFn: () => api.get(chemin), enabled: ouvert })
  return (
    <Fenetre ouvert={ouvert} fermer={fermer} tiroir titre={titre} sousTitre={sousTitre}>
      <Resultat requete={requete} vide={<Vide icone={Wallet} titre="Aucun patient" />}>
        {(l) => <ul className="divide-y divide-trait">{l.map((v) => <li key={v.id_visite} className="px-6 py-3.5"><LignePatient patient={v.patient} detail={`${jour(v.date_heure_arrivee)} · n° ${v.numero_ordre}${total(v) ? ` · ${francs(total(v))} à payer` : ''}`}><Bouton variante="doux" taille="petit" onClick={() => choisir(v)}>{action}</Bouton></LignePatient></li>)}</ul>}
      </Resultat>
    </Fenetre>
  )
}

function Recettes({ ouvert, fermer }) {
  const [date, setDate] = useState(aujourdhui())
  const requete = useQuery({ queryKey: ['recettes', date], queryFn: () => api.get('caisse/recettes/', { date }), enabled: ouvert, refetchInterval: ouvert && 15000, placeholderData: (p) => p })
  return (
    <Fenetre ouvert={ouvert} fermer={fermer} taille="tres_large" titre="Recettes du jour">
      <div className="px-6 pt-5"><Texte className="w-52" libelle="Journée" type="date" max={aujourdhui()} valeur={date} changer={(v) => v && setDate(v)} /></div>
      <Resultat requete={requete}>
        {({ totaux, lignes }) => (
          <>
            <dl className="grid grid-cols-2 gap-3 px-6 py-5 lg:grid-cols-4">
              {[['Encaissé', totaux.recu + totaux.reglements_tardifs, true], ['Part structure à recouvrer', totaux.part_structure], ['Restes à payer', totaux.reste], ['Dont anciens restes réglés', totaux.reglements_tardifs]].map(([t, v, fort]) => (
                <div key={t} className={`rounded-carte px-4 py-4 ${fort ? 'bg-accent-doux text-accent-fort' : 'bg-creux'}`}><dt className="text-sm">{t}</dt><dd className="mt-1 text-2xl font-bold tracking-tight">{francs(v)}</dd></div>
              ))}
            </dl>
            {lignes.length ? (
              <Tableau colonnes={['Heure', 'Patient', 'Prestation', 'Prise en charge', { titre: 'Montant', droite: true }, { titre: 'Part structure', droite: true }, { titre: 'Reçu', droite: true }]}>
                {lignes.map((l) => <tr key={l.id_prestation}><td>{heure(l.date_facturation)}</td><td className="font-semibold">{l.patient}</td><td>{l.nature_prestation}</td><td>{l.mode_libelle}</td><td className="text-right">{francs(l.cout_unitaire)}</td><td className="text-right">{francs(l.part_structure)}</td><td className="text-right font-bold">{francs(l.montant_recu)}</td></tr>)}
              </Tableau>
            ) : <Vide compact icone={ReceiptText} titre="Aucun encaissement ce jour-là" />}
          </>
        )}
      </Resultat>
    </Fenetre>
  )
}

export default function Caisse() {
  const file = useFile('file-caisse', 'caisse/file/')
  const [visite, setVisite] = useState(null)
  const [fenetre, setFenetre] = useState(null)
  const listes = useListes()
  return (
    <Cadre menus={
      <Menu libelle="Recettes" icone={Wallet}>
        <MenuLigne icone={ReceiptText} onClick={() => setFenetre('recettes')}>Recettes du jour</MenuLigne>
        <MenuLigne icone={CircleAlert} aide="Patients qui doivent encore un montant" onClick={() => setFenetre('restes')}>Restes à payer</MenuLigne>
        <MenuLigne icone={CirclePlus} aide="Urgences, mise en observation..." onClick={() => setFenetre('visites')}>Ajouter une prestation</MenuLigne>
      </Menu>
    }>
      <Contenu className="max-w-4xl!">
        <TitrePage titre="Patients à encaisser" sousTitre="Les montants sont transmis par les services." />
        <Carte className="overflow-hidden">
          <Resultat requete={file} vide={<Vide icone={Banknote} titre="Personne à encaisser">Les prochains patients s'afficheront ici.</Vide>}>
            {(l) => <ul className="divide-y divide-trait">{l.map((v) => (
              <li key={v.id_visite} className="px-5 py-4">
                <LignePatient patient={v.patient} detail={`n° ${v.numero_ordre} · ${nomCouverture(listes, v.patient.protection_sociale)}`}>
                  <b className="tracking-tight">{francs(total(v))}</b><Bouton taille="petit" onClick={() => setVisite(v)}>Encaisser</Bouton>
                </LignePatient>
              </li>
            ))}</ul>}
          </Resultat>
        </Carte>
      </Contenu>
      <Recettes ouvert={fenetre === 'recettes'} fermer={() => setFenetre(null)} />
      <ListeVisites ouvert={fenetre === 'restes'} fermer={() => setFenetre(null)} cle="restes" chemin="caisse/restes/" titre="Restes à payer" action="Régler" choisir={setVisite} />
      <ListeVisites ouvert={fenetre === 'visites'} fermer={() => setFenetre(null)} cle="visites-caisse" chemin="caisse/visites/" titre="Ajouter une prestation" sousTitre="Choisissez un patient venu aujourd'hui" action="Ouvrir" choisir={setVisite} />
      {visite && <Encaisser depart={visite} fermer={() => setVisite(null)} />}
    </Cadre>
  )
}
