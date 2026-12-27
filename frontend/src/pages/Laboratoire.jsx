import { useQuery } from '@tanstack/react-query'
import { ChartNoAxesColumn, FlaskConical, History, Paperclip, Pencil, Printer, Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Cadre, Contenu, TitrePage } from '../composants/Cadre'
import { PieceJointe } from '../composants/Dossier'
import { useImpression } from '../composants/Impression'
import { LignePatient } from '../composants/Patient'
import { Badge, Bouton, Carte, Case, ChoixRecherche, Erreur, Fenetre, Menu, MenuLigne, Onglets, Resultat, Texte, useMessage, Vide } from '../design-system/ui'
import { api } from '../lib/api'
import { attente, identite, jourHeure, nombre, nomPatient } from '../lib/format'
import { useDiffere, useEnvoi, useFormulaire, useRafraichir } from '../lib/outils'
import { useFile, useListes, useSession } from '../lib/session'

const optionsExamens = (listes) => (listes.types_examens || []).map((t) => ({ cle: `${t.specialite}-${t.type}`, libelle: t.type, detail: t.specialite, ...t }))

function PreciserExamens({ visite, fermer }) {
  const listes = useListes()
  const options = useMemo(() => optionsExamens(listes), [listes])
  const [choisis, setChoisis] = useState([])
  const { charge, erreur, envoyer } = useEnvoi()
  const rafraichir = useRafraichir()
  return (
    <Fenetre ouvert fermer={fermer} titre="Examens à réaliser" sousTitre={`${nomPatient(visite.patient)} · n° ${visite.numero_ordre}`} pied={
      <Bouton charge={charge} disabled={!choisis.length} onClick={async () => {
        await envoyer(async () => {
          await api.post(`laboratoire/visites/${visite.id_visite}/examens/`, { examens: choisis.map((c) => ({ specialite_labo: c.specialite, type_examen: c.type })) })
          await rafraichir('file-labo')
          fermer()
        })
      }}>Ajouter à la file</Bouton>}>
      <div className="min-h-80 space-y-4 px-6 py-5">
        <ChoixRecherche libelle="Ajouter un examen" options={options.filter((o) => !choisis.includes(o))} choisir={(o) => setChoisis((c) => [...c, o])} />
        <div className="flex flex-wrap gap-2">{choisis.map((c) => <Bouton key={c.cle} variante="doux" taille="petit" title="Retirer" onClick={() => setChoisis((x) => x.filter((y) => y !== c))}>{c.type} ×</Bouton>)}</div>
        <Erreur erreur={erreur} />
      </div>
    </Fenetre>
  )
}

