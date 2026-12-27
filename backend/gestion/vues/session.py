"""Connexion à double entrée, relais entre collègues, déconnexion."""
from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import journal
from ..authentification import ouvrir_session, refuser, verifier_agent
from ..models import CentreSante, Role, Utilisateur
from ..permissions import MULTI_CENTRES, SERVICES, TOUS


def profil(agent, session, jeton=None):
    return {
        **({"jeton": jeton} if jeton else {}),
        "service": agent.role.libelle_role,
        "service_libelle": SERVICES[agent.role.libelle_role],
        "agent": {"id": agent.pk, "nom_complet": agent.nom_complet, "specialite": agent.specialite},
        "centre": {"id": session.centre.pk, "nom": session.centre.nom_centre} if session.centre else None,
    }


class VuePublique(APIView):
    authentication_classes = []
    permission_classes = []


class Options(VuePublique):
    def get(self, request):
        return Response({
            "services": [
                {"code": c, "libelle": l, "multi_centres": c in MULTI_CENTRES} for c, l in SERVICES.items()
            ],
            "centres": [{"id": c.pk, "nom": c.nom_centre} for c in CentreSante.objects.all()],
            "demo": settings.DEMO_MODE,
        })


class Connexion(VuePublique):
    # Hors transaction globale : les échecs doivent rester au journal.
    def post(self, request):
        code = request.data.get("service")
        agent = verifier_agent(request.data.get("identifiant"), request.data.get("mot_de_passe"), code)
        empreinte = agent.role.permissions.get("code_service_hash", "")
        if not check_password(str(request.data.get("code_service") or ""), empreinte):
            refuser(agent, f"IDENTIFIANT:{agent.identifiant_connexion}")
        centre = None
        if code not in MULTI_CENTRES:
            centre = get_object_or_404(CentreSante, pk=request.data.get("id_centre") or 0)
        jeton, session = ouvrir_session(agent, centre)
        return Response(profil(agent, session, jeton))


class ConnexionDemo(VuePublique):
    """Entrée en un clic sur un compte de démonstration. Inexistante hors DEMO_MODE."""

    def post(self, request):
        if not settings.DEMO_MODE:
            raise Http404
        centre = CentreSante.objects.filter(pk=request.data.get("id_centre") or 0).first()
        role = get_object_or_404(Role, libelle_role=request.data.get("service"))
        agents = role.utilisateurs.filter(statut_compte=Utilisateur.Statut.ACTIF).order_by("pk")
        if role.libelle_role in MULTI_CENTRES:
            agent = agents.first()
        else:
            centre = centre or CentreSante.objects.first()
            agent = agents.filter(centre=centre).first() or agents.first()
        if agent is None:
            raise Http404
        jeton, session = ouvrir_session(agent, centre, demonstration=True)
        return Response(profil(agent, session, jeton))


class Relais(APIView):
    """Le poste reste ouvert, un collègue du même service prend la suite."""

    domaines = TOUS

    def post(self, request):
        service = request.user.role.libelle_role
        agent = verifier_agent(request.data.get("identifiant"), request.data.get("mot_de_passe"), service)
        with transaction.atomic():
            journal.tracer(
                request.user, journal.DECONNEXION, request.auth.ligne.objet_cible,
                {"relais_vers": agent.nom_complet},
            )
            jeton, session = ouvrir_session(agent, request.auth.centre, relais_de=request.user.nom_complet)
        return Response(profil(agent, session, jeton))


class Moi(APIView):
    domaines = TOUS

    def get(self, request):
        return Response(profil(request.user, request.auth))


class Deconnexion(APIView):
    domaines = TOUS

    def post(self, request):
        journal.tracer(request.user, journal.DECONNEXION, request.auth.ligne.objet_cible)
        return Response(status=204)
