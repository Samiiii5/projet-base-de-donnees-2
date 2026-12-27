"""Les 13 tables du MLDR (cahier des charges V2, section 3) — ni plus, ni moins.

Les constantes physiques (température, poids, tension artérielle) restent sur le
carnet du patient : aucun champ ne leur est réservé ici, volontairement.
"""
from datetime import date

from django.db import models
from django.utils import timezone


def choix(*valeurs):
    return [(v, v) for v in valeurs]


TRANCHES_AGE = ["0-4 ans", "5-9 ans", "10-14 ans", "15-19 ans", "20-24 ans", "25-49 ans", "50 ans et plus"]


def tranche_pour(age):
    if age is None:
        return ""
    for limite, tranche in zip((4, 9, 14, 19, 24, 49), TRANCHES_AGE):
        if age <= limite:
            return tranche
    return TRANCHES_AGE[-1]


def age_au(naissance, jour):
    return jour.year - naissance.year - ((jour.month, jour.day) < (naissance.month, naissance.day))


class ProtectionSociale(models.TextChoices):
    NON_ASSURE = "NON_ASSURE", "Non assuré"
    CMU = "CMU", "CMU"
    AP = "AP", "Assurance privée (AP)"
    CMU_AP = "CMU_AP", "CMU + AP"
    INDIGENT = "INDIGENT", "Indigent"


class CentreSante(models.Model):
    id_centre = models.BigAutoField(primary_key=True)
    nom_centre = models.CharField(max_length=100, unique=True)
    adresse = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "centre_sante"
        ordering = ["id_centre"]

    def __str__(self):
        return self.nom_centre


class Role(models.Model):
    """`permissions` porte les domaines ouverts au rôle et l'empreinte du code
    d'accès commun au service : {"domaines": [...], "code_service_hash": "..."}."""

    id_role = models.BigAutoField(primary_key=True)
    libelle_role = models.CharField(max_length=30, unique=True)
    permissions = models.JSONField(default=dict)

    class Meta:
        db_table = "role"
        ordering = ["id_role"]

    def __str__(self):
        return self.libelle_role


class Utilisateur(models.Model):
    class Statut(models.TextChoices):
        ACTIF = "ACTIF", "Actif"
        INACTIF = "INACTIF", "Désactivé"
        SUPPRIME = "SUPPRIME", "Supprimé"

    id_utilisateur = models.BigAutoField(primary_key=True)
    nom_complet = models.CharField(max_length=150)
    identifiant_connexion = models.CharField(max_length=60, unique=True)
    mot_de_passe_hash = models.CharField(max_length=255)
    specialite = models.CharField(max_length=60, blank=True)
    statut_compte = models.CharField(max_length=10, choices=Statut.choices, default=Statut.ACTIF)
    role = models.ForeignKey(Role, models.PROTECT, db_column="id_role", related_name="utilisateurs")
    # NULL = agent affecté aux deux centres
    centre = models.ForeignKey(
        CentreSante, models.PROTECT, db_column="id_centre", null=True, blank=True, related_name="utilisateurs"
    )

    class Meta:
        db_table = "utilisateur"
        ordering = ["nom_complet"]

    is_authenticated = True  # attendu par Django REST Framework

    def __str__(self):
        return self.nom_complet


