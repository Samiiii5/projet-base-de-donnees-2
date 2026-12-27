"""Écriture et lecture du JOURNAL_AUDIT.

Le MLDR est figé à 13 tables : tout ce qui est un *événement* (session, signalement,
nouvelle version d'un tarif) est donc une ligne du journal, et l'état courant se
déduit des lignes les plus récentes.
"""
from .models import JournalAudit

CONNEXION = "CONNEXION"
ECHEC_CONNEXION = "ECHEC_CONNEXION"
DECONNEXION = "DECONNEXION"
SESSION_FERMEE = "SESSION_FERMEE"
CREATION = "CREATION"
MODIFICATION = "MODIFICATION"
SUPPRESSION = "SUPPRESSION"
FUSION = "FUSION"
LECTURE_DOSSIER = "LECTURE_DOSSIER"
IMPRESSION = "IMPRESSION"
EXPORT = "EXPORT"
SAUVEGARDE = "SAUVEGARDE"
SIGNALEMENT = "SIGNALEMENT"
SUIVI_SIGNALEMENT = "SUIVI_SIGNALEMENT"
REFERENTIEL = "REFERENTIEL"

LIBELLES = {
    CONNEXION: "Connexion",
    ECHEC_CONNEXION: "Connexion refusée",
    DECONNEXION: "Déconnexion",
    SESSION_FERMEE: "Session fermée",
    CREATION: "Création",
    MODIFICATION: "Modification",
    SUPPRESSION: "Suppression",
    FUSION: "Fusion de dossiers",
    LECTURE_DOSSIER: "Dossier médical ouvert",
    IMPRESSION: "Document imprimé",
    EXPORT: "Rapport exporté",
    SAUVEGARDE: "Sauvegarde",
    SIGNALEMENT: "Erreur signalée",
    SUIVI_SIGNALEMENT: "Suivi d'un signalement",
    REFERENTIEL: "Référentiel mis à jour",
}


def tracer(utilisateur, operation, objet, details=None):
    """`objet` : instance de modèle ou chaîne « TABLE:identifiant »."""
    if not isinstance(objet, str):
        cle = objet.pk if not isinstance(objet.pk, tuple) else "-".join(map(str, objet.pk))
        objet = f"{objet._meta.db_table.upper()}:{cle}"
    return JournalAudit.objects.create(
        utilisateur=utilisateur, operation=operation, objet_cible=objet, details=details or {}
    )


def differences(instance, nouvelles, masquer=()):
    """Compare avant/après. Les champs médicaux (`masquer`) ne livrent que leur nom :
    l'Administration lit le journal mais n'a pas accès au secret médical."""
    changements = {}
    for champ, valeur in nouvelles.items():
        ancienne = getattr(instance, champ)
        if ancienne != valeur:
            if masquer == "*" or champ in masquer:
                changements[champ] = "modifié"
            else:
                changements[champ] = {"avant": _texte(ancienne), "apres": _texte(valeur)}
    return changements


def _texte(valeur):
    return valeur if valeur is None or isinstance(valeur, (bool, int, str)) else str(valeur)
