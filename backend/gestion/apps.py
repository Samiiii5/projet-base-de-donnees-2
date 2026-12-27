import unicodedata

from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _translate(texte, source, cible):
    """Équivalent SQLite de la fonction TRANSLATE de PostgreSQL."""
    if texte is None:
        return None
    return str(texte).translate(str.maketrans(source, cible))


def _preparer_sqlite(sender, connection, **kwargs):
    if connection.vendor == "sqlite":
        connection.connection.create_function("TRANSLATE", 3, _translate, deterministic=True)


class GestionConfig(AppConfig):
    name = "gestion"
    verbose_name = "Gestion des patients"

    def ready(self):
        connection_created.connect(_preparer_sqlite, dispatch_uid="translate_sqlite")


def sans_accent(texte):
    decompose = unicodedata.normalize("NFD", str(texte or ""))
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn").lower().strip()
