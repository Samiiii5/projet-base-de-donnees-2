from datetime import date

from django.db import transaction
from django.db.models import Count, Exists, F, OuterRef, Prefetch, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import journal, referentiels, services
from ..erreurs import Conflit
from ..models import JournalAudit, PrestationFinanciere, ProtectionSociale, Visite
from ..permissions import CAISSE
from ..serializers import PrestationSerializer, VisiteCaisse
from .commun import valider


def visites_du_centre(request):
    lignes = PrestationFinanciere.objects.filter(visite=OuterRef("pk"))
    return Visite.objects.filter(centre=request.auth.centre).exclude(
        statut_visite=Visite.Statut.ANNULEE
    ).annotate(
        a_encaisser=Exists(lignes.filter(date_facturation__isnull=True)),
        reste_du=Exists(lignes.filter(
            date_facturation__isnull=False, cout_unitaire__gt=F("montant_recu") + F("part_structure")
        )),
    ).select_related("patient", "centre").prefetch_related(
        Prefetch("prestations", PrestationFinanciere.objects.order_by("id_prestation"))
    )


class File(APIView):
    domaines = (CAISSE,)

    def get(self, request):
        qs = visites_du_centre(request).filter(a_encaisser=True).order_by("date_heure_arrivee")
        return Response(VisiteCaisse(qs, many=True).data)


class VisitesDuJour(APIView):
    """Pour ajouter une prestation à un patient qui n'est pas (ou plus) dans la file."""

    domaines = (CAISSE,)

    def get(self, request):
        debut, _ = services.bornes_du_jour()
        qs = visites_du_centre(request).filter(date_heure_arrivee__gte=debut).order_by("-date_heure_arrivee")
        return Response(VisiteCaisse(qs, many=True).data)


class RestesAPayer(APIView):
    domaines = (CAISSE,)

    def get(self, request):
        qs = visites_du_centre(request).filter(reste_du=True).order_by("-date_heure_arrivee")
        return Response(VisiteCaisse(qs[:100], many=True).data)


class Prestations(APIView):
    domaines = (CAISSE,)

    @transaction.atomic
    def post(self, request, pk):
        visite = get_object_or_404(visites_du_centre(request), pk=pk)
        donnees = valider(PrestationSerializer, request).validated_data
        if donnees["cout_unitaire"] <= 0:
            raise ValidationError("Indiquez le montant de la prestation.")
        prestation = PrestationFinanciere.objects.create(visite=visite, part_structure=services.part_prise_en_charge(
            donnees["cout_unitaire"], donnees["mode_prise_en_charge"]
        ), **donnees)
        journal.tracer(request.user, journal.CREATION, prestation, {
            "nature": prestation.nature_prestation, "cout": prestation.cout_unitaire,
        })
        services.actualiser_statut(visite)
        return Response(VisiteCaisse(visites_du_centre(request).get(pk=pk)).data, status=201)


class RetirerPrestation(APIView):
    domaines = (CAISSE,)

    @transaction.atomic
    def delete(self, request, pk):
        prestation = get_object_or_404(
            PrestationFinanciere.objects.select_for_update(), pk=pk, visite__centre=request.auth.centre
        )
        if prestation.date_facturation:
            raise Conflit("Cette prestation est déjà encaissée.")
        visite = prestation.visite
        journal.tracer(request.user, journal.SUPPRESSION, prestation, {
            "visite": visite.numero_ordre, "nature": prestation.nature_prestation, "cout": prestation.cout_unitaire,
        })
        prestation.delete()
        services.actualiser_statut(visite)
        return Response(status=204)


class LigneEncaissement(serializers.Serializer):
    id_prestation = serializers.IntegerField()
    mode_prise_en_charge = serializers.ChoiceField(choices=ProtectionSociale.choices)
    montant_verse = serializers.IntegerField(min_value=0)


