/* Composants de base. Les écrans assemblent ces pièces, ils n'en réinventent pas. */
import { ChevronDown, CircleHelp, Search, X } from 'lucide-react'
import { createContext, useCallback, useContext, useEffect, useId, useMemo, useRef, useState } from 'react'
import { sansAccent } from '../lib/format'

export const cx = (...classes) => classes.filter(Boolean).join(' ')

/* --- Boutons ------------------------------------------------------------- */

const VARIANTES = {
  principal: 'bg-accent text-white hover:bg-accent-fort shadow-sm',
  secondaire: 'bg-carte text-encre border border-trait-fort hover:bg-creux',
  doux: 'bg-accent-doux text-accent-fort hover:bg-accent-trait/60',
  discret: 'text-encre-2 hover:bg-creux hover:text-encre',
  danger: 'bg-alerte text-white hover:bg-alerte/90',
  'danger-doux': 'text-alerte hover:bg-alerte-doux',
}
const TAILLES = { petit: 'h-9 px-3 text-sm gap-1.5', normal: 'h-11 px-4.5 text-[0.9375rem] gap-2', grand: 'h-14 px-7 text-base gap-2.5' }

export function Bouton({ variante = 'principal', taille = 'normal', icone: Icone, charge, children, className, ...props }) {
  return (
    <button
      type="button"
      {...props}
      disabled={props.disabled || charge}
      className={cx(
        'inline-flex shrink-0 items-center justify-center rounded-champ font-semibold whitespace-nowrap transition active:scale-[0.985] disabled:pointer-events-none disabled:opacity-55',
        VARIANTES[variante], TAILLES[taille], className,
      )}
    >
      {charge ? <span className="size-4 animate-spin rounded-full border-2 border-current border-r-transparent" aria-hidden /> : Icone && <Icone className="size-[1.15em] shrink-0" aria-hidden />}
      {children}
    </button>
  )
}

export function BoutonIcone({ icone: Icone, libelle, className, ...props }) {
  return (
    <button type="button" aria-label={libelle} title={libelle} {...props}
      className={cx('grid size-10 shrink-0 place-items-center rounded-champ text-encre-2 transition hover:bg-creux hover:text-encre disabled:opacity-40', className)}>
      <Icone className="size-5" aria-hidden />
    </button>
  )
}

/* --- Badges -------------------------------------------------------------- */

const TONS = {
  neutre: 'bg-neutre-doux text-neutre', accent: 'bg-accent-doux text-accent-fort', info: 'bg-info-doux text-info',
  attente: 'bg-attente-doux text-attente', succes: 'bg-succes-doux text-succes', alerte: 'bg-alerte-doux text-alerte',
  violet: 'bg-violet-doux text-violet',
}
export function Badge({ ton = 'neutre', point, children, className }) {
  return (
    <span className={cx('inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold whitespace-nowrap', TONS[ton], className)}>
      {point && <span className="size-1.5 rounded-full bg-current" aria-hidden />}
      {children}
    </span>
  )
}

const TON_STATUT = {
  EN_ATTENTE: 'attente', EN_COURS: 'info', ATTENTE_RESULTATS: 'violet', RESULTATS_PRETS: 'accent', A_LA_CAISSE: 'info',
  TERMINEE: 'succes', ANNULEE: 'neutre',
}
export const BadgeStatut = ({ visite }) => <Badge point ton={TON_STATUT[visite.statut_visite]}>{visite.statut_libelle}</Badge>

/* --- Surfaces ------------------------------------------------------------ */

export const Carte = ({ className, as: Balise = 'div', ...props }) => (
  <Balise {...props} className={cx('rounded-carte border border-trait bg-carte shadow-carte', className)} />
)

export const Squelette = ({ className }) => <div className={cx('squelette', className)} aria-hidden />

export function SqueletteListe({ lignes = 4 }) {
  return (
    <div role="status" aria-label="Chargement" className="divide-y divide-trait">
      {Array.from({ length: lignes }, (_, i) => (
        <div key={i} className="flex items-center gap-4 px-5 py-4">
          <Squelette className="size-10 rounded-full" />
          <div className="flex-1 space-y-2"><Squelette className="h-4 w-2/5" /><Squelette className="h-3 w-1/4" /></div>
          <Squelette className="h-6 w-20 rounded-full" />
        </div>
      ))}
    </div>
  )
}

