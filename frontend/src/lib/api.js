/* Le jeton vit dans sessionStorage : une session par onglet, effacée à la fermeture.
   On peut ainsi ouvrir l'Accueil et la Pharmacie côte à côte. */
const CLE = 'inphb-session'

export const lireSession = () => {
  try { return JSON.parse(sessionStorage.getItem(CLE)) } catch { return null }
}
export const ecrireSession = (s) => (s ? sessionStorage.setItem(CLE, JSON.stringify(s)) : sessionStorage.removeItem(CLE))

export class ErreurApi extends Error {
  constructor(message, statut, donnees) { super(message); this.statut = statut; this.donnees = donnees }
}

async function appeler(methode, chemin, corps) {
  const jeton = lireSession()?.jeton
  const fichier = corps instanceof FormData
  let reponse
  try {
    reponse = await fetch(`/api/${chemin}`, {
      method: methode,
      headers: {
        ...(jeton && { Authorization: `Bearer ${jeton}` }),
        ...(corps && !fichier && { 'Content-Type': 'application/json' }),
      },
      body: fichier ? corps : corps && JSON.stringify(corps),
    })
  } catch {
    throw new ErreurApi('Le serveur ne répond pas. Vérifiez la connexion au réseau.', 0)
  }
  if (reponse.ok) return reponse
  const donnees = await reponse.json().catch(() => ({}))
  if (reponse.status === 401 && jeton) window.dispatchEvent(new Event('session-terminee'))
  throw new ErreurApi(donnees.message || 'Une erreur est survenue. Réessayez dans un instant.', reponse.status, donnees)
}

const json = async (...args) => {
  const reponse = await appeler(...args)
  return reponse.status === 204 || reponse.headers.get('content-length') === '0' ? null : reponse.json().catch(() => null)
}

export const api = {
  get: (chemin, parametres) => {
    const q = new URLSearchParams(Object.entries(parametres || {}).filter(([, v]) => v !== '' && v != null))
    return json('GET', q.size ? `${chemin}?${q}` : chemin)
  },
  post: (chemin, corps = {}) => json('POST', chemin, corps),
  put: (chemin, corps) => json('PUT', chemin, corps),
  patch: (chemin, corps) => json('PATCH', chemin, corps),
  supprimer: (chemin) => json('DELETE', chemin),
  fichier: async (chemin) => (await appeler('GET', chemin)).blob(),
}

/** Télécharge ou affiche un fichier protégé par la session. */
export function ouvrirBlob(blob, nom) {
  const url = URL.createObjectURL(blob)
  const lien = Object.assign(document.createElement('a'), { href: url, ...(nom ? { download: nom } : { target: '_blank', rel: 'noopener' }) })
  lien.click()
  setTimeout(() => URL.revokeObjectURL(url), 60000)
}
