"""Un sérialiseur par métier. Le cloisonnement repose sur des listes de champs
explicites : ajouter une colonne à une table ne l'expose à personne par défaut."""
from django.utils import timezone
from rest_framework import serializers

from .models import (
    Consultation, Document, ExamenComplementaire, Medicament, Patient, Prescription, PrestationFinanciere, Visite,
)

IDENTITE = [
    "id_patient", "nom", "prenoms", "sexe", "age", "date_naissance", "categorie_patient",
    "matricule_ou_carte_etudiant",
]
ADMINISTRATIF = IDENTITE + [
    "lieu_naissance", "tranche_age", "profession", "service_personnel", "en_cours_scolarisation", "nationalite",
    "residence_habituelle", "residence_actuelle", "statut_conjugal", "type_population", "contacts",
    "protection_sociale", "num_cmu", "personne_urgence_nom_contact", "ecole_departement_classe",
]
MEDICAL_PATIENT = ["groupe_sanguin_rhesus", "electrophorese_hb"]


class PatientIdentite(serializers.ModelSerializer):
    """Pharmacie et Laboratoire."""

    class Meta:
        model = Patient
        fields = IDENTITE


class PatientCaisse(serializers.ModelSerializer):
    class Meta:
        model = Patient
        fields = IDENTITE + ["protection_sociale", "num_cmu"]


class PatientAdministratif(serializers.ModelSerializer):
    """Accueil et Administration : aucune donnée médicale (groupe sanguin et
    électrophorèse compris)."""

    age = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=120)

    class Meta:
        model = Patient
        fields = ADMINISTRATIF
        read_only_fields = ["tranche_age", "type_population"]

    def validate_date_naissance(self, valeur):
        if valeur and valeur > timezone.localdate():
            raise serializers.ValidationError("La date de naissance ne peut pas être dans le futur.")
        if valeur and valeur.year < 1900:
            raise serializers.ValidationError("Vérifiez l'année de naissance.")
        return valeur

    def validate_nom(self, valeur):
        return valeur.strip().upper()

    def validate_prenoms(self, valeur):
        return " ".join(valeur.split())

    def validate(self, donnees):
        def valeur(champ):
            return donnees.get(champ, getattr(self.instance, champ, None))

        if valeur("date_naissance") is None and valeur("age") is None:
            raise serializers.ValidationError("Indiquez la date de naissance ou, à défaut, l'âge.")
        if "age" in donnees and donnees["age"] is None:
            donnees.pop("age")
        if valeur("protection_sociale") in ("CMU", "CMU_AP") and not valeur("num_cmu"):
            raise serializers.ValidationError("Indiquez le numéro CMU.")
        return donnees


class PatientMedical(serializers.ModelSerializer):
    class Meta:
        model = Patient
        fields = ADMINISTRATIF + MEDICAL_PATIENT
        read_only_fields = ADMINISTRATIF


