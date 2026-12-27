import uuid

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import journal, referentiels, services
from ..erreurs import Conflit
from ..models import ExamenComplementaire, Visite
from ..permissions import LABORATOIRE, MEDECIN
from ..serializers import DemandeExamen, ExamenFileLabo, ResultatExamen, VisiteLabo
from .commun import valider


def examens_du_centre(request):
    return ExamenComplementaire.objects.filter(visite__centre=request.auth.centre).exclude(
        visite__statut_visite=Visite.Statut.ANNULEE
    ).select_related("visite__patient", "utilisateur_labo")


class File(APIView):
    domaines = (LABORATOIRE,)

    def get(self, request):
        debut, _ = services.bornes_du_jour()
        a_preciser = Visite.objects.filter(
            centre=request.auth.centre, service_orientation=Visite.Orientation.LABORATOIRE,
            statut_visite=Visite.Statut.EN_ATTENTE, date_heure_arrivee__gte=debut,
        ).select_related("patient").order_by("date_heure_arrivee")
        en_attente = examens_du_centre(request).filter(date_examen__isnull=True)
        return Response({
            "examens": ExamenFileLabo(en_attente, many=True).data,
            # Patients adressés directement au laboratoire : l'examen reste à préciser.
            "a_preciser": VisiteLabo(a_preciser, many=True).data,
        })


class AjouterExamens(APIView):
    domaines = (LABORATOIRE,)

    @transaction.atomic
    def post(self, request, pk):
        visite = get_object_or_404(
            Visite.objects.select_for_update(), pk=pk, centre=request.auth.centre,
            service_orientation=Visite.Orientation.LABORATOIRE,
        )
        if visite.statut_visite == Visite.Statut.ANNULEE:
            raise Conflit("Cette visite a été annulée par l'accueil.")
        demandes = DemandeExamen(data=request.data.get("examens", []), many=True, allow_empty=False)
        if not demandes.is_valid():
            raise ValidationError("Choisissez au moins un examen.")
        exterieur = visite.patient.categorie_patient == "Patient extérieur"
        for demande in demandes.validated_data:
            examen = ExamenComplementaire.objects.create(visite=visite, patient_exterieur=exterieur, **demande)
            journal.tracer(request.user, journal.CREATION, examen, {"visite": visite.numero_ordre})
        services.actualiser_statut(visite)
        return Response(status=201)


class Resultat(APIView):
    domaines = (LABORATOIRE,)

    @transaction.atomic
    def post(self, request, pk):
        get_object_or_404(ExamenComplementaire.objects.select_for_update(), pk=pk)
        examen = get_object_or_404(examens_du_centre(request), pk=pk)
        premiere_saisie = examen.date_examen is None
        if not premiere_saisie and examen.utilisateur_labo_id != request.user.pk:
            raise PermissionDenied("Seul l'agent qui a rendu ce résultat peut le corriger.")
        serializer = valider(ResultatExamen, request, examen)
        if premiere_saisie:
            serializer.save(date_examen=timezone.now(), utilisateur_labo=request.user)
            journal.tracer(request.user, journal.CREATION, f"RESULTAT:{examen.pk}", {
                "visite": examen.visite.numero_ordre,
            })
            cout = examen.cotation_b * referentiels.lire("TARIFS")["valeur_b"]
            services.transmettre_a_la_caisse(examen.visite, "Laboratoire", cout, request.user)
            services.actualiser_statut(examen.visite)
        else:
            serializer.validated_data.pop("cotation_b", None)  # déjà transmise à la caisse
            champs = list(journal.differences(examen, serializer.validated_data, masquer="*"))
            serializer.save()
            journal.tracer(request.user, journal.MODIFICATION, examen, {"champs": champs})
        return Response(ExamenFileLabo(examen).data)


