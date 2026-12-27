import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, Banknote, ChartNoAxesColumn, FlaskConical, LogIn, Pill, ShieldCheck, Stethoscope, UsersRound } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Logo } from '../composants/Cadre'
import { Bouton, Choix, cx, Erreur, Squelette, Texte } from '../design-system/ui'
import { api } from '../lib/api'
import { useEnvoi, useFormulaire } from '../lib/outils'
import { useSession } from '../lib/session'

const ICONES = { ACCUEIL: UsersRound, MEDECIN: Stethoscope, LABORATOIRE: FlaskConical, PHARMACIE: Pill, CAISSE: Banknote, DIRECTION: ChartNoAxesColumn, ADMINISTRATION: ShieldCheck }

export default function Connexion() {
  const { ouvrir, expiree } = useSession()
  const options = useQuery({ queryKey: ['options'], queryFn: () => api.get('session/options/') })
  const [etape, setEtape] = useState(1)
  const [f, changer] = useFormulaire({ service: '', id_centre: null, code_service: '', identifiant: '', mot_de_passe: '' })
  const { charge, erreur, setErreur, envoyer } = useEnvoi()
  const service = options.data?.services.find((s) => s.code === f.service)
  const centre = f.id_centre ?? options.data?.centres[0]?.id

  const valider = async (e) => {
    e.preventDefault()
    if (etape === 1) { setErreur(null); setEtape(2); return }
    const session = await envoyer(() => api.post('session/connexion/', { ...f, id_centre: centre }))
    if (session) ouvrir(session)
  }
  const demo = async (code) => {
    const session = await envoyer(() => api.post('session/demo/', { service: code, id_centre: centre }))
    if (session) ouvrir(session)
  }

  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(20rem,2fr)_3fr]">
      <aside className="flex flex-col justify-between bg-accent-fort px-8 py-8 text-white max-lg:py-6 lg:px-12 lg:py-12">
        <div className="flex items-center gap-3"><Logo className="size-10 rounded-xl ring-1 ring-white/30" /><p className="font-bold">INP-HB</p></div>
        <div className="max-lg:mt-6">
          <p className="text-3xl leading-tight font-bold tracking-tight lg:text-[2.6rem]">Centres de Santé<br />de l'INP-HB</p>
          <p className="mt-4 max-w-sm text-white/85 max-lg:hidden">Un seul dossier par patient, suivi de l'accueil à la caisse, sur les sites Centre et Nord.</p>
        </div>
        <Link to="/avis" className="text-sm font-semibold text-white/90 underline-offset-4 hover:underline max-lg:mt-4">Patient ? Donnez votre avis, c'est anonyme</Link>
      </aside>

      <main className="flex flex-col justify-center px-5 py-10 sm:px-12 lg:px-20">
        <div className="mx-auto w-full max-w-xl">
          {expiree && <p role="status" className="mb-6 rounded-champ bg-attente-doux px-4 py-3 text-sm font-medium text-attente">Votre session est terminée. Identifiez-vous à nouveau.</p>}
          <h1 className="text-2xl font-bold tracking-tight">{etape === 1 ? 'Ouvrir un poste' : 'Qui prend le poste ?'}</h1>
          <p className="mt-1 mb-7 text-encre-2">{etape === 1 ? 'Choisissez votre service et saisissez son code commun.' : 'Vos actes seront enregistrés à votre nom.'}</p>

          <form onSubmit={valider} className="space-y-6">
            {etape === 1 ? (
              <>
                <fieldset>
                  <legend className="sr-only">Service</legend>
                  <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                    {options.isPending && Array.from({ length: 7 }, (_, i) => <Squelette key={i} className="h-23 rounded-carte" />)}
                    {options.data?.services.map((s) => {
                      const Icone = ICONES[s.code]
                      return (
                        <label key={s.code} className={cx('flex flex-col items-center gap-2.5 rounded-carte border border-trait bg-carte px-2 py-4 text-sm font-semibold shadow-carte transition focus-within:ring-2 focus-within:ring-accent hover:border-accent-trait has-checked:border-accent has-checked:bg-accent-doux has-checked:text-accent-fort')}>
                          <input type="radio" name="service" value={s.code} required checked={f.service === s.code} onChange={() => changer('service')(s.code)} className="sr-only" />
                          <Icone className="size-6 text-accent" strokeWidth={1.7} aria-hidden />{s.libelle}
                        </label>
                      )
                    })}
                  </div>
                </fieldset>
                {!service?.multi_centres && options.data && <Choix libelle="Centre" colonnes="grid-cols-2" options={options.data.centres.map((c) => ({ valeur: c.id, libelle: c.nom }))} valeur={centre} changer={changer('id_centre')} />}
                <Texte libelle="Code du service" type="password" requis valeur={f.code_service} changer={changer('code_service')} autoComplete="off" aide="Le même pour toute l'équipe, transmis par votre responsable." />
                <Bouton type="submit" taille="grand" className="w-full" disabled={!f.service}>Continuer <ArrowRight className="size-5" aria-hidden /></Bouton>
              </>
            ) : (
              <>
                <div className="flex items-center justify-between rounded-carte border border-accent-trait bg-accent-doux/60 px-4 py-2.5">
                  <p className="text-sm font-semibold text-accent-fort">{service.libelle}{!service.multi_centres && ` · ${options.data.centres.find((c) => c.id === centre)?.nom}`}</p>
                  <Bouton variante="discret" taille="petit" icone={ArrowLeft} onClick={() => { setEtape(1); setErreur(null) }}>Changer</Bouton>
                </div>
                <Texte libelle="Votre identifiant" requis autoFocus valeur={f.identifiant} changer={changer('identifiant')} autoComplete="username" autoCapitalize="none" />
                <Texte libelle="Votre mot de passe" type="password" requis valeur={f.mot_de_passe} changer={changer('mot_de_passe')} autoComplete="current-password" />
                <Bouton type="submit" taille="grand" className="w-full" icone={LogIn} charge={charge}>Se connecter</Bouton>
              </>
            )}
            <Erreur erreur={erreur || options.error} />
          </form>

          {options.data?.demo && (
            <section aria-label="Démonstration" className="mt-10 border-t border-trait pt-6">
              <p className="mb-3 text-sm text-encre-2"><b className="text-encre">Démonstration.</b> Entrez en un clic avec un compte fictif :</p>
              <div className="flex flex-wrap gap-2">
                {options.data.services.map((s) => <Bouton key={s.code} variante="doux" taille="petit" disabled={charge} onClick={() => demo(s.code)}>{s.libelle}</Bouton>)}
              </div>
            </section>
          )}
        </div>
      </main>
    </div>
  )
}
