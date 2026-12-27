from django.db import transaction
from django.db.models import Count, Exists, F, OuterRef, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import journal, services
from ..erreurs import Conflit
from ..models import Consultation, Prescription
from ..permissions import PHARMACIE
from ..serializers import OrdonnancePharmacie


def ordonnances(request):
    lignes = Prescription.objects.filter(consultation=OuterRef("pk"))
    return Consultation.objects.filter(visite__centre=request.auth.centre).annotate(
        a_servir=Exists(lignes.filter(date_delivrance__isnull=True)),
        a_completer=Exists(lignes.filter(date_delivrance__isnull=False, quantite_delivree__lt=F("quantite_prescrite"))),
        servie=Exists(lignes.filter(date_delivrance__isnull=False)),
    ).select_related("visite__patient", "utilisateur_praticien").prefetch_related("prescriptions__medicament")


class File(APIView):
    domaines = (PHARMACIE,)

    def get(self, request):
        qs = ordonnances(request).filter(a_servir=True).order_by("date_consultation")
        return Response(OrdonnancePharmacie(qs, many=True).data)


class LigneDelivrance(serializers.Serializer):
    id_medicament = serializers.IntegerField()
    quantite_delivree = serializers.IntegerField(min_value=0)


class Delivrer(APIView):
    domaines = (PHARMACIE,)

    @transaction.atomic
    def post(self, request, pk):
        get_object_or_404(Consultation.objects.select_for_update(), pk=pk, visite__centre=request.auth.centre)
        saisies = LigneDelivrance(data=request.data.get("lignes", []), many=True, allow_empty=False)
        saisies.is_valid(raise_exception=True)
        lignes = {
            p.medicament_id: p
            for p in Prescription.objects.select_related("medicament").filter(consultation_id=pk)
        }
        bilan = []
        for saisie in saisies.validated_data:
            ligne = lignes.get(saisie["id_medicament"])
            quantite = saisie["quantite_delivree"]
            if ligne is None:
                raise Conflit("Le médecin a modifié cette ordonnance. Rouvrez-la.")
            nom = ligne.medicament.nom_medicament
            if quantite > ligne.quantite_prescrite:
                raise ValidationError(f"{nom} : la quantité dépasse la prescription ({ligne.quantite_prescrite}).")
            if quantite < ligne.quantite_delivree:
                raise ValidationError(f"{nom} : {ligne.quantite_delivree} déjà délivré(s).")
            if ligne.date_delivrance and quantite == ligne.quantite_delivree:
                continue
            Prescription.objects.filter(pk=ligne.pk).update(
                quantite_delivree=quantite, date_delivrance=timezone.now()
            )
            bilan.append({"medicament": nom, "quantite": quantite, "prescrit": ligne.quantite_prescrite})
        if bilan:
            journal.tracer(request.user, journal.MODIFICATION, f"PRESCRIPTION:{pk}", {"delivrance": len(bilan)})
        return Response(OrdonnancePharmacie(ordonnances(request).get(pk=pk)).data)


class Historique(APIView):
    domaines = (PHARMACIE,)

    def get(self, request):
        qs = ordonnances(request).filter(servie=True).order_by("-date_consultation")
        if request.query_params.get("a_completer"):
            qs = qs.filter(a_completer=True)
        return Response(OrdonnancePharmacie(qs[:60], many=True).data)


class PlusDelivres(APIView):
    domaines = (PHARMACIE,)

    def get(self, request):
        debut = timezone.localtime().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        qs = (
            Prescription.objects.filter(
                consultation__visite__centre=request.auth.centre, date_delivrance__gte=debut, quantite_delivree__gt=0
            )
            .values("medicament__nom_medicament", "medicament__forme_dosage", "medicament__reference_api")
            .annotate(quantite=Sum("quantite_delivree"), ordonnances=Count("consultation_id"))
            .order_by("-quantite")[:15]
        )
        return Response([{
            "medicament": l["medicament__nom_medicament"], "forme_dosage": l["medicament__forme_dosage"],
            "reference_api": l["medicament__reference_api"], "quantite": l["quantite"],
            "ordonnances": l["ordonnances"],
        } for l in qs])