class Encaisser(APIView):
    """`montant_verse` est ce que le patient remet maintenant ; un reste dû est accepté
    et pourra être complété plus tard."""

    domaines = (CAISSE,)

    @transaction.atomic
    def post(self, request, pk):
        visite = get_object_or_404(Visite.objects.select_for_update(), pk=pk, centre=request.auth.centre)
        saisies = LigneEncaissement(data=request.data.get("lignes", []), many=True, allow_empty=False)
        saisies.is_valid(raise_exception=True)
        tarifs = referentiels.lire("TARIFS")
        prestations = {p.pk: p for p in visite.prestations.select_for_update()}
        total = 0
        for saisie in saisies.validated_data:
            p = prestations.get(saisie["id_prestation"])
            if p is None:
                raise Conflit()
            if p.date_facturation is None:
                p.mode_prise_en_charge = saisie["mode_prise_en_charge"]
                p.part_structure = services.part_prise_en_charge(p.cout_unitaire, p.mode_prise_en_charge, tarifs)
            if saisie["montant_verse"] > p.reste_a_payer:
                raise ValidationError(
                    f"{p.nature_prestation} : le montant dépasse ce que le patient doit ({p.reste_a_payer} F)."
                )
            p.montant_recu += saisie["montant_verse"]
            p.date_facturation = p.date_facturation or timezone.now()
            p.save()
            total += saisie["montant_verse"]
            journal.tracer(request.user, journal.MODIFICATION, p, {
                "encaissement": saisie["montant_verse"], "part_structure": p.part_structure,
                "reste_a_payer": p.reste_a_payer,
            })
        services.actualiser_statut(visite)
        return Response({
            "encaisse": total, "visite": VisiteCaisse(visites_du_centre(request).get(pk=pk)).data,
        })


class Recettes(APIView):
    domaines = (CAISSE,)

    @staticmethod
    def _reglements_tardifs(request, debut, fin):
        """Restes dus réglés ce jour sur des prestations facturées un jour précédent.
        La table ne garde que la date de facturation : le journal, lui, date chaque versement."""
        lignes = JournalAudit.objects.filter(
            date_heure__gte=debut, date_heure__lt=fin, operation=journal.MODIFICATION,
            objet_cible__startswith="PRESTATION_FINANCIERE:", details__encaissement__gt=0,
        )
        versements = {}
        for l in lignes:
            cle = int(l.objet_cible.split(":")[1])
            versements[cle] = versements.get(cle, 0) + l.details["encaissement"]
        anterieures = PrestationFinanciere.objects.filter(
            pk__in=versements, visite__centre=request.auth.centre, date_facturation__lt=debut
        ).values_list("pk", flat=True)
        return sum(versements[pk] for pk in anterieures)

    def get(self, request):
        try:
            jour = date.fromisoformat(request.query_params.get("date", ""))
        except ValueError:
            jour = timezone.localdate()
        debut, fin = services.bornes_du_jour(jour)
        qs = PrestationFinanciere.objects.filter(
            visite__centre=request.auth.centre, date_facturation__gte=debut, date_facturation__lt=fin
        )
        sommes = dict(
            nombre=Count("pk"), cout=Sum("cout_unitaire", default=0), recu=Sum("montant_recu", default=0),
            part_structure=Sum("part_structure", default=0),
        )
        totaux = qs.aggregate(**sommes)
        totaux["reste"] = totaux["cout"] - totaux["recu"] - totaux["part_structure"]
        totaux["reglements_tardifs"] = self._reglements_tardifs(request, debut, fin)
        lignes = qs.select_related("visite__patient").order_by("-date_facturation")
        return Response({
            "date": jour, "totaux": totaux,
            "par_nature": list(qs.order_by().values("nature_prestation").annotate(**sommes).order_by("-recu")),
            "lignes": [{
                **PrestationSerializer(p).data, "patient": str(p.visite.patient),
                "numero_ordre": p.visite.numero_ordre,
            } for p in lignes],
        })
