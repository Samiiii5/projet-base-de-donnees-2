from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import journal
from ..models import CentreSante, Visite
from ..permissions import DIRECTION
from ..rapports.statistiques import SECTIONS, Periode, section
from ..rapports.word import generer
from .commun import entier


def periode(request):
    id_centre = entier(request.query_params.get("centre"), 0, 0)
    centre = get_object_or_404(CentreSante, pk=id_centre) if id_centre else None
    return Periode(request.query_params.get("mois"), centre)


class Statistiques(APIView):
    domaines = (DIRECTION,)

    def get(self, request, code):
        if code not in SECTIONS:
            raise NotFound()
        return Response(section(code, periode(request)))


class Parcours(APIView):
    """Suivi des visites, désigné par le numéro d'ordre : la Direction pilote les flux,
    elle n'a pas besoin de l'identité des patients."""

    domaines = (DIRECTION,)

    def get(self, request):
        p = periode(request)
        visites = p.visites().select_related("centre", "consultation").prefetch_related(
            "examens", "consultation__prescriptions", "prestations"
        )[:60]

        def etape(faits, total):
            return "sans_objet" if not total else "fait" if faits == total else "en_cours"

        lignes = []
        for v in visites:
            consultation = getattr(v, "consultation", None)
            examens = v.examens.all()
            medicaments = consultation.prescriptions.all() if consultation else []
            prestations = v.prestations.all()
            validee = bool(consultation and consultation.diagnostic_retenu)
            direct = v.service_orientation == Visite.Orientation.LABORATOIRE
            lignes.append({
                "numero_ordre": v.numero_ordre, "arrivee": v.date_heure_arrivee, "centre": v.centre.nom_centre,
                "service": v.get_service_orientation_display(), "statut": v.statut_visite,
                "statut_libelle": v.get_statut_visite_display(),
                "etapes": {
                    "consultation": "sans_objet" if direct else "fait" if validee else "en_cours" if consultation else "a_faire",
                    "laboratoire": etape(sum(e.date_examen is not None for e in examens), len(examens)),
                    "pharmacie": etape(sum(m.date_delivrance is not None for m in medicaments), len(medicaments)),
                    "caisse": etape(sum(x.date_facturation is not None for x in prestations), len(prestations)),
                },
            })
        return Response(lignes)


class RapportWord(APIView):
    domaines = (DIRECTION,)

    def get(self, request):
        p = periode(request)
        contenu = generer(p, request.user.nom_complet)
        journal.tracer(request.user, journal.EXPORT, f"RAPPORT:{p.code}", {"perimetre": p.perimetre})
        reponse = HttpResponse(
            contenu, content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        reponse["Content-Disposition"] = f'attachment; filename="rapport-{p.code}.docx"'
        return reponse
