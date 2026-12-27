import { useQuery } from '@tanstack/react-query'
import { KeyRound, Pencil, Search, Trash2, UserPlus, UsersRound } from 'lucide-react'
import { useState } from 'react'
import { TitrePage } from '../../composants/Cadre'
import { Badge, Bouton, BoutonIcone, Carte, Case, Confirmation, Erreur, Fenetre, Liste, Resultat, Tableau, Texte, useMessage, Vide } from '../../design-system/ui'
import { api } from '../../lib/api'
import { sansAccent } from '../../lib/format'
import { useEnvoi, useFormulaire, useRafraichir } from '../../lib/outils'
import { useListes, useSession } from '../../lib/session'

const useServices = () => useQuery({ queryKey: ['options'], queryFn: () => api.get('session/options/'), staleTime: Infinity }).data?.services || []

function Compte({ compte, fermer }) {
  const services = useServices()
  const listes = useListes()
  const { session } = useSession()
  const soi = compte.id_utilisateur === session.agent.id
  const [f, changer] = useFormulaire({ nom_complet: '', identifiant_connexion: '', service: '', specialite: '', statut_compte: 'ACTIF', ...compte, mot_de_passe: '', id_centre: compte.id_centre ?? '' })
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  const valider = (e) => {
    e.preventDefault()
    const { nom_complet, identifiant_connexion, service, specialite, statut_compte, mot_de_passe } = f
    const corps = { nom_complet, identifiant_connexion, service, specialite: service === 'MEDECIN' ? specialite : '', statut_compte, id_centre: f.id_centre === '' ? null : Number(f.id_centre), ...(mot_de_passe && { mot_de_passe }) }
    envoyer(async () => {
      await (compte.id_utilisateur ? api.patch(`administration/utilisateurs/${compte.id_utilisateur}/`, corps) : api.post('administration/utilisateurs/', corps))
      message(compte.id_utilisateur ? 'Compte mis à jour' : 'Compte créé')
      await rafraichir('comptes')
      fermer()
    })
  }
  return (
    <Fenetre ouvert fermer={fermer} protege titre={compte.id_utilisateur ? compte.nom_complet : 'Nouveau compte'} pied={<Bouton type="submit" form="compte" charge={charge}>Enregistrer</Bouton>}>
      <form id="compte" onSubmit={valider} className="grid gap-4 px-6 py-5 sm:grid-cols-2">
        <Texte libelle="Nom complet" requis valeur={f.nom_complet} changer={changer('nom_complet')} maxLength={150} />
        <Texte libelle="Identifiant" requis valeur={f.identifiant_connexion} changer={changer('identifiant_connexion')} autoCapitalize="none" autoComplete="off" placeholder="prenom.nom" />
        <Liste libelle="Service" requis disabled={soi} valeur={f.service} changer={changer('service')} options={services.map((s) => ({ valeur: s.code, libelle: s.libelle }))} />
        <Liste libelle="Centre" vide="Les deux centres" valeur={f.id_centre} changer={changer('id_centre')} options={(listes.centres || []).map((c) => ({ valeur: c.id, libelle: c.nom }))} />
        {f.service === 'MEDECIN' && <Liste libelle="Spécialité" requis valeur={f.specialite} changer={changer('specialite')} options={listes.specialites_medicales} />}
        <Texte libelle={compte.id_utilisateur ? 'Nouveau mot de passe' : 'Mot de passe provisoire'} type="password" requis={!compte.id_utilisateur} minLength={8} valeur={f.mot_de_passe} changer={changer('mot_de_passe')} autoComplete="new-password" aide={compte.id_utilisateur ? 'Laissez vide pour ne pas le changer.' : '8 caractères minimum'} />
        {compte.id_utilisateur && !soi && <Case className="sm:col-span-2" libelle="Compte actif" aide="Désactiver un compte ferme aussitôt ses sessions." valeur={f.statut_compte === 'ACTIF'} changer={(v) => changer('statut_compte')(v ? 'ACTIF' : 'INACTIF')} />}
        <Erreur erreur={erreur} className="sm:col-span-2" />
      </form>
    </Fenetre>
  )
}