class JournalAudit(models.Model):
    """Registre en ajout seul : une ligne écrite n'est plus jamais modifiée.

    Il porte aussi, faute de table dédiée dans le MLDR, les sessions ouvertes, les
    signalements d'erreurs et les versions des référentiels (voir journal.py)."""

    id_journal = models.BigAutoField(primary_key=True)
    date_heure = models.DateTimeField(default=timezone.now)
    operation = models.CharField(max_length=30)
    objet_cible = models.CharField(max_length=120)
    details = models.JSONField(default=dict, blank=True)
    # NULL uniquement pour un échec de connexion avec un identifiant inconnu
    utilisateur = models.ForeignKey(
        Utilisateur, models.PROTECT, db_column="id_utilisateur", null=True, related_name="journal"
    )

    class Meta:
        db_table = "journal_audit"
        ordering = ["-date_heure", "-id_journal"]
        indexes = [
            models.Index(fields=["objet_cible", "operation"], name="journal_objet_idx"),
            models.Index(fields=["operation", "date_heure"], name="journal_operation_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Le journal d'audit ne peut pas être modifié.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("Le journal d'audit ne peut pas être effacé.")


class AvisPatient(models.Model):
    """Anonyme : aucun lien vers PATIENT, aucune adresse technique conservée."""

    id_avis = models.BigAutoField(primary_key=True)
    note_satisfaction = models.PositiveSmallIntegerField()
    commentaire = models.TextField(blank=True)
    date_avis = models.DateField(default=timezone.localdate)
    centre = models.ForeignKey(CentreSante, models.PROTECT, db_column="id_centre", related_name="avis")

    class Meta:
        db_table = "avis_patient"
        ordering = ["-date_avis", "-id_avis"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(note_satisfaction__gte=1, note_satisfaction__lte=5), name="avis_note_1_5"
            )
        ]


class Patient(models.Model):
    CATEGORIES = choix(
        "Étudiant", "Enseignant", "Personnel administratif et technique", "Famille du personnel", "Patient extérieur"
    )
    SEXES = [("F", "Féminin"), ("M", "Masculin")]
    CONJUGAL = choix("Célibataire", "Marié(e)", "Union libre", "Divorcé(e)", "Veuf(ve)")
    GROUPES = choix("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")

    id_patient = models.BigAutoField(primary_key=True)
    nom = models.CharField(max_length=80)
    prenoms = models.CharField(max_length=120)
    date_naissance = models.DateField(null=True, blank=True)
    lieu_naissance = models.CharField(max_length=100, blank=True)
    age = models.PositiveSmallIntegerField()
    tranche_age = models.CharField(max_length=20, choices=choix(*TRANCHES_AGE))
    sexe = models.CharField(max_length=1, choices=SEXES)
    profession = models.CharField(max_length=100, blank=True)
    service_personnel = models.CharField(max_length=100, blank=True)
    en_cours_scolarisation = models.BooleanField(default=False)
    nationalite = models.CharField(max_length=60, blank=True, default="Ivoirienne")
    residence_habituelle = models.CharField(max_length=120, blank=True)
    residence_actuelle = models.CharField(max_length=120, blank=True)
    statut_conjugal = models.CharField(max_length=20, choices=CONJUGAL, blank=True)
    categorie_patient = models.CharField(max_length=40, choices=CATEGORIES)
    type_population = models.CharField(max_length=30, blank=True)
    contacts = models.CharField(max_length=80, blank=True)
    protection_sociale = models.CharField(
        max_length=12, choices=ProtectionSociale.choices, default=ProtectionSociale.NON_ASSURE
    )
    num_cmu = models.CharField(max_length=40, blank=True)
    groupe_sanguin_rhesus = models.CharField(max_length=3, choices=GROUPES, blank=True)
    electrophorese_hb = models.CharField(max_length=20, blank=True)
    personne_urgence_nom_contact = models.CharField(max_length=150, blank=True)
    matricule_ou_carte_etudiant = models.CharField(max_length=40, blank=True, db_index=True)
    ecole_departement_classe = models.CharField(max_length=120, blank=True)

    class Meta:
        db_table = "patient"
        ordering = ["nom", "prenoms"]
        indexes = [models.Index(fields=["nom", "prenoms"], name="patient_identite_idx")]

    def save(self, *args, **kwargs):
        # Valeurs déduites : l'agent ne les saisit jamais.
        if self.date_naissance:
            self.age = max(0, age_au(self.date_naissance, date.today()))
        self.tranche_age = tranche_pour(self.age)
        exterieur = self.categorie_patient == "Patient extérieur"
        self.type_population = "Population extérieure" if exterieur else "Communauté INP-HB"
        if self.protection_sociale not in (ProtectionSociale.CMU, ProtectionSociale.CMU_AP):
            self.num_cmu = ""
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nom} {self.prenoms}"


