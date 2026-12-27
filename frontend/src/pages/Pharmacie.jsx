import { useQuery } from '@tanstack/react-query'
import { ChartNoAxesColumn, History, PackageCheck, PackageOpen, Pill } from 'lucide-react'
import { useState } from 'react'
import { Cadre, Contenu, TitrePage } from '../composants/Cadre'
import { LignePatient } from '../composants/Patient'
import { Badge, Bouton, Carte, Erreur, Fenetre, Menu, MenuLigne, Resultat, Tableau, useMessage, Vide } from '../design-system/ui'
import { api } from '../lib/api'
import { attente, heure, identite, jourHeure, nombre, nomPatient } from '../lib/format'
import { useEnvoi, useRafraichir } from '../lib/outils'
import { useFile } from '../lib/session'

const etat = (l) => !l.date_delivrance ? ['attente', 'À servir'] : l.quantite_delivree === l.quantite_prescrite ? ['succes', 'Délivré'] : l.quantite_delivree ? ['info', 'Partiel'] : ['alerte', 'Non disponible']

function Delivrer({ ordonnance, fermer }) {
  // Quantité prescrite proposée d'office ; l'agent ne corrige que ce qui manque.
  const [quantites, setQuantites] = useState(() => Object.fromEntries(ordonnance.lignes.map((l) => [l.id_medicament, String(l.date_delivrance ? l.quantite_delivree : l.quantite_prescrite)])))
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  const poser = (id, v) => setQuantites((q) => ({ ...q, [id]: v }))
  const valider = async (e) => {
    e.preventDefault()
    const ok = await envoyer(() => api.post(`pharmacie/ordonnances/${ordonnance.id_consultation}/delivrer/`, {
      lignes: ordonnance.lignes.map((l) => ({ id_medicament: l.id_medicament, quantite_delivree: Number(quantites[l.id_medicament]) })),
    }))
    if (!ok) return
    message('Délivrance enregistrée')
    rafraichir('file-pharmacie', 'historique-pharmacie', 'plus-delivres')
    fermer()
  }
  return (
    <Fenetre ouvert fermer={fermer} protege taille="large" titre={nomPatient(ordonnance.patient)} sousTitre={`${identite(ordonnance.patient)} · n° ${ordonnance.numero_ordre} · prescrit par ${ordonnance.prescripteur} à ${heure(ordonnance.date_consultation)}`}
      pied={<Bouton type="submit" form="delivrance" icone={PackageCheck} charge={charge}>Valider la délivrance</Bouton>}>
      <form id="delivrance" onSubmit={valider} className="px-6 py-5">
        <ul className="space-y-3">
          {ordonnance.lignes.map((l) => {
            const complet = l.date_delivrance && l.quantite_delivree === l.quantite_prescrite
            return (
              <li key={l.id_medicament} className="grid items-center gap-4 rounded-carte border border-trait p-4 sm:grid-cols-[1fr_auto]">
                <div>
                  <p className="font-bold">{l.medicament} <span className="font-medium text-encre-2">{l.forme_dosage}</span></p>
                  <p className="mt-1 text-sm">{l.posologie}{l.duree && `, pendant ${l.duree}`}</p>
                  <p className="mt-1 text-xs text-encre-3">Voie {l.voie_administration.toLowerCase()} · {l.reference_api ? `Référence stock ${l.reference_api}` : 'Sans référence stock'}</p>
                </div>
                {complet ? <Badge ton="succes">Délivré en totalité</Badge> : (
                  <div className="flex items-end gap-2">
                    <label className="text-sm font-semibold">Quantité délivrée
                      <span className="mt-1.5 flex items-center gap-2 font-normal text-encre-2">
                        <input type="number" required min={l.quantite_delivree} max={l.quantite_prescrite} value={quantites[l.id_medicament]} onChange={(e) => poser(l.id_medicament, e.target.value)} className="champ w-24! text-center font-bold" /> sur {l.quantite_prescrite}
                      </span>
                    </label>
                    {!l.quantite_delivree && <Bouton variante="danger-doux" taille="petit" className="mb-1" onClick={() => poser(l.id_medicament, '0')}>Non disponible</Bouton>}
                  </div>
                )}
              </li>
            )
          })}
        </ul>
        <Erreur erreur={erreur} className="mt-4" />
      </form>
    </Fenetre>
  )
}

