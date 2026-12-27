"""Connexion à double entrée et sessions révocables côté serveur.

1. Le poste s'ouvre avec le code commun du service (continuité des gardes).
2. L'agent s'identifie personnellement (traçabilité de chaque acte).

Le jeton signé ne contient qu'un numéro de session. La session est valide tant que
le journal contient sa ligne CONNEXION et aucune ligne de fermeture : se déconnecter
invalide donc immédiatement le jeton, où qu'il ait été copié.
"""
import uuid
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from django.db.models import Exists, OuterRef
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from . import journal
from .erreurs import TropDeTentatives
from .models import CentreSante, JournalAudit, Utilisateur
from .permissions import MULTI_CENTRES

SEL = "session-poste"
ECHECS_MAX = 5
FENETRE_ECHECS = timedelta(minutes=10)
FERMETURES = (journal.DECONNEXION, journal.SESSION_FERMEE)


@dataclass
class SessionPoste:
    numero: str
    centre: CentreSante | None  # None = les deux centres
    ligne: JournalAudit


def sessions_ouvertes():
    debut = timezone.now() - timedelta(hours=settings.SESSION_HEURES)
    fermeture = JournalAudit.objects.filter(objet_cible=OuterRef("objet_cible"), operation__in=FERMETURES)
    return (
        JournalAudit.objects.filter(operation=journal.CONNEXION, date_heure__gte=debut)
        .filter(~Exists(fermeture))
        .select_related("utilisateur__role", "utilisateur__centre")
    )


def fermer_sessions(utilisateur, auteur, motif):
    for ligne in sessions_ouvertes().filter(utilisateur=utilisateur):
        journal.tracer(auteur, journal.SESSION_FERMEE, ligne.objet_cible, {"motif": motif})


class AuthentificationPoste(BaseAuthentication):
    def authenticate_header(self, request):
        return "Bearer"

    def authenticate(self, request):
        entete = get_authorization_header(request).split()
        if len(entete) != 2 or entete[0].lower() != b"bearer":
            return None
        expire = AuthenticationFailed("Votre session est terminée. Reconnectez-vous.")
        try:
            numero = signing.loads(entete[1].decode(), salt=SEL, max_age=settings.SESSION_HEURES * 3600)["s"]
        except (signing.BadSignature, UnicodeDecodeError, KeyError, TypeError):
            raise expire
        ligne = sessions_ouvertes().filter(objet_cible=f"SESSION:{numero}").first()
        if ligne is None or ligne.utilisateur.statut_compte != Utilisateur.Statut.ACTIF:
            raise expire
        id_centre = ligne.details.get("id_centre")
        centre = CentreSante.objects.filter(pk=id_centre).first() if id_centre else None
        return ligne.utilisateur, SessionPoste(numero, centre, ligne)


def verifier_agent(identifiant, mot_de_passe, code_role):
    """Renvoie l'agent ou lève une erreur volontairement identique dans tous les cas."""
    identifiant = str(identifiant or "").strip().lower()[:60]
    cible = f"IDENTIFIANT:{identifiant}"
    echecs = JournalAudit.objects.filter(
        objet_cible=cible, operation=journal.ECHEC_CONNEXION, date_heure__gte=timezone.now() - FENETRE_ECHECS
    ).count()
    if echecs >= ECHECS_MAX:
        raise TropDeTentatives()
    agent = Utilisateur.objects.select_related("role", "centre").filter(identifiant_connexion=identifiant).first()
    if agent is None:
        make_password(str(mot_de_passe))  # même durée de réponse que pour un compte existant
        valide = False
    else:
        valide = (
            check_password(str(mot_de_passe or ""), agent.mot_de_passe_hash)
            and agent.statut_compte == Utilisateur.Statut.ACTIF
            and agent.role.libelle_role == code_role
        )
    if not valide:
        refuser(agent, cible)
    return agent


def refuser(agent, cible):
    journal.tracer(agent, journal.ECHEC_CONNEXION, cible)
    raise AuthenticationFailed("Connexion refusée. Vérifiez le service, le code du service et vos identifiants.")


def ouvrir_session(agent, centre, **details):
    """`centre` : poste choisi. La Direction et l'Administration couvrent les deux sites."""
    if agent.role.libelle_role in MULTI_CENTRES:
        centre = None
    numero = uuid.uuid4().hex
    remplacement = bool(centre and agent.centre_id and agent.centre_id != centre.pk)
    ligne = journal.tracer(
        agent,
        journal.CONNEXION,
        f"SESSION:{numero}",
        {
            "service": agent.role.libelle_role,
            "id_centre": centre.pk if centre else None,
            "centre": centre.nom_centre if centre else "Les deux centres",
            **({"remplacement": True} if remplacement else {}),
            **details,
        },
    )
    return signing.dumps({"s": numero}, salt=SEL), SessionPoste(numero, centre, ligne)