export default function Comptes() {
  const services = useServices()
  const { session } = useSession()
  const requete = useQuery({ queryKey: ['comptes'], queryFn: () => api.get('administration/utilisateurs/') })
  const [compte, setCompte] = useState(null)
  const [aSupprimer, setASupprimer] = useState(null)
  const [texte, setTexte] = useState('')
  const { charge, erreur, setErreur, envoyer } = useEnvoi()
  const message = useMessage()
  const rafraichir = useRafraichir()
  const nomService = (c) => services.find((s) => s.code === c)?.libelle || c
  const visibles = (requete.data || []).filter((c) => sansAccent(`${c.nom_complet} ${c.identifiant_connexion} ${nomService(c.service)} ${c.specialite}`).includes(sansAccent(texte)))
  return (
    <>
      <TitrePage titre="Utilisateurs">
        <div className="flex flex-wrap gap-3">
          <div className="relative"><Search className="absolute top-3.5 left-3.5 size-4 text-encre-3" aria-hidden /><input type="search" aria-label="Filtrer" className="champ w-64! pl-10" placeholder="Nom, service..." value={texte} onChange={(e) => setTexte(e.target.value)} /></div>
          <Bouton icone={UserPlus} onClick={() => setCompte({})}>Nouveau compte</Bouton>
        </div>
      </TitrePage>
      <Carte className="overflow-hidden">
        <Resultat requete={requete}>
          {() => visibles.length ? (
            <Tableau colonnes={['Nom', 'Identifiant', 'Service', 'Centre', 'État', '']}>
              {visibles.map((c) => (
                <tr key={c.id_utilisateur}>
                  <td className="font-semibold">{c.nom_complet}</td><td>{c.identifiant_connexion}</td>
                  <td>{nomService(c.service)}{c.specialite && <span className="text-encre-3"> · {c.specialite}</span>}</td><td>{c.centre || 'Les deux centres'}</td>
                  <td><Badge point ton={c.statut_compte === 'ACTIF' ? 'succes' : 'neutre'}>{c.statut_compte === 'ACTIF' ? 'Actif' : 'Désactivé'}</Badge></td>
                  <td className="py-1!"><div className="flex justify-end"><BoutonIcone icone={Pencil} libelle={`Modifier ${c.nom_complet}`} onClick={() => setCompte(c)} /><BoutonIcone icone={Trash2} libelle={`Supprimer ${c.nom_complet}`} disabled={c.id_utilisateur === session.agent.id} onClick={() => { setErreur(null); setASupprimer(c) }} /></div></td>
                </tr>
              ))}
            </Tableau>
          ) : <Vide icone={UsersRound} titre="Aucun compte trouvé" />}
        </Resultat>
      </Carte>
      {compte && <Compte compte={compte} fermer={() => setCompte(null)} />}
      <Confirmation ouvert={!!aSupprimer} fermer={() => setASupprimer(null)} titre="Supprimer ce compte ?" action="Supprimer" danger charge={charge} erreur={erreur}
        onConfirmer={() => envoyer(async () => { await api.supprimer(`administration/utilisateurs/${aSupprimer.id_utilisateur}/`); message('Compte supprimé'); await rafraichir('comptes'); setASupprimer(null) })}>
        <p><b className="text-encre">{aSupprimer?.nom_complet}</b> ne pourra plus se connecter. Les actes déjà enregistrés garderont son nom.</p>
      </Confirmation>
    </>
  )
}

export function CodesServices() {
  const services = useServices()
  const [service, setService] = useState(null)
  const [code, setCode] = useState('')
  const { charge, erreur, envoyer } = useEnvoi()
  const message = useMessage()
  const fermer = () => { setService(null); setCode('') }
  return (
    <>
      <TitrePage titre="Codes des services" sousTitre="Chaque équipe partage un code pour ouvrir son poste. Changez-le lorsqu'un agent quitte le service." />
      <Carte><ul className="divide-y divide-trait">{services.map((s) => <li key={s.code} className="flex items-center gap-4 px-5 py-3.5"><KeyRound className="size-5 text-encre-3" aria-hidden /><p className="flex-1 font-semibold">{s.libelle}</p><Bouton variante="secondaire" taille="petit" onClick={() => setService(s)}>Changer le code</Bouton></li>)}</ul></Carte>
      {service && (
        <Fenetre ouvert fermer={fermer} taille="petit" titre={`Code du service ${service.libelle}`} pied={<Bouton type="submit" form="code" charge={charge}>Enregistrer</Bouton>}>
          <form id="code" className="space-y-4 px-6 py-5" onSubmit={(e) => { e.preventDefault(); envoyer(async () => { await api.post(`administration/services/${service.code}/code/`, { code_service: code }); message('Code du service modifié'); fermer() }) }}>
            <Texte libelle="Nouveau code" requis minLength={6} valeur={code} changer={setCode} autoComplete="off" aide="6 caractères minimum. Notez-le : il ne sera plus affiché." />
            <Erreur erreur={erreur} />
          </form>
        </Fenetre>
      )}
    </>
  )
}
