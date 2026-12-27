# Centres de Santé de l'INP-HB

Application de gestion des centres de santé INP-HB Centre et INP-HB Nord : accueil, consultation, laboratoire, pharmacie, caisse, direction et administration.

- `backend/` : Django et Django REST Framework, base SQLite (essai) ou PostgreSQL (cible)
- `frontend/` : React, Vite et Tailwind CSS

## Lancer la démonstration

Il faut Python 3.11 ou plus et Node.js 20.19 ou plus (22.12 ou plus pour la version 22).

Serveur, dans un premier terminal :

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows : copy .env.example .env
python manage.py migrate
python manage.py peupler_demo
python manage.py runserver
```

Interface, dans un second terminal :

```bash
cd frontend
npm install
npm run dev
```

Ouvrir <http://localhost:5173>, puis choisir un profil sous « Démonstration ».

Chaque onglet garde sa propre session. Ouvrez Accueil, Médecin, Laboratoire, Pharmacie et Caisse dans cinq onglets pour voir un patient passer d'un poste à l'autre sans recharger.

### Connexion complète

Elle se fait en deux temps : le code commun du service, puis l'identification de l'agent. Le mot de passe de tous les comptes fictifs est `Demo@2026`.

| Service | Code du service | Identifiant | Centre |
|---|---|---|---|
| Accueil | `accueil-2026` | `aya.koffi` | Centre |
| Médecin | `medecin-2026` | `serge.kouassi` | Centre |
| Laboratoire | `laboratoire-2026` | `issa.ouattara` | Centre |
| Pharmacie | `pharmacie-2026` | `didier.yao` | Centre |
| Caisse | `caisse-2026` | `prisca.tanoh` | Centre |
| Direction | `direction-2026` | `honorine.assi` | Les deux |
| Administration | `administration-2026` | `marc.zadi` | Les deux |

Les autres comptes, dont ceux du centre Nord, sont listés dans Administration > Comptes > Utilisateurs.

`python manage.py peupler_demo --reinitialiser` **efface toute la base** et recrée les données fictives.

## Utiliser PostgreSQL

```sql
CREATE USER inphb WITH PASSWORD 'votre-mot-de-passe';
CREATE DATABASE inphb_sante OWNER inphb;
```

Dans `backend/.env`, mettre `DB_ENGINE=postgresql` et renseigner les variables `DB_*`, puis relancer `migrate` et `peupler_demo`. Les outils `pg_dump` et `pg_restore` doivent être installés sur le serveur pour les sauvegardes.

## Mise en service réelle

1. Dans `backend/.env` : `DEBUG=false`, **`DEMO_MODE=false`**, une `SECRET_KEY` aléatoire, le nom de domaine dans `ALLOWED_HOSTS` et la base PostgreSQL. Avec `DEMO_MODE=true`, n'importe qui entre sans mot de passe.
2. Sur une base vide : `python manage.py migrate`, puis `python manage.py initialiser`. La commande demande le mot de passe de l'administrateur et affiche **une seule fois** les codes des services.
3. Servir l'API avec `gunicorn config.wsgi` et l'interface avec le dossier `dist/` produit par `npm run build`. Le serveur web (nginx par exemple) fournit le HTTPS, renvoie `/api/` vers gunicorn et toute autre adresse vers `index.html`.
4. Vérifier les tarifs, les cotations et les taux de prise en charge dans Administration > Référentiels : les valeurs livrées sont des hypothèses.

### Restaurer une sauvegarde

Les copies créées depuis Administration > Sécurité > Sauvegardes sont dans `backend/sauvegardes/`. Elles contiennent des données médicales : copiez-les sur un support protégé. Arrêter le serveur avant de restaurer.

- PostgreSQL : `pg_restore --clean --if-exists -U inphb -d inphb_sante fichier.dump`
- SQLite : supprimer `db.sqlite3-wal` et `db.sqlite3-shm` s'ils existent, puis remplacer `backend/db.sqlite3` par la copie

## Vérifier

```bash
cd backend && python manage.py test
```

```bash
cd frontend && npm run lint && npm run build
```

## Choix d'architecture

- **Treize tables, pas une de plus** (hors table technique des migrations de Django). Sessions, signalements, tarifs et catalogue d'examens n'ont pas de table dans le MLDR : ils sont enregistrés comme événements dans `JOURNAL_AUDIT`, qui ne se modifie pas.
- **Cloisonnement côté serveur.** Chaque adresse de l'API déclare les services autorisés et a son propre format de réponse. La caisse ne reçoit que des montants ; la pharmacie, que l'identité et la conduite à tenir ; l'accueil, aucun diagnostic.
- **Constantes physiques.** Température, poids et tension ne sont ni demandés ni stockés.
- **Déconnexion.** Elle invalide la session sur le serveur : un jeton copié ne fonctionne plus.
- **Circulation.** Les files s'actualisent toutes les six secondes. Le statut d'une visite est toujours déduit de son contenu.
- **Corrections.** L'administration corrige l'identité, les visites et les montants. Une donnée médicale n'est corrigée que par son auteur, que l'administration interpelle depuis un signalement.
- **Design system.** Couleurs, typographie et composants sont dans `frontend/src/design-system/`.

## Points à valider

- **Tableaux 42 à 47.** Le cahier des charges ne donne pas leur contenu. Titres et colonnes ont été déduits de ses nomenclatures, à comparer au canevas officiel. Tout se règle dans `backend/gestion/rapports/tableaux.py`.
- **Tarifs.** Montants des actes, valeur du B (100 F) et taux de prise en charge (CMU 70 %, assurance privée 80 %, CMU + assurance privée et indigents 100 %).