function SaisirResultat({ examen, fermer }) {
  const listes = useListes()
  const { session } = useSession()
  const correction = !!examen.date_examen
  const cdip = /cdip|vih/i.test(examen.type_examen)
  const palu = examen.specialite_labo === 'Parasitologie'
  const cotation = listes.types_examens?.find((t) => t.type === examen.type_examen)?.cotation_b
  const [f, changer] = useFormulaire({
    resultat: examen.resultat, interpretation: examen.interpretation, lieu_realisation: examen.lieu_realisation || `Laboratoire ${session.centre.nom}`,
    cotation_b: correction ? examen.cotation_b : null, milda: examen.milda, cdip_propose: examen.cdip_propose || cdip, cdip_realise: examen.cdip_realise || cdip, code_depistage_client: examen.code_depistage_client,
  })
  // Suit le catalogue tant que l'agent n'a rien saisi ; vide (donc à remplir) si l'examen n'y figure pas.
  const cotationB = f.cotation_b ?? cotation ?? ''
  const [fichier, setFichier] = useState(null)
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  const valider = (e) => {
    e.preventDefault()
    envoyer(async () => {
      await api.post(`laboratoire/examens/${examen.id_examen}/resultat/`, { ...f, cotation_b: Number(cotationB) })
      if (fichier) {
        const corps = new FormData()
        corps.append('fichier', fichier)
        // Le résultat est déjà rendu : un fichier refusé ne doit pas laisser croire le contraire.
        try { await api.post(`examens/${examen.id_examen}/piece-jointe/`, corps) } catch (x) {
          message(`Résultat enregistré, mais pas la pièce jointe. ${x.message}`, 'alerte')
          await rafraichir('file-labo', 'historique-labo', 'suivi-labo')
          return fermer()
        }
      }
      message(correction ? 'Résultat corrigé' : 'Résultat transmis')
      await rafraichir('file-labo', 'historique-labo', 'suivi-labo')
      fermer()
    })
  }
  const positif = ['Positif', 'Négatif']
  return (
    <Fenetre ouvert fermer={fermer} protege titre={examen.type_examen} sousTitre={`${nomPatient(examen.patient)} · ${identite(examen.patient)} · n° ${examen.visite.numero_ordre}`}
      pied={<Bouton type="submit" form="resultat" charge={charge}>{correction ? 'Enregistrer la correction' : 'Valider le résultat'}</Bouton>}>
      <form id="resultat" onSubmit={valider} className="space-y-5 px-6 py-5">
        <div className="flex flex-wrap gap-2"><Badge ton="accent">{examen.specialite_labo}</Badge><Badge>{examen.patient_exterieur ? 'Patient extérieur' : 'Patient interne'}</Badge></div>
        <div>
          <Texte libelle="Résultat" requis lignes={3} valeur={f.resultat} changer={changer('resultat')} />
          {(palu || cdip || /antigène|test/i.test(examen.type_examen)) && !cdip && <div className="mt-2 flex gap-2">{positif.map((p) => <Bouton key={p} variante="doux" taille="petit" onClick={() => changer('resultat')(p)}>{p}</Bouton>)}</div>}
        </div>
        <Texte libelle="Interprétation" lignes={2} valeur={f.interpretation} changer={changer('interpretation')} />
        <div className="grid gap-4 sm:grid-cols-[1fr_9rem]">
          <Texte libelle="Lieu de réalisation" requis valeur={f.lieu_realisation} changer={changer('lieu_realisation')} maxLength={120} />
          <Texte libelle="Cotation B" infobulle="Valeur de l'examen. Elle sert à calculer le montant transmis à la caisse." type="number" min={0} max={1000} requis disabled={correction} valeur={cotationB} changer={changer('cotation_b')} />
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          <Case libelle="MILDA remise" aide="Moustiquaire imprégnée" valeur={f.milda} changer={changer('milda')} />
          <Case libelle="CDIP proposé" aide="Dépistage du VIH" valeur={f.cdip_propose} changer={changer('cdip_propose')} />
          <Case libelle="CDIP réalisé" valeur={f.cdip_realise} changer={changer('cdip_realise')} />
        </div>
        {f.cdip_realise && <Texte libelle="Code de dépistage du client" valeur={f.code_depistage_client} changer={changer('code_depistage_client')} maxLength={40} />}
        <label className="flex cursor-pointer items-center gap-3 rounded-champ border border-dashed border-trait-fort px-4 py-3 text-sm transition focus-within:border-accent hover:border-accent">
          <Paperclip className="size-4 text-encre-3" aria-hidden />
          <span className="flex-1 font-medium">{fichier ? fichier.name : examen.piece_jointe_url ? 'Remplacer la pièce jointe' : 'Joindre un compte rendu'} <span className="text-encre-3">PDF ou image, 5 Mo maximum</span></span>
          <input type="file" className="sr-only" accept="application/pdf,image/png,image/jpeg" onChange={(e) => setFichier(e.target.files[0] || null)} />
        </label>
        <Erreur erreur={erreur} />
      </form>
    </Fenetre>
  )
}

