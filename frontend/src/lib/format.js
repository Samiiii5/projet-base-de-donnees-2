const nombreFr = new Intl.NumberFormat('fr-FR')
const jourFr = new Intl.DateTimeFormat('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric', timeZone: 'Africa/Abidjan' })
const jourLongFr = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Africa/Abidjan' })
const heureFr = new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit', timeZone: 'Africa/Abidjan' })
const isoAbidjan = new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Abidjan' })

// Une date seule (« 2026-05-04 ») est lue à midi : elle ne glisse jamais au jour voisin.
const lire = (d) => new Date(typeof d === 'string' && d.length === 10 ? `${d}T12:00:00Z` : d)

export const nombre = (n) => nombreFr.format(n ?? 0)
export const francs = (n) => `${nombre(n)} F`
export const jour = (d) => (d ? jourFr.format(lire(d)) : '')
export const jourLong = (d) => (d ? jourLongFr.format(lire(d)) : '')
export const heure = (d) => (d ? heureFr.format(new Date(d)) : '')
export const jourHeure = (d) => (d ? `${jour(d)} à ${heure(d)}` : '')
export const aujourdhui = () => isoAbidjan.format(new Date())
export const sansAccent = (t) => String(t ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
export const numeroDossier = (id) => `P-${String(id).padStart(6, '0')}`
export const nomPatient = (p) => `${p.nom} ${p.prenoms}`
export const agePatient = (p) => `${p.age} ${p.age > 1 ? 'ans' : 'an'}`
export const identite = (p) => [p.sexe === 'F' ? 'Femme' : 'Homme', agePatient(p), p.categorie_patient].filter(Boolean).join(' · ')

export function attente(depuis) {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(depuis)) / 60000))
  if (minutes < 60) return `${minutes} min`
  if (minutes < 1440) return `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, '0')}`
  const jours = Math.floor(minutes / 1440)
  return `${jours} ${jours > 1 ? 'jours' : 'jour'}`
}
