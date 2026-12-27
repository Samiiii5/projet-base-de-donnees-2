from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import journal, services
from ..erreurs import Conflit
from ..models import Consultation, ExamenComplementaire, Patient, Prescription, Visite
from ..permissions import MEDECIN
from ..referentiels import SPECIALITE_ORIENTATION
from ..serializers import (
    ConsultationSerializer, DemandeExamen, DocumentSerializer, ExamenSerializer, LignePrescription, PatientIdentite,
    PatientMedical, PrescriptionSerializer, SuiviFeminin, VisiteMedicale,
)
from .commun import valider

ORIENTATIONS = list(SPECIALITE_ORIENTATION.values())
S = Visite.Statut


def visites_medicales():
    return Visite.objects.filter(service_orientation__in=ORIENTATIONS).select_related(
        "patient", "centre", "consultation__utilisateur_praticien"
    )


def visite_du_centre(request, pk, verrou=False):
    if verrou:
        get_object_or_404(Visite.objects.select_for_update(), pk=pk)
    visite = get_object_or_404(visites_medicales(), pk=pk, centre=request.auth.centre)
    if verrou and visite.statut_visite == S.ANNULEE:
        raise Conflit("Cette visite a été annulée par l'accueil.")
    return visite


def episode(visite):
    """Une visite complète, telle qu'elle apparaît dans l'historique du patient."""
    consultation = getattr(visite, "consultation", None)
    return {
        "visite": VisiteMedicale(visite).data,
        "consultation": ConsultationSerializer(consultation).data if consultation else None,
        "examens": ExamenSerializer(visite.examens.all(), many=True).data,
        "prescriptions": PrescriptionSerializer(consultation.prescriptions.all(), many=True).data
        if consultation else [],
        "documents": DocumentSerializer(visite.documents.all(), many=True).data,
    }


def historique(patient, sauf=None):
    visites = (
        patient.visites.exclude(pk=sauf).exclude(statut_visite=S.ANNULEE)
        .select_related("patient", "centre", "consultation__utilisateur_praticien")
        .prefetch_related("examens__utilisateur_labo", "consultation__prescriptions__medicament", "documents")
    )
    return [episode(v) for v in visites[:50]]


class File(APIView):
    domaines = (MEDECIN,)

    def get(self, request):
        debut, _ = services.bornes_du_jour()
        orientation = SPECIALITE_ORIENTATION.get(request.user.specialite)
        ouvertes = [S.EN_ATTENTE, S.EN_COURS, S.ATTENTE_RESULTATS, S.RESULTATS_PRETS]
        visites = visites_medicales().filter(centre=request.auth.centre).filter(
            # Un patient en cours de prise en charge la veille (garde de nuit) reste visible.
            Q(statut_visite__in=ouvertes[1:]) | Q(statut_visite=S.EN_ATTENTE, date_heure_arrivee__gte=debut)
        ).order_by("date_heure_arrivee")
        vues_du_jour = visites_medicales().filter(
            centre=request.auth.centre, consultation__utilisateur_praticien=request.user,
            consultation__date_consultation__gte=debut, statut_visite__in=[S.A_LA_CAISSE, S.TERMINEE],
        ).order_by("-consultation__date_consultation")
        return Response({
            "ma_specialite": orientation,
            "file": VisiteMedicale(visites, many=True).data,
            "vues_aujourdhui": VisiteMedicale(vues_du_jour, many=True).data,
        })


class RecherchePatients(APIView):
    domaines = (MEDECIN,)

    def get(self, request):
        return Response(PatientIdentite(
            services.rechercher_patients(request.query_params.get("q", "")), many=True
        ).data)


class DossierPatient(APIView):
    domaines = (MEDECIN,)

    def get(self, request, pk):
        patient = get_object_or_404(Patient, pk=pk)
        journal.tracer(request.user, journal.LECTURE_DOSSIER, patient)
        return Response({"patient": PatientMedical(patient).data, "historique": historique(patient)})


class Dossier(APIView):
    domaines = (MEDECIN,)

    def get(self, request, pk):
        visite = visite_du_centre(request, pk)
        journal.tracer(request.user, journal.LECTURE_DOSSIER, visite.patient, {"visite": visite.numero_ordre})
        return Response({
            "patient": PatientMedical(visite.patient).data,
            **episode(visite),
            "historique": historique(visite.patient, sauf=visite.pk),
        })


def verifier_auteur(request, consultation):
    """Avant validation, un confrère peut prendre la suite (garde) ; après, seul
    l'auteur corrige sa consultation."""
    if services.est_validee(consultation) and consultation.utilisateur_praticien_id != request.user.pk:
        raise PermissionDenied("Seul le praticien qui a validé cette consultation peut la modifier.")


def enregistrer(request, visite):
    """Crée ou met à jour la consultation, sans la valider."""
    consultation = Consultation.objects.filter(visite=visite).first()
    if consultation:
        verifier_auteur(request, consultation)
    serializer = valider(ConsultationSerializer, request, consultation, partial=True)
    suivi = None
    if visite.patient.sexe == "F":
        suivi = valider(SuiviFeminin, request, visite, partial=True)
    medical = valider(PatientMedical, request, visite.patient, partial=True)

    modifies = []
    if consultation:
        modifies += list(journal.differences(consultation, serializer.validated_data, masquer="*"))
        serializer.save(utilisateur_praticien=request.user)
    else:
        consultation = serializer.save(visite=visite, utilisateur_praticien=request.user)
        journal.tracer(request.user, journal.CREATION, consultation, {"visite": visite.numero_ordre})
    if suivi:
        modifies += list(journal.differences(visite, suivi.validated_data, masquer="*"))
        suivi.save()
    modifies += list(journal.differences(visite.patient, medical.validated_data, masquer="*"))
    medical.save()
    if modifies:
        journal.tracer(request.user, journal.MODIFICATION, consultation, {"champs": modifies})
    return consultation