class Visite(models.Model):
    class Type(models.TextChoices):
        CONSULTANT = "CONSULTANT", "Première consultation"
        CONTROLE = "CONTROLE", "Visite de contrôle"
        SOINS = "SOINS", "Soins infirmiers"

    class Orientation(models.TextChoices):
        MEDECINE = "MEDECINE", "Médecine générale"
        ORL = "ORL", "ORL"
        ODONTOLOGIE = "ODONTOLOGIE", "Dentiste"
        SOINS = "SOINS", "Soins infirmiers"
        LABORATOIRE = "LABORATOIRE", "Laboratoire"

    class Statut(models.TextChoices):
        EN_ATTENTE = "EN_ATTENTE", "En attente"
        EN_COURS = "EN_COURS", "En cours"
        ATTENTE_RESULTATS = "ATTENTE_RESULTATS", "Attend ses résultats"
        RESULTATS_PRETS = "RESULTATS_PRETS", "Résultats prêts"
        A_LA_CAISSE = "A_LA_CAISSE", "À la caisse"
        TERMINEE = "TERMINEE", "Terminée"
        ANNULEE = "ANNULEE", "Annulée"

    MODES_ENTREE = choix("Venu de lui-même", "Référé", "Évacué", "Urgence")

    id_visite = models.BigAutoField(primary_key=True)
    numero_ordre = models.CharField(max_length=20)
    date_heure_arrivee = models.DateTimeField(default=timezone.now, db_index=True)
    mode_entree = models.CharField(max_length=30, choices=MODES_ENTREE, default="Venu de lui-même")
    type_visite = models.CharField(max_length=12, choices=Type.choices)
    motif = models.CharField(max_length=255, blank=True)
    service_orientation = models.CharField(max_length=12, choices=Orientation.choices)
    statut_visite = models.CharField(max_length=18, choices=Statut.choices, default=Statut.EN_ATTENTE)
    grossesse = models.BooleanField(null=True, blank=True)
    date_dernieres_regles = models.DateField(null=True, blank=True)
    patient = models.ForeignKey(Patient, models.PROTECT, db_column="id_patient", related_name="visites")
    centre = models.ForeignKey(CentreSante, models.PROTECT, db_column="id_centre", related_name="visites")
    utilisateur_accueil = models.ForeignKey(
        Utilisateur, models.PROTECT, db_column="id_utilisateur_accueil", related_name="visites_enregistrees"
    )

    class Meta:
        db_table = "visite"
        ordering = ["-date_heure_arrivee"]
        constraints = [models.UniqueConstraint(fields=["centre", "numero_ordre"], name="visite_numero_unique")]
        indexes = [models.Index(fields=["centre", "statut_visite"], name="visite_file_idx")]


class Document(models.Model):
    class Type(models.TextChoices):
        FICHE_VISITE = "FICHE_VISITE", "Fiche de visite"
        RESULTATS = "RESULTATS", "Résultats d'examens"
        BILLET_ABSENCE = "BILLET_ABSENCE", "Billet d'absence"

    id_document = models.BigAutoField(primary_key=True)
    type_document = models.CharField(max_length=15, choices=Type.choices)
    date_generation = models.DateTimeField(default=timezone.now)
    date_debut = models.DateField(null=True, blank=True)
    date_fin = models.DateField(null=True, blank=True)
    fichier_url = models.CharField(max_length=255, blank=True)
    visite = models.ForeignKey(Visite, models.PROTECT, db_column="id_visite", related_name="documents")

    class Meta:
        db_table = "document"
        ordering = ["-date_generation"]


class Consultation(models.Model):
    TUBERCULOSE = choix("Non recherchée", "Recherchée - négative", "Recherchée - suspicion")

    id_consultation = models.BigAutoField(primary_key=True)
    date_consultation = models.DateTimeField(default=timezone.now)
    symptomes = models.TextField(blank=True)
    antecedents_medicaux = models.TextField(blank=True)
    antecedents_chirurgicaux_gyneco = models.TextField(blank=True)
    modes_de_vie = models.TextField(blank=True)
    recherche_tuberculose = models.CharField(max_length=30, choices=TUBERCULOSE, default="Non recherchée")
    examen_physique = models.TextField(blank=True)
    # Vide tant que la consultation n'est pas validée
    diagnostic_retenu = models.CharField(max_length=255, blank=True)
    autres_pathologies = models.CharField(max_length=255, blank=True)
    actes_realises = models.TextField(blank=True)
    conseils_hygieno_dietetiques = models.TextField(blank=True)
    visite = models.OneToOneField(Visite, models.PROTECT, db_column="id_visite", related_name="consultation")
    utilisateur_praticien = models.ForeignKey(
        Utilisateur, models.PROTECT, db_column="id_utilisateur_praticien", related_name="consultations"
    )

    class Meta:
        db_table = "consultation"
        ordering = ["-date_consultation"]


