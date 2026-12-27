from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import journal, services
from ..erreurs import Conflit
from ..models import Patient, Visite
from ..permissions import ACCUEIL
from ..serializers import PatientAdministratif, VisiteAccueil
from .commun import valider


class Patients(APIView):
    domaines = (ACCUEIL,)

    def get(self, request):
        trouves = services.rechercher_patients(request.query_params.get("q", ""))
        return Response(PatientAdministratif(trouves, many=True).data)

    @transaction.atomic
    def post(self, request):
        serializer = valider(PatientAdministratif, request)
        if request.data.get("confirmer_creation") is not True:
            proches = services.doublons_probables(serializer.validated_data)
            if proches:
                return Response({
                    "message": "Un dossier très proche existe déjà.",
                    "doublons": PatientAdministratif(proches, many=True).data,
                }, status=409)
        patient = serializer.save()
        journal.tracer(request.user, journal.CREATION, patient, {"identite": str(patient)})
        return Response(PatientAdministratif(patient).data, status=201)


class PatientDetail(APIView):
    domaines = (ACCUEIL,)

    def get(self, request, pk):
        patient = get_object_or_404(Patient, pk=pk)
        visites = patient.visites.select_related("centre", "patient")[:30]
        return Response({
            "patient": PatientAdministratif(patient).data,
            "visites": VisiteAccueil(visites, many=True).data,
        })

    @transaction.atomic
    def patch(self, request, pk):
        patient = get_object_or_404(Patient.objects.select_for_update(), pk=pk)
        serializer = valider(PatientAdministratif, request, patient, partial=True)
        changements = journal.differences(patient, serializer.validated_data)
        serializer.save()
        if changements:
            journal.tracer(request.user, journal.MODIFICATION, patient, changements)
        return Response(serializer.data)


class NouvelleVisite(APIView):
    domaines = (ACCUEIL,)

    def post(self, request, pk):
        patient = get_object_or_404(Patient, pk=pk)
        donnees = valider(VisiteAccueil, request).validated_data
        visite = services.creer_visite(patient, request.auth.centre, request.user, **donnees)
        return Response(VisiteAccueil(visite).data, status=201)


class FileDuJour(APIView):
    domaines = (ACCUEIL,)

    def get(self, request):
        debut, fin = services.bornes_du_jour()
        visites = Visite.objects.filter(
            centre=request.auth.centre, date_heure_arrivee__gte=debut, date_heure_arrivee__lt=fin
        ).select_related("patient", "centre").order_by("date_heure_arrivee")
        return Response(VisiteAccueil(visites, many=True).data)


class VisiteDetail(APIView):
    """Corriger ou annuler une visite, tant qu'aucun service ne l'a prise en charge."""

    domaines = (ACCUEIL,)

    @transaction.atomic
    def patch(self, request, pk):
        visite = get_object_or_404(Visite.objects.select_for_update(), pk=pk, centre=request.auth.centre)
        if visite.statut_visite != Visite.Statut.EN_ATTENTE:
            raise Conflit("Ce patient est déjà pris en charge : passez par « Signaler une erreur ».")
        if request.data.get("annuler") is True:
            visite.statut_visite = Visite.Statut.ANNULEE
            visite.save(update_fields=["statut_visite"])
            journal.tracer(request.user, journal.MODIFICATION, visite, {"visite": "annulée"})
            return Response(VisiteAccueil(visite).data)
        serializer = valider(VisiteAccueil, request, visite, partial=True)
        changements = journal.differences(visite, serializer.validated_data, masquer=("motif",))
        serializer.save()
        if changements:
            journal.tracer(request.user, journal.MODIFICATION, visite, changements)
        return Response(serializer.data)
