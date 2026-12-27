import { useQuery } from '@tanstack/react-query'
import { Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Navigate, useParams } from 'react-router-dom'
import { TitrePage } from '../../composants/Cadre'
import { Bouton, BoutonIcone, Carte, Confirmation, Erreur, Fenetre, Liste, Resultat, Tableau, Texte, useMessage } from '../../design-system/ui'
import { api } from '../../lib/api'
import { nombre } from '../../lib/format'
import { useEnvoi, useFormulaire, useRafraichir } from '../../lib/outils'
import { useListes } from '../../lib/session'

const TABLES = {
  centres: { titre: 'Centres', cle: 'id_centre', nom: 'nom_centre', champs: [['nom_centre', 'Nom', true], ['adresse', 'Adresse']] },
  medicaments: { titre: 'Médicaments', cle: 'id_medicament', nom: 'nom_medicament', champs: [['nom_medicament', 'Médicament', true], ['forme_dosage', 'Forme et dosage'], ['reference_api', 'Référence stock']] },
}

function LigneTable({ nom, ligne, fermer }) {
  const t = TABLES[nom]
  const [f, changer] = useFormulaire(Object.fromEntries(t.champs.map(([c]) => [c, ligne[c] || ''])))
  const { charge, erreur, envoyer } = useEnvoi()
  const rafraichir = useRafraichir()
  const message = useMessage()
  const url = `administration/referentiels/${nom}/`
  return (
    <Fenetre ouvert fermer={fermer} protege taille="petit" titre={ligne[t.cle] ? 'Modifier' : 'Ajouter'} pied={<Bouton type="submit" form="ligne" charge={charge}>Enregistrer</Bouton>}>
      <form id="ligne" className="space-y-4 px-6 py-5" onSubmit={(e) => { e.preventDefault(); envoyer(async () => { await (ligne[t.cle] ? api.patch(`${url}${ligne[t.cle]}/`, f) : api.post(url, f)); message('Enregistré'); await rafraichir(['referentiel', nom], 'listes'); fermer() }) }}>
        {t.champs.map(([c, l, requis]) => <Texte key={c} libelle={l} requis={requis} valeur={f[c]} changer={changer(c)} />)}
        <Erreur erreur={erreur} />
      </form>
    </Fenetre>
  )
}

function Table({ nom }) {
  const t = TABLES[nom]
  const requete = useQuery({ queryKey: ['referentiel', nom], queryFn: () => api.get(`administration/referentiels/${nom}/`) })
  const [ligne, setLigne] = useState(null)
  const [retrait, setRetrait] = useState(null)
  const { charge, erreur, setErreur, envoyer } = useEnvoi()
  const rafraichir = useRafraichir()
  return (
    <>
      <TitrePage titre={t.titre}><Bouton icone={Plus} onClick={() => setLigne({})}>Ajouter</Bouton></TitrePage>
      <Carte className="overflow-hidden">
        <Resultat requete={requete}>
          {(l) => <Tableau colonnes={[...t.champs.map(([, x]) => x), '']}>{l.map((x) => <tr key={x[t.cle]}>{t.champs.map(([c], i) => <td key={c} className={i ? '' : 'font-semibold'}>{x[c]}</td>)}<td className="py-1!"><div className="flex justify-end"><BoutonIcone icone={Pencil} libelle={`Modifier ${x[t.nom]}`} onClick={() => setLigne(x)} /><BoutonIcone icone={Trash2} libelle={`Supprimer ${x[t.nom]}`} onClick={() => { setErreur(null); setRetrait(x) }} /></div></td></tr>)}</Tableau>}
        </Resultat>
      </Carte>
      {ligne && <LigneTable nom={nom} ligne={ligne} fermer={() => setLigne(null)} />}
      <Confirmation ouvert={!!retrait} fermer={() => setRetrait(null)} titre={`Supprimer ${retrait?.[t.nom] || ''} ?`} action="Supprimer" danger charge={charge} erreur={erreur}
        onConfirmer={() => envoyer(async () => { await api.supprimer(`administration/referentiels/${nom}/${retrait[t.cle]}/`); await rafraichir(['referentiel', nom], 'listes'); setRetrait(null) })}>
        <p>La suppression est refusée si cet élément est déjà utilisé dans un dossier.</p>
      </Confirmation>
    </>
  )
}