class ExamenComplementaire(models.Model):
    SPECIALITES = choix(
        "Hématologie", "Biochimie", "Bactériologie-virologie", "Parasitologie", "Immunologie", "Histologie", "Autres"
    )

    id_examen = models.BigAutoField(primary_key=True)
    specialite_labo = models.CharField(max_length=30, choices=SPECIALITES)
    type_examen = models.CharField(max_length=120)
    date_demande = models.DateTimeField(default=timezone.now)
    date_examen = models.DateTimeField(null=True, blank=True)
    lieu_realisation = models.CharField(max_length=120, blank=True)
    resultat = models.TextField(blank=True)
    interpretation = models.TextField(blank=True)
    cotation_b = models.PositiveIntegerField(default=0)
    patient_exterieur = models.BooleanField(default=False)
    milda = models.BooleanField(default=False)
    cdip_propose = models.BooleanField(default=False)
    cdip_realise = models.BooleanField(default=False)
    code_depistage_client = models.CharField(max_length=40, blank=True)
    piece_jointe_url = models.CharField(max_length=255, blank=True)
    visite = models.ForeignKey(Visite, models.PROTECT, db_column="id_visite", related_name="examens")
    # NULL = examen en attente
    utilisateur_labo = models.ForeignKey(
        Utilisateur, models.PROTECT, db_column="id_utilisateur_labo", null=True, blank=True, related_name="examens"
    )

    class Meta:
        db_table = "examen_complementaire"
        ordering = ["date_demande", "id_examen"]


class Medicament(models.Model):
    id_medicament = models.BigAutoField(primary_key=True)
    nom_medicament = models.CharField(max_length=120)
    forme_dosage = models.CharField(max_length=120, blank=True)
    reference_api = models.CharField(max_length=80, blank=True)

    class Meta:
        db_table = "medicament"
        ordering = ["nom_medicament", "forme_dosage"]
        constraints = [
            models.UniqueConstraint(fields=["nom_medicament", "forme_dosage"], name="medicament_unique")
        ]

    def __str__(self):
        return f"{self.nom_medicament} {self.forme_dosage}".strip()


class Prescription(models.Model):
    """Association PRESCRIRE : clé primaire composée (consultation, médicament)."""

    VOIES = choix("Orale", "Injectable", "Cutanée", "Oculaire", "Auriculaire", "Nasale", "Rectale", "Inhalée")

    pk = models.CompositePrimaryKey("consultation_id", "medicament_id")
    consultation = models.ForeignKey(
        Consultation, models.PROTECT, db_column="id_consultation", related_name="prescriptions"
    )
    medicament = models.ForeignKey(
        Medicament, models.PROTECT, db_column="id_medicament", related_name="prescriptions"
    )
    posologie = models.CharField(max_length=200)
    voie_administration = models.CharField(max_length=20, choices=VOIES, default="Orale")
    duree = models.CharField(max_length=60, blank=True)
    quantite_prescrite = models.PositiveIntegerField()
    quantite_delivree = models.PositiveIntegerField(default=0)
    # NULL = ligne pas encore traitée par la pharmacie
    date_delivrance = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "prescription"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantite_delivree__lte=models.F("quantite_prescrite")),
                name="prescription_quantite_coherente",
            )
        ]


class PrestationFinanciere(models.Model):
    NATURES = choix(
        "Consultations", "Accouchement", "Urgences", "Mise en observation", "Laboratoire", "Odontologie",
        "Petite chirurgie", "Autres",
    )

    id_prestation = models.BigAutoField(primary_key=True)
    nature_prestation = models.CharField(max_length=30, choices=NATURES)
    # Montants en francs CFA, sans décimales
    cout_unitaire = models.PositiveIntegerField()
    mode_prise_en_charge = models.CharField(max_length=12, choices=ProtectionSociale.choices)
    montant_recu = models.PositiveIntegerField(default=0)
    part_structure = models.PositiveIntegerField(default=0)
    # NULL = prestation transmise par un service, pas encore encaissée
    date_facturation = models.DateTimeField(null=True, blank=True)
    visite = models.ForeignKey(Visite, models.PROTECT, db_column="id_visite", related_name="prestations")

    class Meta:
        db_table = "prestation_financiere"
        ordering = ["id_prestation"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cout_unitaire__gte=models.F("montant_recu") + models.F("part_structure")),
                name="prestation_montants_coherents",
            )
        ]

    @property
    def reste_a_payer(self):
        return self.cout_unitaire - self.part_structure - self.montant_recu