class SaisieConsultation(APIView):
    """PUT : brouillon (le patient reste dans la file). POST : validation."""

    domaines = (MEDECIN,)

    @transaction.atomic
    def put(self, request, pk):
        visite = visite_du_centre(request, pk, verrou=True)
        deja = Consultation.objects.filter(visite=visite).first()
        # Le brouillon ne porte jamais le diagnostic : c'est lui qui marque la validation.
        if services.est_validee(deja):
            raise Conflit("Cette consultation est déjà validée.")
        request.data.pop("diagnostic_retenu", None)
        enregistrer(request, visite)
        services.actualiser_statut(visite)
        return Response({"statut_visite": visite.statut_visite})

    @transaction.atomic
    def post(self, request, pk):
        visite = visite_du_centre(request, pk, verrou=True)
        diagnostic = str(request.data.get("diagnostic_retenu") or "").strip()
        if not diagnostic and visite.type_visite == Visite.Type.SOINS:
            if not str(request.data.get("actes_realises") or "").strip():
                raise ValidationError("Indiquez les soins réalisés.")
            request.data["diagnostic_retenu"] = "Soins infirmiers"
        elif not diagnostic:
            raise ValidationError("Indiquez le diagnostic retenu avant de valider.")

        lignes = LignePrescription(data=request.data.get("prescriptions", []), many=True)
        if not lignes.is_valid():
            raise ValidationError(
                "Complétez chaque ligne de prescription : médicament, posologie et quantité."
            )
        nouvelles = {l["medicament"].pk: l for l in lignes.validated_data}
        if len(nouvelles) != len(lignes.validated_data):
            raise ValidationError("Un même médicament figure deux fois dans la prescription.")

        premiere_validation = not services.est_validee(Consultation.objects.filter(visite=visite).first())
        consultation = enregistrer(request, visite)
        if premiere_validation:
            consultation.date_consultation = timezone.now()
            consultation.save(update_fields=["date_consultation"])
            services.facturer_consultation(visite, request.user)
        self._synchroniser_prescriptions(request.user, consultation, nouvelles)
        services.actualiser_statut(visite)
        return Response({"statut_visite": visite.statut_visite})

    @staticmethod
    def _synchroniser_prescriptions(agent, consultation, nouvelles):
        """Dès cet enregistrement, l'ordonnance apparaît dans la file de la pharmacie."""
        existantes = {p.medicament_id: p for p in consultation.prescriptions.select_for_update()}
        changement = False
        for id_medicament, ligne in existantes.items():
            nouvelle = nouvelles.pop(id_medicament, None)
            modifiee = nouvelle is None or any(
                getattr(ligne, c) != v for c, v in nouvelle.items() if c != "medicament"
            )
            if not modifiee:
                continue
            if ligne.date_delivrance:
                raise Conflit("Un médicament déjà délivré par la pharmacie ne peut plus être modifié.")
            changement = True
            if nouvelle is None:
                Prescription.objects.filter(pk=ligne.pk).delete()
            else:
                Prescription.objects.filter(pk=ligne.pk).update(
                    **{c: v for c, v in nouvelle.items() if c != "medicament"}
                )
        for ligne in nouvelles.values():
            changement = True
            Prescription.objects.create(consultation=consultation, **ligne)
        if changement:
            journal.tracer(agent, journal.MODIFICATION, f"PRESCRIPTION:{consultation.pk}", {
                "lignes": consultation.prescriptions.count(),
            })


class DemanderExamens(APIView):
    domaines = (MEDECIN,)

    def get(self, request, pk):
        """Interrogé en continu pendant la consultation : les résultats arrivent seuls."""
        visite = visite_du_centre(request, pk)
        return Response(ExamenSerializer(visite.examens.select_related("utilisateur_labo"), many=True).data)

    @transaction.atomic
    def post(self, request, pk):
        visite = visite_du_centre(request, pk, verrou=True)
        demandes = DemandeExamen(data=request.data.get("examens", []), many=True, allow_empty=False)
        if not demandes.is_valid():
            raise ValidationError("Choisissez au moins un examen.")
        consultation = Consultation.objects.filter(visite=visite).first()
        if consultation:
            verifier_auteur(request, consultation)
        else:
            Consultation.objects.create(visite=visite, utilisateur_praticien=request.user)
        exterieur = visite.patient.categorie_patient == "Patient extérieur"
        for demande in demandes.validated_data:
            examen = ExamenComplementaire.objects.create(visite=visite, patient_exterieur=exterieur, **demande)
            journal.tracer(request.user, journal.CREATION, examen, {"visite": visite.numero_ordre})
        services.actualiser_statut(visite)
        return Response(ExamenSerializer(visite.examens.all(), many=True).data, status=201)


class AnnulerExamen(APIView):
    domaines = (MEDECIN,)

    @transaction.atomic
    def delete(self, request, pk):
        examen = get_object_or_404(
            ExamenComplementaire.objects.select_for_update(), pk=pk, visite__centre=request.auth.centre,
            visite__service_orientation__in=ORIENTATIONS,
        )
        if examen.date_examen:
            raise Conflit("Le laboratoire a déjà rendu ce résultat.")
        visite = examen.visite
        journal.tracer(request.user, journal.SUPPRESSION, examen, {"visite": visite.numero_ordre})
        examen.delete()
        services.actualiser_statut(visite)
        return Response(status=204)
