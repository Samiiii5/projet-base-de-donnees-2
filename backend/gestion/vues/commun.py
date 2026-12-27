"""Ce que plusieurs postes partagent : listes, signalements, documents imprimables."""
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .. import journal, referentiels
from ..models import AvisPatient, CentreSante, Consultation, Document, JournalAudit, Medicament, Visite
from ..permissions import ADMINISTRATION, LABORATOIRE, MEDECIN, SERVICES, TOUS
from ..serializers import (
    ConsultationSerializer, DocumentSerializer, ExamenSerializer, MedicamentSerializer, PatientIdentite,
    PrescriptionSerializer,
)
from ..services import est_validee
from .session import VuePublique


def valider(classe, request, instance=None, **options):
    serializer = classe(instance, data=request.data, **options)
    serializer.is_valid(raise_exception=True)
    return serializer


def entier(valeur, defaut=1, mini=1, maxi=10**9):
    try:
        return max(mini, min(maxi, int(valeur)))
    except (TypeError, ValueError):
        return defaut


class Listes(APIView):
    domaines = TOUS

    def get(self, request):
        donnees = referentiels.listes()
        service = request.user.role.libelle_role
        donnees["centres"] = [{"id": c.pk, "nom": c.nom_centre} for c in CentreSante.objects.all()]
        # Le catalogue d'examens et les médicaments ne partent qu'aux métiers du soin.
        if service in (MEDECIN, LABORATOIRE, ADMINISTRATION):
            donnees["types_examens"] = referentiels.lire("TYPES_EXAMENS")
        if service in (MEDECIN, ADMINISTRATION):
            donnees["medicaments"] = MedicamentSerializer(Medicament.objects.all(), many=True).data
        if service in ("CAISSE", ADMINISTRATION):
            donnees["tarifs"] = referentiels.lire("TARIFS")
        return Response(donnees)


# --- Signalements -----------------------------------------------------------

class SaisieSignalement(serializers.Serializer):
    reference = serializers.CharField(max_length=80, allow_blank=True, default="")
    description = serializers.CharField(max_length=1000)
    urgent = serializers.BooleanField(default=False)


def signalements_complets(lignes):
    """Associe à chaque signalement ses suites, lues dans le journal."""
    lignes = list(lignes)
    suites = {}
    cibles = [f"SIGNALEMENT:{l.pk}" for l in lignes]
    for s in (
        JournalAudit.objects.filter(operation=journal.SUIVI_SIGNALEMENT, objet_cible__in=cibles)
        .select_related("utilisateur").order_by("id_journal")
    ):
        suites.setdefault(s.objet_cible, []).append(s)
    resultat = []
    for ligne in lignes:
        fil = suites.get(f"SIGNALEMENT:{ligne.pk}", [])
        statut = "NOUVEAU"
        for s in fil:
            statut = {"INTERPELLATION": "EN_COURS", "REPONSE": "REPONDU", "RESOLU": "RESOLU", "REJETE": "REJETE"}[
                s.details["action"]
            ]
        resultat.append({
            "id": ligne.pk,
            "date": ligne.date_heure,
            "auteur": ligne.utilisateur.nom_complet,
            "id_auteur": ligne.utilisateur_id,
            "service": SERVICES.get(ligne.details.get("service"), ""),
            "centre": ligne.details.get("centre"),
            "reference": ligne.details.get("reference"),
            "description": ligne.details.get("description"),
            "urgent": ligne.details.get("urgent", False),
            "statut": statut,
            "suites": [
                {
                    "date": s.date_heure, "auteur": s.utilisateur.nom_complet, "action": s.details["action"],
                    "message": s.details.get("message", ""), "destinataire": s.details.get("destinataire_nom"),
                    "id_destinataire": s.details.get("destinataire"),
                }
                for s in fil
            ],
        })
    return resultat


class Signalements(APIView):
    """Côté poste : signaler une erreur, lire et répondre aux messages reçus."""

    domaines = TOUS

    def get(self, request):
        moi = request.user.pk
        interpelle = JournalAudit.objects.filter(
            operation=journal.SUIVI_SIGNALEMENT, details__destinataire=moi
        ).values_list("objet_cible", flat=True)
        ids = [int(c.split(":")[1]) for c in interpelle]
        lignes = JournalAudit.objects.filter(operation=journal.SIGNALEMENT).filter(
            Q(utilisateur=moi) | Q(pk__in=ids)
        ).select_related("utilisateur")[:50]
        fils = signalements_complets(lignes)
        for f in fils:
            derniere = f["suites"][-1] if f["suites"] else None
            f["a_repondre"] = bool(
                derniere and derniere["action"] == "INTERPELLATION" and derniere["id_destinataire"] == moi
            )
        return Response(fils)

    def post(self, request):
        donnees = valider(SaisieSignalement, request).validated_data
        centre = request.auth.centre
        journal.tracer(request.user, journal.SIGNALEMENT, "SIGNALEMENT", {
            **donnees, "service": request.user.role.libelle_role, "centre": centre.nom_centre if centre else None,
        })
        return Response({"message": "Signalement transmis à l'administration."}, status=201)