class LibellesVisite(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source="get_type_visite_display", read_only=True)
    orientation_libelle = serializers.CharField(source="get_service_orientation_display", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_visite_display", read_only=True)
    centre = serializers.CharField(source="centre.nom_centre", read_only=True)


SOCLE_VISITE = [
    "id_visite", "numero_ordre", "date_heure_arrivee", "type_visite", "type_libelle", "statut_visite",
    "statut_libelle", "centre",
]


class VisiteAccueil(LibellesVisite):
    patient = PatientIdentite(read_only=True)

    class Meta:
        model = Visite
        fields = SOCLE_VISITE + ["mode_entree", "motif", "service_orientation", "orientation_libelle", "patient"]
        read_only_fields = ["numero_ordre", "date_heure_arrivee", "statut_visite"]
        extra_kwargs = {"motif": {"required": False}}

    def validate(self, donnees):
        type_ = donnees.get("type_visite", getattr(self.instance, "type_visite", None))
        orientation = donnees.get("service_orientation", getattr(self.instance, "service_orientation", None))
        motif = donnees.get("motif", getattr(self.instance, "motif", ""))
        if type_ == Visite.Type.CONSULTANT and orientation != Visite.Orientation.LABORATOIRE and not motif:
            raise serializers.ValidationError("Indiquez le motif de la visite.")
        return donnees


class VisiteAdministration(LibellesVisite):
    class Meta:
        model = Visite
        fields = SOCLE_VISITE + ["mode_entree", "service_orientation", "orientation_libelle"]
        read_only_fields = ["numero_ordre", "date_heure_arrivee", "statut_visite"]


class VisiteCaisse(LibellesVisite):
    """Ni motif, ni service d'orientation : la caisse ne voit que l'identité et les montants."""

    patient = PatientCaisse(read_only=True)
    prestations = serializers.SerializerMethodField()

    class Meta:
        model = Visite
        fields = ["id_visite", "numero_ordre", "date_heure_arrivee", "centre", "patient", "prestations"]

    def get_prestations(self, visite):
        return PrestationSerializer(visite.prestations.all(), many=True).data


class PrestationSerializer(serializers.ModelSerializer):
    mode_libelle = serializers.CharField(source="get_mode_prise_en_charge_display", read_only=True)
    reste_a_payer = serializers.IntegerField(read_only=True)

    class Meta:
        model = PrestationFinanciere
        fields = [
            "id_prestation", "nature_prestation", "cout_unitaire", "mode_prise_en_charge", "mode_libelle",
            "montant_recu", "part_structure", "date_facturation", "reste_a_payer",
        ]
        read_only_fields = ["montant_recu", "part_structure", "date_facturation"]


class VisiteMedicale(LibellesVisite):
    patient = PatientIdentite(read_only=True)
    praticien = serializers.SerializerMethodField()

    class Meta:
        model = Visite
        fields = SOCLE_VISITE + [
            "mode_entree", "motif", "service_orientation", "orientation_libelle", "grossesse",
            "date_dernieres_regles", "patient", "praticien",
        ]

    def get_praticien(self, visite):
        consultation = getattr(visite, "consultation", None)
        return consultation.utilisateur_praticien.nom_complet if consultation else None


class PrescriptionSerializer(serializers.ModelSerializer):
    id_medicament = serializers.IntegerField(source="medicament_id", read_only=True)
    medicament = serializers.CharField(source="medicament.nom_medicament", read_only=True)
    forme_dosage = serializers.CharField(source="medicament.forme_dosage", read_only=True)
    reference_api = serializers.CharField(source="medicament.reference_api", read_only=True)

    class Meta:
        model = Prescription
        fields = [
            "id_medicament", "medicament", "forme_dosage", "reference_api", "posologie", "voie_administration",
            "duree", "quantite_prescrite", "quantite_delivree", "date_delivrance",
        ]


class LignePrescription(serializers.ModelSerializer):
    """Saisie d'une ligne de la Conduite à tenir."""

    id_medicament = serializers.PrimaryKeyRelatedField(source="medicament", queryset=Medicament.objects.all())

    class Meta:
        model = Prescription
        fields = ["id_medicament", "posologie", "voie_administration", "duree", "quantite_prescrite"]
        extra_kwargs = {"quantite_prescrite": {"min_value": 1, "max_value": 10000}}


class ConsultationSerializer(serializers.ModelSerializer):
    praticien = serializers.CharField(source="utilisateur_praticien.nom_complet", read_only=True)
    id_praticien = serializers.IntegerField(source="utilisateur_praticien_id", read_only=True)

    class Meta:
        model = Consultation
        fields = [
            "id_consultation", "date_consultation", "symptomes", "antecedents_medicaux",
            "antecedents_chirurgicaux_gyneco", "modes_de_vie", "recherche_tuberculose", "examen_physique",
            "diagnostic_retenu", "autres_pathologies", "actes_realises", "conseils_hygieno_dietetiques",
            "praticien", "id_praticien",
        ]
        read_only_fields = ["date_consultation"]


class SuiviFeminin(serializers.ModelSerializer):
    class Meta:
        model = Visite
        fields = ["grossesse", "date_dernieres_regles"]

    def validate_date_dernieres_regles(self, valeur):
        if valeur and valeur > timezone.localdate():
            raise serializers.ValidationError("Cette date ne peut pas être dans le futur.")
        return valeur


class ExamenSerializer(serializers.ModelSerializer):
    """Laboratoire et Corps médical."""

    agent_labo = serializers.CharField(source="utilisateur_labo.nom_complet", read_only=True, default=None)
    id_agent_labo = serializers.IntegerField(source="utilisateur_labo_id", read_only=True)

    class Meta:
        model = ExamenComplementaire
        fields = [
            "id_examen", "specialite_labo", "type_examen", "date_demande", "date_examen", "lieu_realisation",
            "resultat", "interpretation", "cotation_b", "patient_exterieur", "milda", "cdip_propose",
            "cdip_realise", "code_depistage_client", "piece_jointe_url", "agent_labo", "id_agent_labo",
        ]
        read_only_fields = ["date_demande", "date_examen", "patient_exterieur", "piece_jointe_url"]


class DemandeExamen(serializers.ModelSerializer):
    class Meta:
        model = ExamenComplementaire
        fields = ["specialite_labo", "type_examen"]


class ResultatExamen(serializers.ModelSerializer):
    class Meta:
        model = ExamenComplementaire
        fields = [
            "lieu_realisation", "resultat", "interpretation", "cotation_b", "milda", "cdip_propose", "cdip_realise",
            "code_depistage_client",
        ]
        extra_kwargs = {
            "resultat": {"required": True, "allow_blank": False},
            "lieu_realisation": {"required": True, "allow_blank": False},
            "cotation_b": {"max_value": 1000},
        }

    def validate(self, donnees):
        if donnees.get("cdip_realise") and not donnees.get("cdip_propose", getattr(self.instance, "cdip_propose", False)):
            donnees["cdip_propose"] = True
        return donnees


class ExamenFileLabo(ExamenSerializer):
    visite = serializers.SerializerMethodField()
    patient = PatientIdentite(source="visite.patient", read_only=True)

    class Meta(ExamenSerializer.Meta):
        fields = ExamenSerializer.Meta.fields + ["visite", "patient"]

    def get_visite(self, examen):
        return {"id_visite": examen.visite_id, "numero_ordre": examen.visite.numero_ordre}


class VisiteLabo(LibellesVisite):
    patient = PatientIdentite(read_only=True)

    class Meta:
        model = Visite
        fields = ["id_visite", "numero_ordre", "date_heure_arrivee", "patient"]


class OrdonnancePharmacie(serializers.ModelSerializer):
    """Conduite à tenir + identité. Aucun champ clinique de la consultation."""

    patient = PatientIdentite(source="visite.patient", read_only=True)
    numero_ordre = serializers.CharField(source="visite.numero_ordre", read_only=True)
    prescripteur = serializers.CharField(source="utilisateur_praticien.nom_complet", read_only=True)
    lignes = PrescriptionSerializer(source="prescriptions", many=True, read_only=True)

    class Meta:
        model = Consultation
        fields = ["id_consultation", "date_consultation", "numero_ordre", "prescripteur", "patient", "lignes"]


class DocumentSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source="get_type_document_display", read_only=True)

    class Meta:
        model = Document
        fields = ["id_document", "type_document", "type_libelle", "date_generation", "date_debut", "date_fin", "fichier_url"]
        read_only_fields = ["date_generation", "fichier_url"]

    def validate(self, donnees):
        if donnees.get("type_document") == Document.Type.BILLET_ABSENCE:
            debut, fin = donnees.get("date_debut"), donnees.get("date_fin")
            if not debut or not fin:
                raise serializers.ValidationError("Indiquez les dates de début et de fin de l'absence.")
            if fin < debut:
                raise serializers.ValidationError("La date de fin doit suivre la date de début.")
        else:
            donnees["date_debut"] = donnees["date_fin"] = None
        return donnees


class MedicamentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Medicament
        fields = ["id_medicament", "nom_medicament", "forme_dosage", "reference_api"]
