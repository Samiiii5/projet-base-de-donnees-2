"""Configuration Django — toute valeur sensible vient de l'environnement (.env)."""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_bool(nom, defaut=False):
    return os.getenv(nom, str(defaut)).strip().lower() in {"1", "true", "oui", "yes"}


DEBUG = env_bool("DEBUG")
DEMO_MODE = env_bool("DEMO_MODE")
SESSION_HEURES = int(os.getenv("SESSION_HEURES", "12"))

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("SECRET_KEY doit être définie dans backend/.env")
    SECRET_KEY = "cle-de-developpement-uniquement-ne-pas-utiliser-en-production"

ALLOWED_HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]

# Ni django.contrib.auth, ni sessions, ni contenttypes : la base ne contient que
# les 13 tables du MLDR (plus django_migrations, table technique de Django).
INSTALLED_APPS = ["rest_framework", "gestion"]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = []

if os.getenv("DB_ENGINE", "sqlite").lower().startswith("postgres"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("DB_NAME", "inphb_sante"),
            "USER": os.getenv("DB_USER", "inphb"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "localhost"),
            "PORT": os.getenv("DB_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            # Plusieurs postes interrogent la base en même temps : le mode WAL
            # évite les erreurs « database is locked ».
            "OPTIONS": {
                "timeout": 20,
                "transaction_mode": "IMMEDIATE",
                "init_command": "PRAGMA journal_mode=WAL;",
            },
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Abidjan"
USE_I18N = True
USE_TZ = True

# Pièces jointes du laboratoire : jamais servies directement, uniquement par
# une route API qui vérifie le rôle.
FICHIERS_PRIVES = BASE_DIR / "fichiers_prives"
DOSSIER_SAUVEGARDES = BASE_DIR / "sauvegardes"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["gestion.authentification.AuthentificationPoste"],
    # Tout est fermé par défaut : chaque vue déclare le domaine qu'elle ouvre.
    "DEFAULT_PERMISSION_CLASSES": ["gestion.permissions.DomaineRequis"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "gestion.erreurs.gestionnaire",
    "DEFAULT_THROTTLE_RATES": {"avis": "10/hour"},
}

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
