"""Sauvegardes de la base, conservées sur le serveur et jamais téléchargeables :
elles contiennent le secret médical, auquel l'Administration n'a pas accès."""
import os
import sqlite3
import subprocess
from datetime import datetime

from django.conf import settings
from django.db import connection
from django.utils import timezone

from .erreurs import Conflit


def lister():
    dossier = settings.DOSSIER_SAUVEGARDES
    fichiers = sorted(dossier.glob("sauvegarde-*"), reverse=True) if dossier.exists() else []
    return [{
        "nom": f.name, "taille": f.stat().st_size,
        "date": timezone.make_aware(datetime.fromtimestamp(f.stat().st_mtime), timezone.get_current_timezone()),
    } for f in fichiers]


def creer():
    dossier = settings.DOSSIER_SAUVEGARDES
    dossier.mkdir(mode=0o700, exist_ok=True)
    nom = f"sauvegarde-{timezone.localtime():%Y%m%d-%H%M%S}"
    if connection.vendor == "sqlite":
        chemin = dossier / f"{nom}.sqlite3"
        connection.ensure_connection()
        cible = sqlite3.connect(chemin)
        try:
            connection.connection.backup(cible)
        finally:
            cible.close()
    else:
        chemin = dossier / f"{nom}.dump"
        base = connection.settings_dict
        commande = [
            "pg_dump", "--format=custom", f"--file={chemin}", f"--host={base['HOST']}", f"--port={base['PORT']}",
            f"--username={base['USER']}", base["NAME"],
        ]
        try:
            subprocess.run(
                commande, check=True, capture_output=True, timeout=600,
                env={**os.environ, "PGPASSWORD": base["PASSWORD"]},
            )
        except (OSError, subprocess.SubprocessError):
            chemin.unlink(missing_ok=True)
            raise Conflit("La sauvegarde a échoué. Vérifiez que pg_dump est installé sur le serveur.")
    chemin.chmod(0o600)
    return chemin.name