function FormTarifs({ depart }) {
  const listes = useListes()
  const [f, setF] = useState(depart)
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  const groupe = (g, c) => (v) => setF((x) => ({ ...x, [g]: { ...x[g], [c]: v === '' ? '' : Number(v) } }))
  const seul = (c) => (v) => setF((x) => ({ ...x, [c]: v === '' ? '' : Number(v) }))
  return (
    <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); envoyer(async () => { await api.put('administration/tarifs/', f); message('Tarifs enregistrés'); await rafraichir('tarifs', 'listes') }) }}>
      <Carte className="p-6"><h2 className="mb-4 font-bold">Montant des prestations (F CFA)</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Object.entries(f.natures).filter(([n]) => n !== 'Laboratoire').map(([n, v]) => <Texte key={n} libelle={n} type="number" min={0} requis valeur={v} changer={groupe('natures', n)} />)}
          <Texte libelle="Visite de contrôle" type="number" min={0} requis valeur={f.controle} changer={seul('controle')} aide="0 : gratuite" />
          <Texte libelle="Laboratoire : valeur du B" type="number" min={0} requis valeur={f.valeur_b} changer={seul('valeur_b')} aide={`Un examen coté B 10 coûte ${nombre(10 * (f.valeur_b || 0))} F`} />
        </div>
      </Carte>
      <Carte className="p-6"><h2 className="mb-4 font-bold">Part prise en charge (%)</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">{(listes.protections || []).map((p) => <Texte key={p.valeur} libelle={p.libelle} type="number" min={0} max={100} requis valeur={f.couverture[p.valeur]} changer={groupe('couverture', p.valeur)} />)}</div>
      </Carte>
      <Erreur erreur={erreur} />
      <Bouton type="submit" charge={charge}>Enregistrer les tarifs</Bouton>
    </form>
  )
}

function Tarifs() {
  const requete = useQuery({ queryKey: ['tarifs'], queryFn: () => api.get('administration/tarifs/') })
  return <><TitrePage titre="Tarifs et couvertures" sousTitre="Les nouveaux montants s'appliquent aux prochaines prestations." /><Resultat requete={requete}>{(t) => <FormTarifs depart={t} />}</Resultat></>
}

function TypesExamens() {
  const listes = useListes()
  const requete = useQuery({ queryKey: ['types-examens'], queryFn: () => api.get('administration/types-examens/') })
  const [edition, setEdition] = useState(null)
  const { charge, erreur, setErreur, envoyer } = useEnvoi()
  const rafraichir = useRafraichir()
  const message = useMessage()
  const liste = requete.data || []
  const enregistrer = (nouvelle) => envoyer(async () => { await api.put('administration/types-examens/', nouvelle); message('Enregistré'); await rafraichir('types-examens', 'listes'); setEdition(null) })
  const changer = (c) => (v) => setEdition((x) => ({ ...x, [c]: v }))
  return (
    <>
      <TitrePage titre="Types d'examens"><Bouton icone={Plus} onClick={() => { setErreur(null); setEdition({ rang: -1, specialite: '', type: '', cotation_b: 10 }) }}>Ajouter</Bouton></TitrePage>
      {!edition && <Erreur erreur={erreur} className="mb-4" />}
      <Carte className="overflow-hidden">
        <Resultat requete={requete}>
          {() => <Tableau colonnes={['Examen', 'Spécialité', { titre: 'Cotation B', droite: true }, '']}>{liste.map((t, rang) => <tr key={`${t.specialite}-${t.type}`}><td className="font-semibold">{t.type}</td><td>{t.specialite}</td><td className="text-right">{t.cotation_b}</td><td className="py-1!"><div className="flex justify-end"><BoutonIcone icone={Pencil} libelle={`Modifier ${t.type}`} onClick={() => { setErreur(null); setEdition({ ...t, rang }) }} /><BoutonIcone icone={Trash2} libelle={`Retirer ${t.type}`} disabled={charge || liste.length < 2} onClick={() => enregistrer(liste.filter((x) => x !== t))} /></div></td></tr>)}</Tableau>}
        </Resultat>
      </Carte>
      {edition && (
        <Fenetre ouvert fermer={() => setEdition(null)} taille="petit" titre={edition.rang < 0 ? 'Ajouter un examen' : 'Modifier'} pied={<Bouton type="submit" form="type-examen" charge={charge}>Enregistrer</Bouton>}>
          <form id="type-examen" className="space-y-4 px-6 py-5" onSubmit={(e) => {
            e.preventDefault()
            const ligne = { specialite: edition.specialite, type: edition.type.trim(), cotation_b: Number(edition.cotation_b) }
            enregistrer(edition.rang < 0 ? [...liste, ligne] : liste.map((x, i) => (i === edition.rang ? ligne : x)))
          }}>
            <Texte libelle="Examen" requis valeur={edition.type} changer={changer('type')} maxLength={120} />
            <Liste libelle="Spécialité" requis valeur={edition.specialite} changer={changer('specialite')} options={listes.specialites_labo} />
            <Texte libelle="Cotation B" type="number" min={0} max={1000} requis valeur={edition.cotation_b} changer={changer('cotation_b')} />
            <Erreur erreur={erreur} />
          </form>
        </Fenetre>
      )}
    </>
  )
}

export default function Referentiels() {
  const { nom } = useParams()
  if (nom === 'tarifs') return <Tarifs />
  if (nom === 'examens') return <TypesExamens />
  if (!TABLES[nom]) return <Navigate to="/administration" replace />
  return <Table key={nom} nom={nom} />
}