export function Vide({ icone: Icone, titre, children, action, compact }) {
  return (
    <div className={cx('flex flex-col items-center px-6 text-center', compact ? 'py-8' : 'py-16')}>
      {Icone && <span className="mb-4 grid size-14 place-items-center rounded-2xl bg-accent-doux text-accent"><Icone className="size-6.5" strokeWidth={1.7} aria-hidden /></span>}
      <p className="font-semibold">{titre}</p>
      {children && <p className="mt-1 max-w-sm text-sm text-encre-2">{children}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function Erreur({ erreur, className }) {
  if (!erreur) return null
  return <p role="alert" className={cx('rounded-champ bg-alerte-doux px-4 py-3 text-sm font-medium text-alerte', className)}>{erreur.message || String(erreur)}</p>
}

/** Affiche squelette, erreur, état vide ou contenu d'une requête. */
export function Resultat({ requete, vide, squelette, children }) {
  if (requete.isPending) return squelette || <SqueletteListe />
  if (requete.isError && !requete.data) return <div className="p-5"><Erreur erreur={requete.error} /></div>
  if (vide && (Array.isArray(requete.data) ? !requete.data.length : !requete.data)) return vide
  return children(requete.data)
}

/* --- Fenêtres (élément <dialog> : focus, Échap et arrière-plan gérés par le navigateur) --- */

const LARGEURS = { petit: 'max-w-md', moyen: 'max-w-2xl', large: 'max-w-4xl', tres_large: 'max-w-6xl' }

/** `protege` : demande confirmation avant de fermer si quelque chose a été saisi. */
export function Fenetre({ ouvert, fermer, titre, sousTitre, taille = 'moyen', tiroir, protege, pied, children }) {
  const ref = useRef(null)
  const saisi = useRef(false)
  const [confirmer, setConfirmer] = useState(false)
  const [monte, setMonte] = useState(ouvert)
  const idTitre = useId()
  if (ouvert && !monte) setMonte(true)

  useEffect(() => {
    const dialogue = ref.current
    if (!dialogue) return
    if (ouvert && !dialogue.open) {
      saisi.current = false
      dialogue.showModal()
    } else if (!ouvert && dialogue.open) {
      dialogue.close()
      setConfirmer(false)
      const attente = setTimeout(() => setMonte(false), 280)
      return () => clearTimeout(attente)
    }
  }, [ouvert, monte])

  if (!monte) return null
  const demander = () => (protege && saisi.current ? setConfirmer(true) : fermer())

  return (
    <dialog
      ref={ref}
      aria-labelledby={idTitre}
      onCancel={(e) => { if (e.target !== ref.current) return; e.preventDefault(); demander() }}
      onMouseDown={(e) => { if (e.target === ref.current) demander() }}
      onInput={() => { saisi.current = true }}
      className={cx(
        'fenetre bg-carte text-encre shadow-flottant',
        tiroir
          ? cx('fenetre-tiroir mr-0 ml-auto h-dvh max-h-dvh w-full', LARGEURS[taille])
          : cx('fenetre-centre m-auto max-h-[min(92dvh,60rem)] w-[calc(100%-2rem)] rounded-carte', LARGEURS[taille]),
      )}
    >
      <div className={cx('flex flex-col', tiroir ? 'h-full' : 'max-h-[min(92dvh,60rem)]')}>
        <header className="flex items-start gap-4 border-b border-trait px-6 py-5">
          <div className="min-w-0 flex-1">
            <h2 id={idTitre} className="text-lg font-bold tracking-tight">{titre}</h2>
            {sousTitre && <div className="mt-0.5 text-sm text-encre-2">{sousTitre}</div>}
          </div>
          <BoutonIcone icone={X} libelle="Fermer" onClick={demander} className="-my-1 -mr-2" />
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain">{children}</div>
        {confirmer ? (
          <footer role="alertdialog" aria-label="Fermer sans enregistrer" className="apparition flex flex-wrap items-center gap-3 border-t border-trait bg-attente-doux px-6 py-4">
            <p className="flex-1 text-sm font-semibold text-attente">Fermer sans enregistrer votre saisie ?</p>
            <Bouton variante="secondaire" taille="petit" autoFocus onClick={() => setConfirmer(false)}>Continuer la saisie</Bouton>
            <Bouton variante="danger" taille="petit" onClick={fermer}>Fermer sans enregistrer</Bouton>
          </footer>
        ) : pied && <footer className="flex flex-wrap items-center justify-end gap-3 border-t border-trait px-6 py-4">{pied}</footer>}
      </div>
    </dialog>
  )
}

export function Confirmation({ ouvert, fermer, titre, children, action, danger, charge, onConfirmer, erreur }) {
  return (
    <Fenetre ouvert={ouvert} fermer={fermer} titre={titre} taille="petit" pied={<>
      <Bouton variante="secondaire" onClick={fermer}>Annuler</Bouton>
      <Bouton variante={danger ? 'danger' : 'principal'} charge={charge} onClick={onConfirmer}>{action}</Bouton>
    </>}>
      <div className="space-y-4 px-6 py-5 text-[0.9375rem] text-encre-2">{children}<Erreur erreur={erreur} /></div>
    </Fenetre>
  )
}

/* --- Menu déroulant ------------------------------------------------------ */

export function Menu({ libelle, icone: Icone, badge, children, droite, ariaLabel, compact }) {
  const [ouvert, setOuvert] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    if (!ouvert) return
    const dehors = (e) => { if (!ref.current?.contains(e.target)) setOuvert(false) }
    document.addEventListener('pointerdown', dehors)
    return () => document.removeEventListener('pointerdown', dehors)
  }, [ouvert])

  const clavier = (e) => {
    if (e.key === 'Escape') { setOuvert(false); ref.current.querySelector('button').focus() }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
    e.preventDefault()
    if (!ouvert) return setOuvert(true)
    const lignes = [...ref.current.querySelectorAll('[role=menuitem]')]
    const suivant = lignes.indexOf(document.activeElement) + (e.key === 'ArrowDown' ? 1 : -1)
    lignes[(suivant + lignes.length) % lignes.length]?.focus()
  }

  return (
    <div className="relative" ref={ref} onKeyDown={clavier}>
      <button type="button" aria-haspopup="menu" aria-expanded={ouvert} aria-label={ariaLabel} onClick={() => setOuvert((o) => !o)}
        className={cx('flex h-10 items-center gap-2 rounded-champ px-3 text-sm font-semibold transition', ouvert ? 'bg-creux text-encre' : 'text-encre-2 hover:bg-creux hover:text-encre')}>
        {Icone && <Icone className="size-4.5" aria-hidden />}
        <span className={cx(compact ? 'max-md:sr-only' : 'max-sm:sr-only')}>{libelle}</span>
        {badge > 0 && <span className="grid h-5 min-w-5 place-items-center rounded-full bg-accent px-1.5 text-xs text-white">{badge}</span>}
        <ChevronDown className={cx('size-4 transition-transform duration-200', ouvert && 'rotate-180')} aria-hidden />
      </button>
      {ouvert && (
        <div role="menu" onClick={(e) => e.target.closest('[role=menuitem]') && setOuvert(false)}
          className={cx('apparition absolute top-full z-40 mt-2 min-w-64 rounded-carte border border-trait bg-carte p-1.5 shadow-flottant', droite ? 'right-0' : 'left-0')}>
          {children}
        </div>
      )}
    </div>
  )
}

export function MenuLigne({ icone: Icone, children, badge, aide, danger, ...props }) {
  return (
    <button type="button" role="menuitem" {...props}
      className={cx('flex w-full items-center gap-3 rounded-champ px-3 py-2.5 text-left text-sm font-medium transition focus-visible:outline-offset-[-2px]', danger ? 'text-alerte hover:bg-alerte-doux' : 'hover:bg-creux')}>
      {Icone && <Icone className="size-4.5 shrink-0 text-encre-3" aria-hidden />}
      <span className="flex-1">{children}{aide && <span className="block text-xs font-normal text-encre-3">{aide}</span>}</span>
      {badge > 0 && <Badge ton="accent">{badge}</Badge>}
    </button>
  )
}

/* --- Formulaires --------------------------------------------------------- */

export function Infobulle({ texte }) {
  const id = useId()
  return (
    <span className="group relative inline-flex">
      <button type="button" aria-label="Aide" aria-describedby={id} className="rounded-full text-encre-3 hover:text-accent"><CircleHelp className="size-4" aria-hidden /></button>
      <span id={id} role="tooltip" className="pointer-events-none invisible absolute bottom-full left-1/2 z-50 mb-2 w-60 -translate-x-1/2 rounded-champ bg-encre px-3 py-2 text-xs leading-relaxed font-medium text-white opacity-0 shadow-flottant transition group-focus-within:visible group-focus-within:opacity-100 group-hover:visible group-hover:opacity-100">{texte}</span>
    </span>
  )
}

/** Étiquette + champ. `children` reçoit l'identifiant à poser sur le champ. */
export function Champ({ libelle, requis, aide, infobulle, className, children }) {
  const id = useId()
  return (
    <div className={className}>
      <div className="mb-1.5 flex items-center gap-1.5">
        <label htmlFor={id} className="text-sm font-semibold">{libelle}{requis && <span className="text-alerte" aria-hidden> *</span>}</label>
        {infobulle && <Infobulle texte={infobulle} />}
      </div>
      {children(id)}
      {aide && <p className="mt-1.5 text-xs text-encre-3">{aide}</p>}
    </div>
  )
}

export function Texte({ libelle, requis, aide, infobulle, className, valeur, changer, lignes, ...props }) {
  const Balise = lignes ? 'textarea' : 'input'
  return (
    <Champ {...{ libelle, requis, aide, infobulle, className }}>
      {(id) => <Balise id={id} required={requis} value={valeur ?? ''} rows={lignes} onChange={(e) => changer(e.target.value)} className={cx('champ', lignes && 'resize-y leading-relaxed')} {...props} />}
    </Champ>
  )
}

const enOption = (o) => (typeof o === 'string' ? { valeur: o, libelle: o } : o)
export function Liste({ libelle, requis, aide, infobulle, className, valeur, changer, options = [], vide = 'Choisir...', ...props }) {
  return (
    <Champ {...{ libelle, requis, aide, infobulle, className }}>
      {(id) => (
        <select id={id} required={requis} value={valeur ?? ''} onChange={(e) => changer(e.target.value)} className="champ" {...props}>
          {vide !== null && <option value="">{vide}</option>}
          {options.map(enOption).map((o) => <option key={o.valeur} value={o.valeur}>{o.libelle}</option>)}
        </select>
      )}
    </Champ>
  )
}

export function Case({ libelle, valeur, changer, className, aide }) {
  return (
    <label className={cx('flex items-start gap-3 rounded-champ border border-trait px-3.5 py-3 text-sm font-medium transition hover:border-trait-fort has-checked:border-accent-trait has-checked:bg-accent-doux/60', className)}>
      <input type="checkbox" checked={!!valeur} onChange={(e) => changer(e.target.checked)} className="mt-0.5 size-4 accent-accent" />
      <span>{libelle}{aide && <span className="block text-xs font-normal text-encre-3">{aide}</span>}</span>
    </label>
  )
}

/** Choix visibles d'un coup d'œil (2 à 5 options), avec aide éventuelle au survol. */
export function Choix({ libelle, requis, options, valeur, changer, className, colonnes }) {
  const nom = useId()
  return (
    <fieldset className={className}>
      <legend className="mb-1.5 text-sm font-semibold">{libelle}{requis && <span className="text-alerte" aria-hidden> *</span>}</legend>
      <div className={cx('grid gap-2', colonnes || 'sm:grid-cols-3')}>
        {options.map(enOption).map((o) => (
          <div key={o.valeur} className="flex items-center gap-2 rounded-champ border border-trait-fort bg-carte pr-3 transition focus-within:border-accent hover:border-encre-3 has-checked:border-accent has-checked:bg-accent-doux/60">
            <label className="flex flex-1 items-center gap-2.5 py-2.5 pl-3 text-sm font-semibold">
              <input type="radio" name={nom} value={o.valeur} checked={valeur === o.valeur} onChange={() => changer(o.valeur)} className="size-4 accent-accent" />
              {o.libelle}
            </label>
            {o.aide && <Infobulle texte={o.aide} />}
          </div>
        ))}
      </div>
    </fieldset>
  )
}

/** Champ de recherche dans une longue liste (médicaments, examens). */
export function ChoixRecherche({ libelle, options, choisir, invite = 'Rechercher...' }) {
  const [texte, setTexte] = useState('')
  const [ouvert, setOuvert] = useState(false)
  const [actif, setActif] = useState(0)
  const idListe = useId()
  const filtres = useMemo(() => {
    const mots = sansAccent(texte).split(/\s+/).filter(Boolean)
    return options.filter((o) => mots.every((m) => sansAccent(`${o.libelle} ${o.detail || ''}`).includes(m))).slice(0, 30)
  }, [texte, options])
  const prendre = (o) => { if (o) { choisir(o); setTexte(''); setActif(0); setOuvert(false) } }
  return (
    <Champ libelle={libelle}>
      {(id) => (
        <div className="relative">
          <Search className="pointer-events-none absolute top-3.5 left-3.5 size-4 text-encre-3" aria-hidden />
          <input id={id} role="combobox" aria-expanded={ouvert} aria-controls={idListe} aria-autocomplete="list" autoComplete="off"
            aria-activedescendant={ouvert && filtres[actif] ? `${idListe}-${actif}` : undefined}
            className="champ pl-10" placeholder={invite} value={texte}
            onChange={(e) => { setTexte(e.target.value); setOuvert(true); setActif(0) }}
            onFocus={() => setOuvert(true)} onClick={() => setOuvert(true)} onBlur={() => setOuvert(false)}
            onKeyDown={(e) => {
              if (e.key === 'ArrowDown') { e.preventDefault(); setOuvert(true); setActif((a) => Math.min(a + 1, filtres.length - 1)) }
              else if (e.key === 'ArrowUp') { e.preventDefault(); setActif((a) => Math.max(a - 1, 0)) }
              else if (e.key === 'Enter') { e.preventDefault(); if (ouvert) prendre(filtres[actif]) }
              else if (e.key === 'Escape' && ouvert) { e.preventDefault(); e.stopPropagation(); setOuvert(false) }
            }} />
          {ouvert && (
            <ul id={idListe} role="listbox" className="apparition absolute z-30 mt-1.5 max-h-64 w-full overflow-y-auto rounded-champ border border-trait bg-carte p-1 shadow-flottant">
              {filtres.map((o, i) => (
                <li key={o.cle} id={`${idListe}-${i}`} role="option" aria-selected={i === actif}
                  onMouseDown={(e) => { e.preventDefault(); prendre(o) }} onMouseEnter={() => setActif(i)}
                  className={cx('cursor-pointer rounded-lg px-3 py-2 text-sm', i === actif && 'bg-accent-doux')}>
                  <span className="font-semibold">{o.libelle}</span>{o.detail && <span className="text-encre-2"> · {o.detail}</span>}
                </li>
              ))}
              {!filtres.length && <li className="px-3 py-3 text-sm text-encre-2">Aucun résultat</li>}
            </ul>
          )}
        </div>
      )}
    </Champ>
  )
}

export function Onglets({ onglets, actif, changer, libelle }) {
  return (
    <div role="tablist" aria-label={libelle} className="inline-flex max-w-full gap-1 overflow-x-auto rounded-champ bg-creux p-1">
      {onglets.map((o) => (
        <button key={o.cle} type="button" role="tab" aria-selected={actif === o.cle} onClick={() => changer(o.cle)}
          className={cx('flex h-9 items-center gap-2 rounded-lg px-3.5 text-sm font-semibold whitespace-nowrap transition', actif === o.cle ? 'bg-carte text-encre shadow-sm' : 'text-encre-2 hover:text-encre')}>
          {o.libelle}{o.nombre > 0 && <Badge ton={actif === o.cle ? 'accent' : 'neutre'} className="px-2 py-0.5">{o.nombre}</Badge>}
        </button>
      ))}
    </div>
  )
}

export function Tableau({ colonnes, children, className }) {
  return (
    <div className={cx('overflow-x-auto', className)}>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-trait text-left text-xs text-encre-2">
            {colonnes.map((c, i) => {
              const { titre, droite } = typeof c === 'string' ? { titre: c } : c
              return <th key={i} scope="col" className={cx('px-5 py-3 font-semibold whitespace-nowrap', droite && 'text-right')}>{titre || <span className="sr-only">Actions</span>}</th>
            })}
          </tr>
        </thead>
        <tbody className="divide-y divide-trait [&_td]:px-5 [&_td]:py-3.5">{children}</tbody>
      </table>
    </div>
  )
}

/* --- Messages brefs ------------------------------------------------------ */

const ContexteMessage = createContext(() => {})
export const useMessage = () => useContext(ContexteMessage)

export function FournisseurMessages({ children }) {
  const [message, setMessage] = useState(null)
  const ref = useRef(null)
  const afficher = useCallback((texte, ton = 'succes') => setMessage({ texte, ton, cle: Date.now() }), [])
  useEffect(() => {
    const zone = ref.current
    if (!message || !zone?.showPopover) return
    // Remis au premier plan à chaque message : visible même au-dessus d'une fenêtre.
    if (zone.matches(':popover-open')) zone.hidePopover()
    zone.showPopover()
    const attente = setTimeout(() => { zone.matches(':popover-open') && zone.hidePopover(); setMessage(null) }, 4500)
    return () => clearTimeout(attente)
  }, [message])
  return (
    <ContexteMessage.Provider value={afficher}>
      {children}
      <div ref={ref} popover="manual" role="status" className="fixed inset-auto top-20 left-1/2 -translate-x-1/2 bg-transparent">
        {message && <p key={message.cle} className={cx('apparition rounded-full px-5 py-3 text-sm font-semibold text-white shadow-flottant', message.ton === 'alerte' ? 'bg-alerte' : 'bg-encre')}>{message.texte}</p>}
      </div>
    </ContexteMessage.Provider>
  )
}