function Rendus({ ouvert, fermer, corriger }) {
  const { session } = useSession()
  const [texte, setTexte] = useState('')
  const q = useDiffere(texte.trim())
  const requete = useQuery({ queryKey: ['historique-labo', q], queryFn: () => api.get('laboratoire/historique/', { q }), enabled: ouvert, placeholderData: (p) => p })
  const { imprimer } = useImpression()
  const message = useMessage()
  return (
    <Fenetre ouvert={ouvert} fermer={fermer} tiroir taille="moyen" titre="Résultats rendus">
      <div className="relative px-6 pt-5"><Search className="absolute top-9 left-9.5 size-4 text-encre-3" aria-hidden /><input type="search" aria-label="Filtrer les résultats" className="champ pl-10" placeholder="Patient, numéro d'ordre ou examen" value={texte} onChange={(e) => setTexte(e.target.value)} /></div>
      <Resultat requete={requete} vide={<Vide icone={History} titre="Aucun résultat" />}>
        {(liste) => (
          <ul className="mt-3 divide-y divide-trait">
            {liste.map((e) => (
              <li key={e.id_examen} className="px-6 py-4">
                <div className="flex items-start gap-3">
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold">{nomPatient(e.patient)}</p>
                    <p className="text-sm text-encre-2">{e.type_examen} · {jourHeure(e.date_examen)}</p>
                    <p className="mt-1.5 text-sm whitespace-pre-wrap">{e.resultat}</p>
                    <PieceJointe examen={e} />
                  </div>
                  {e.id_agent_labo === session.agent.id && <Bouton variante="discret" taille="petit" icone={Pencil} onClick={() => corriger(e)}>Corriger</Bouton>}
                  <Bouton variante="secondaire" taille="petit" icone={Printer} onClick={() => imprimer({ id_visite: e.visite.id_visite, type_document: 'RESULTATS' }).catch((x) => message(x.message, 'alerte'))}>Imprimer</Bouton>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Resultat>
    </Fenetre>
  )
}

function SuiviMois({ ouvert, fermer }) {
  const requete = useQuery({ queryKey: ['suivi-labo'], queryFn: () => api.get('laboratoire/suivi/'), enabled: ouvert })
  const libelles = { tdr: 'TDR paludisme', goutte: 'Gouttes épaisses', glycemie: 'Glycémies', milda: 'MILDA remises', cdip_propose: 'CDIP proposés', cdip_realise: 'CDIP réalisés' }
  return (
    <Fenetre ouvert={ouvert} fermer={fermer} titre="Suivi du mois">
      <Resultat requete={requete}>
        {({ totaux, par_specialite }) => (
          <div className="space-y-6 px-6 py-5">
            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">{Object.entries(libelles).map(([c, l]) => <div key={c} className="rounded-champ bg-creux px-4 py-3"><dt className="text-sm text-encre-2">{l}</dt><dd className="text-2xl font-bold">{nombre(totaux[c])}</dd></div>)}</dl>
            <ul className="divide-y divide-trait">{par_specialite.map((s) => <li key={s.specialite} className="flex justify-between py-2.5 text-sm"><span>{s.specialite}</span><b>{nombre(s.nombre)}</b></li>)}</ul>
          </div>
        )}
      </Resultat>
    </Fenetre>
  )
}

export default function Laboratoire() {
  const file = useFile('file-labo', 'laboratoire/file/')
  const [examen, setExamen] = useState(null)
  const [visite, setVisite] = useState(null)
  const [fenetre, setFenetre] = useState(null)
  const [specialite, setSpecialite] = useState('')
  const examens = file.data?.examens || []
  const presentes = [...new Set(examens.map((e) => e.specialite_labo))]
  const actif = presentes.includes(specialite) ? specialite : ''
  const vide = !examens.length && !file.data?.a_preciser.length
  return (
    <Cadre menus={
      <Menu libelle="Suivi" icone={ChartNoAxesColumn}>
        <MenuLigne icone={History} aide="Imprimer ou corriger" onClick={() => setFenetre('rendus')}>Résultats rendus</MenuLigne>
        <MenuLigne icone={ChartNoAxesColumn} aide="Paludisme, glycémie, MILDA, CDIP" onClick={() => setFenetre('suivi')}>Suivi du mois</MenuLigne>
      </Menu>
    }>
      <Contenu className="max-w-4xl!">
        <TitrePage titre="Examens à réaliser" sousTitre="Les demandes des médecins arrivent ici sans attendre.">
          {presentes.length > 1 && <Onglets libelle="Spécialité" actif={actif} changer={setSpecialite} onglets={[{ cle: '', libelle: 'Toutes' }, ...presentes.map((s) => ({ cle: s, libelle: s }))]} />}
        </TitrePage>
        <Carte className="overflow-hidden">
          <Resultat requete={file}>
            {({ a_preciser }) => vide ? <Vide icone={FlaskConical} titre="Aucun examen en attente">Vous êtes à jour.</Vide> : (
              <ul className="divide-y divide-trait">
                {!actif && a_preciser.map((v) => (
                  <li key={v.id_visite} className="px-5 py-4"><LignePatient patient={v.patient} detail={`Adressé par l'accueil · ${attente(v.date_heure_arrivee)} d'attente`}><Bouton variante="doux" taille="petit" onClick={() => setVisite(v)}>Préciser les examens</Bouton></LignePatient></li>
                ))}
                {examens.filter((e) => !actif || e.specialite_labo === actif).map((e) => (
                  <li key={e.id_examen} className="px-5 py-4">
                    <LignePatient patient={e.patient} detail={<><b className="text-encre">{e.type_examen}</b> · {attente(e.date_demande)} d'attente</>}>
                      {e.patient_exterieur && <Badge>Extérieur</Badge>}
                      <Bouton taille="petit" onClick={() => setExamen(e)}>Saisir le résultat</Bouton>
                    </LignePatient>
                  </li>
                ))}
              </ul>
            )}
          </Resultat>
        </Carte>
      </Contenu>
      <Rendus ouvert={fenetre === 'rendus'} fermer={() => setFenetre(null)} corriger={setExamen} />
      <SuiviMois ouvert={fenetre === 'suivi'} fermer={() => setFenetre(null)} />
      {visite && <PreciserExamens visite={visite} fermer={() => setVisite(null)} />}
      {examen && <SaisirResultat examen={examen} fermer={() => setExamen(null)} />}
    </Cadre>
  )
}