class ReponseSignalement(APIView):
    domaines = TOUS

    def post(self, request, pk):
        message = str(request.data.get("message") or "").strip()[:1000]
        if not message:
            raise ValidationError({"message": "Écrivez votre réponse."})
        cible = f"SIGNALEMENT:{pk}"
        derniere = JournalAudit.objects.filter(operation=journal.SUIVI_SIGNALEMENT, objet_cible=cible).first()
        if (
            not derniere or derniere.details["action"] != "INTERPELLATION"
            or derniere.details.get("destinataire") != request.user.pk
        ):
            raise PermissionDenied("Aucune question ne vous attend sur ce signalement.")
        journal.tracer(request.user, journal.SUIVI_SIGNALEMENT, cible, {"action": "REPONSE", "message": message})
        return Response(status=204)


# --- Documents imprimables --------------------------------------------------

def contenu_document(document):
    visite = document.visite
    patient = visite.patient
    consultation = Consultation.objects.select_related("utilisateur_praticien").filter(visite=visite).first()
    contenu = {
        "document": DocumentSerializer(document).data,
        "centre": {"nom": visite.centre.nom_centre, "adresse": visite.centre.adresse},
        "patient": {**PatientIdentite(patient).data, "ecole": patient.ecole_departement_classe},
        "visite": {"numero_ordre": visite.numero_ordre, "date": visite.date_heure_arrivee},
        "praticien": consultation.utilisateur_praticien.nom_complet if consultation else None,
    }
    # Chaque document n'embarque que ses propres données (impression sélective).
    if document.type_document == Document.Type.FICHE_VISITE:
        contenu["visite"]["motif"] = visite.motif
        contenu["visite"]["type"] = visite.get_type_visite_display()
        contenu["consultation"] = ConsultationSerializer(consultation).data
        contenu["prescriptions"] = PrescriptionSerializer(
            consultation.prescriptions.select_related("medicament"), many=True
        ).data
    elif document.type_document == Document.Type.RESULTATS:
        faits = visite.examens.filter(date_examen__isnull=False).select_related("utilisateur_labo")
        contenu["examens"] = ExamenSerializer(faits, many=True).data
    return contenu


class Documents(APIView):
    domaines = (MEDECIN, LABORATOIRE)

    @transaction.atomic
    def post(self, request):
        donnees = valider(DocumentSerializer, request).validated_data
        type_ = donnees["type_document"]
        if request.user.role.libelle_role == LABORATOIRE and type_ != Document.Type.RESULTATS:
            raise PermissionDenied("Le laboratoire n'imprime que les résultats d'examens.")
        visite = get_object_or_404(
            Visite.objects.select_related("patient", "centre"),
            pk=entier(request.data.get("id_visite"), 0, 0), centre=request.auth.centre,
        )
        consultation = Consultation.objects.filter(visite=visite).first()
        if type_ == Document.Type.RESULTATS:
            if not visite.examens.filter(date_examen__isnull=False).exists():
                raise ValidationError("Aucun résultat d'examen n'est encore disponible.")
        elif not est_validee(consultation):
            raise ValidationError("Validez d'abord la consultation.")
        if type_ == Document.Type.BILLET_ABSENCE and not visite.patient.en_cours_scolarisation:
            raise ValidationError("Le billet d'absence est réservé aux patients scolarisés.")
        document = Document.objects.create(visite=visite, **donnees)
        document.fichier_url = f"/api/documents/{document.pk}/"
        document.save(update_fields=["fichier_url"])
        journal.tracer(request.user, journal.IMPRESSION, document, {
            "type": document.get_type_document_display(), "visite": visite.numero_ordre,
        })
        return Response(contenu_document(document), status=201)


class DocumentDetail(APIView):
    domaines = (MEDECIN, LABORATOIRE)

    def get(self, request, pk):
        document = get_object_or_404(Document.objects.select_related("visite__patient", "visite__centre"), pk=pk)
        if request.user.role.libelle_role == LABORATOIRE and (
            document.type_document != Document.Type.RESULTATS or document.visite.centre != request.auth.centre
        ):
            raise PermissionDenied()
        journal.tracer(request.user, journal.IMPRESSION, document, {"reimpression": True})
        return Response(contenu_document(document))


# --- Avis anonymes (page publique) ------------------------------------------

class SaisieAvis(serializers.ModelSerializer):
    id_centre = serializers.PrimaryKeyRelatedField(source="centre", queryset=CentreSante.objects.all())
    note_satisfaction = serializers.IntegerField(min_value=1, max_value=5)
    commentaire = serializers.CharField(max_length=1000, allow_blank=True, default="")

    class Meta:
        model = AvisPatient
        fields = ["id_centre", "note_satisfaction", "commentaire"]


class DeposerAvis(VuePublique):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "avis"

    def post(self, request):
        valider(SaisieAvis, request).save()
        return Response({"message": "Merci, votre avis est enregistré."}, status=201)