class Historique(APIView):
    domaines = (LABORATOIRE,)

    def get(self, request):
        examens = examens_du_centre(request).filter(date_examen__isnull=False).order_by("-date_examen")
        q = request.query_params.get("q", "").strip()
        if q:
            patients = [p.pk for p in services.rechercher_patients(q, 50)]
            examens = examens.filter(
                Q(visite__patient__in=patients) | Q(visite__numero_ordre__icontains=q) | Q(type_examen__icontains=q)
            )
        return Response(ExamenFileLabo(examens[:60], many=True).data)


class Suivi(APIView):
    """Compteurs du mois : paludisme, glycémie, MILDA, CDIP."""

    domaines = (LABORATOIRE,)

    def get(self, request):
        maintenant = timezone.localtime()
        debut = maintenant.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        faits = examens_du_centre(request).filter(date_examen__gte=debut)
        totaux = faits.aggregate(
            tdr=Count("pk", filter=Q(type_examen__icontains="TDR")),
            goutte=Count("pk", filter=Q(type_examen__icontains="goutte")),
            glycemie=Count("pk", filter=Q(type_examen__icontains="glycémie")),
            milda=Count("pk", filter=Q(milda=True)),
            cdip_propose=Count("pk", filter=Q(cdip_propose=True)),
            cdip_realise=Count("pk", filter=Q(cdip_realise=True)),
        )
        par_specialite = {
            l["specialite_labo"]: l["n"]
            for l in faits.order_by().values("specialite_labo").annotate(n=Count("pk"))
        }
        return Response({"totaux": totaux, "par_specialite": [
            {"specialite": s, "nombre": par_specialite.get(s, 0)} for s, _ in ExamenComplementaire.SPECIALITES
        ]})


FORMATS = {b"%PDF": ".pdf", b"\x89PNG": ".png", b"\xff\xd8\xff": ".jpg"}


class PieceJointe(APIView):
    domaines = (LABORATOIRE, MEDECIN)
    parser_classes = [MultiPartParser]

    def get(self, request, pk):
        examen = get_object_or_404(ExamenComplementaire, pk=pk)
        if request.user.role.libelle_role == LABORATOIRE and examen.visite.centre != request.auth.centre:
            raise PermissionDenied()
        fichiers = list(settings.FICHIERS_PRIVES.glob(f"examen-{examen.pk}-*"))
        if not examen.piece_jointe_url or not fichiers:
            raise Http404
        return FileResponse(open(max(fichiers, key=lambda f: f.stat().st_mtime), "rb"))

    @transaction.atomic
    def post(self, request, pk):
        if request.user.role.libelle_role != LABORATOIRE:
            raise PermissionDenied()
        examen = get_object_or_404(examens_du_centre(request), pk=pk, utilisateur_labo=request.user)
        fichier = request.FILES.get("fichier")
        if fichier is None or fichier.size > 5 * 1024 * 1024:
            raise ValidationError("Joignez un fichier de 5 Mo au maximum.")
        entete = fichier.read(8)
        extension = next((e for signature, e in FORMATS.items() if entete.startswith(signature)), None)
        if extension is None:
            raise ValidationError("Formats acceptés : PDF, PNG ou JPEG.")
        fichier.seek(0)
        settings.FICHIERS_PRIVES.mkdir(exist_ok=True)
        for ancien in settings.FICHIERS_PRIVES.glob(f"examen-{examen.pk}-*"):
            ancien.unlink()
        chemin = settings.FICHIERS_PRIVES / f"examen-{examen.pk}-{uuid.uuid4().hex}{extension}"
        with open(chemin, "wb") as sortie:
            for bloc in fichier.chunks():
                sortie.write(bloc)
        examen.piece_jointe_url = f"/api/examens/{examen.pk}/piece-jointe/"
        examen.save(update_fields=["piece_jointe_url"])
        journal.tracer(request.user, journal.MODIFICATION, examen, {"piece_jointe": "ajoutée"})
        return Response({"piece_jointe_url": examen.piece_jointe_url})