function Historique({ mode, fermer, ouvrir }) {
  const requete = useQuery({ queryKey: ['historique-pharmacie', mode], queryFn: () => api.get('pharmacie/historique/', { a_completer: mode === 'completer' ? 1 : '' }), enabled: !!mode })
  return (
    <Fenetre ouvert={!!mode} fermer={fermer} tiroir titre={mode === 'completer' ? 'Délivrances à compléter' : 'Ordonnances servies'}>
      <Resultat requete={requete} vide={<Vide icone={PackageOpen} titre="Aucune ordonnance" />}>
        {(liste) => (
          <ul className="divide-y divide-trait">
            {liste.map((o) => (
              <li key={o.id_consultation} className="px-6 py-4">
                <LignePatient patient={o.patient} detail={`${jourHeure(o.date_consultation)} · n° ${o.numero_ordre}`}>{o.lignes.some((l) => l.quantite_delivree < l.quantite_prescrite) && <Bouton variante="doux" taille="petit" onClick={() => ouvrir(o)}>Compléter</Bouton>}</LignePatient>
                <ul className="mt-3 space-y-1.5 pl-14 text-sm">{o.lignes.map((l) => <li key={l.id_medicament} className="flex items-center justify-between gap-3"><span>{l.medicament} : {l.quantite_delivree} sur {l.quantite_prescrite}</span><Badge ton={etat(l)[0]}>{etat(l)[1]}</Badge></li>)}</ul>
              </li>
            ))}
          </ul>
        )}
      </Resultat>
    </Fenetre>
  )
}

function PlusDelivres({ ouvert, fermer }) {
  const requete = useQuery({ queryKey: ['plus-delivres'], queryFn: () => api.get('pharmacie/plus-delivres/'), enabled: ouvert })
  return (
    <Fenetre ouvert={ouvert} fermer={fermer} taille="large" titre="Médicaments les plus délivrés" sousTitre="Depuis le début du mois">
      <Resultat requete={requete} vide={<Vide icone={Pill} titre="Aucune délivrance ce mois-ci" />}>
        {(l) => <Tableau colonnes={['Médicament', 'Référence stock', { titre: 'Ordonnances', droite: true }, { titre: 'Quantité', droite: true }]}>{l.map((m) => <tr key={m.medicament + m.forme_dosage}><td><b>{m.medicament}</b> <span className="text-encre-2">{m.forme_dosage}</span></td><td>{m.reference_api || 'Aucune'}</td><td className="text-right">{nombre(m.ordonnances)}</td><td className="text-right font-bold">{nombre(m.quantite)}</td></tr>)}</Tableau>}
      </Resultat>
    </Fenetre>
  )
}

export default function Pharmacie() {
  const file = useFile('file-pharmacie', 'pharmacie/file/')
  const [ordonnance, setOrdonnance] = useState(null)
  const [fenetre, setFenetre] = useState(null)
  return (
    <Cadre menus={
      <Menu libelle="Suivi" icone={History}>
        <MenuLigne icone={History} onClick={() => setFenetre('servies')}>Ordonnances servies</MenuLigne>
        <MenuLigne icone={PackageOpen} aide="Quantités manquantes" onClick={() => setFenetre('completer')}>Délivrances à compléter</MenuLigne>
        <MenuLigne icone={ChartNoAxesColumn} onClick={() => setFenetre('plus')}>Médicaments les plus délivrés</MenuLigne>
      </Menu>
    }>
      <Contenu className="max-w-4xl!">
        <TitrePage titre="Ordonnances à servir" sousTitre="Elles arrivent dès que le médecin valide." />
        <Carte className="overflow-hidden">
          <Resultat requete={file} vide={<Vide icone={Pill} titre="Aucune ordonnance en attente">Vous êtes à jour.</Vide>}>
            {(liste) => (
              <ul className="divide-y divide-trait">
                {liste.map((o) => (
                  <li key={o.id_consultation} className="px-5 py-4">
                    <LignePatient patient={o.patient} detail={o.lignes.map((l) => l.medicament).join(', ')}>
                      <span className="text-xs text-encre-3 max-sm:hidden">{attente(o.date_consultation)}</span>
                      <Bouton taille="petit" onClick={() => setOrdonnance(o)}>Servir</Bouton>
                    </LignePatient>
                  </li>
                ))}
              </ul>
            )}
          </Resultat>
        </Carte>
      </Contenu>
      <Historique mode={['servies', 'completer'].includes(fenetre) ? fenetre : null} fermer={() => setFenetre(null)} ouvrir={setOrdonnance} />
      <PlusDelivres ouvert={fenetre === 'plus'} fermer={() => setFenetre(null)} />
      {ordonnance && <Delivrer ordonnance={ordonnance} fermer={() => setOrdonnance(null)} />}
    </Cadre>
  )
}
