"""Jeu de démonstration : trois mois d'activité sur les deux centres, plus une journée
en cours avec des patients à chaque étape. Toutes les personnes sont fictives."""
import random
from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from ... import journal, referentiels, services
from ...initialisation import creer_centres_et_roles
from ...models import (
    AvisPatient, CentreSante, Consultation, Document, ExamenComplementaire, JournalAudit, Medicament, Patient,
    Prescription, PrestationFinanciere, Role, Utilisateur, Visite,
)
from ...permissions import SERVICES

MOT_DE_PASSE = "Demo@2026"
CODES = {code: f"{code.lower()}-2026" for code in SERVICES}

AGENTS = [  # nom, identifiant, service, spécialité, centre (0, 1 ou None = les deux)
    ("Aya Koffi", "aya.koffi", "ACCUEIL", "", 0),
    ("Mariam Traoré", "mariam.traore", "ACCUEIL", "", 1),
    ("Dr Serge Kouassi", "serge.kouassi", "MEDECIN", "Médecine générale", 0),
    ("Dr Aminata Diabaté", "aminata.diabate", "MEDECIN", "Médecine générale", 1),
    ("Dr Hervé N'Guessan", "herve.nguessan", "MEDECIN", "ORL", 0),
    ("Dr Estelle Brou", "estelle.brou", "MEDECIN", "Odontologie", 1),
    ("Rachel Konan", "rachel.konan", "MEDECIN", "Soins infirmiers", 0),
    ("Issa Ouattara", "issa.ouattara", "LABORATOIRE", "Biologie médicale", 0),
    ("Clarisse Aka", "clarisse.aka", "LABORATOIRE", "Biologie médicale", 1),
    ("Didier Yao", "didier.yao", "PHARMACIE", "", 0),
    ("Fatou Bamba", "fatou.bamba", "PHARMACIE", "", 1),
    ("Prisca Tanoh", "prisca.tanoh", "CAISSE", "", 0),
    ("Lassina Coulibaly", "lassina.coulibaly", "CAISSE", "", 1),
    ("Pr Honorine Assi", "honorine.assi", "DIRECTION", "", None),
    ("Marc Zadi", "marc.zadi", "ADMINISTRATION", "", None),
]
NOMS = ["KOUAME", "KONE", "YAO", "TRAORE", "N'GUESSAN", "OUATTARA", "KOFFI", "BAMBA", "DIALLO", "TOURE", "GNAGNE",
        "ADOU", "SORO", "COULIBALY", "EHUI", "ASSOUMOU", "BEUGRE", "DOSSO", "KRAGBE", "LOUKOU", "ZOUZOUA", "SANOGO"]
FEMMES = ["Awa", "Adjoua Grâce", "Mariam", "Affoué Sandrine", "Fatoumata", "Ahou Christelle", "Nadège", "Akissi Flore",
          "Salimata", "Inès", "Amenan Judith", "Rokia", "Carine", "Bintou"]
HOMMES = ["Kouadio Franck", "Moussa", "Yann Cédric", "Ibrahim", "Koffi Emmanuel", "Seydou", "Arnaud", "Kouakou Jean",
          "Abdoulaye", "Wilfried", "Konan Parfait", "Adama", "Ismaël", "Loïc"]
ECOLES = ["ESI - STIC 2", "EST - Génie civil 1", "ESCAE - Finance 3", "ESMG - Mines 2", "ESA - Agronomie 4",
          "ESTP - Bâtiment 1", "CPGE - MPSI 1", "ESI - Data Science M1"]
MEDICAMENTS = [
    ("Paracétamol", "500 mg, comprimé"), ("Artéméther + Luméfantrine", "80/480 mg, comprimé"),
    ("Amoxicilline", "500 mg, gélule"), ("Ibuprofène", "400 mg, comprimé"), ("Oméprazole", "20 mg, gélule"),
    ("Métronidazole", "500 mg, comprimé"), ("Sels de réhydratation orale", "Sachet"),
    ("Cétirizine", "10 mg, comprimé"), ("Amlodipine", "5 mg, comprimé"), ("Fer + Acide folique", "Comprimé"),
    ("Ciprofloxacine", "500 mg, comprimé"), ("Sérum physiologique", "Dosette 5 ml"),
    ("Bain de bouche chlorhexidine", "0,12 %, flacon"), ("Salbutamol", "100 µg, aérosol"),
    ("Ofloxacine", "0,3 %, gouttes auriculaires"),
]
P, AL, AMX, IBU, OME, MET, SRO, CET, AML, FER, CIP, SER, BAIN, SAL, OFL = range(15)
# motif, symptômes, diagnostic, examens [(type, résultat, interprétation)], médicaments [(indice, posologie, durée, qté)], conseils
GENERAL = [
    ("Fièvre et maux de tête", "Fièvre depuis 48 h, céphalées, courbatures", "Paludisme simple",
     [("TDR Paludisme", "Positif", "Présence d'antigènes de Plasmodium falciparum")],
     [(AL, "1 comprimé matin et soir", "3 jours", 6), (P, "1 comprimé toutes les 6 h si fièvre", "3 jours", 12)],
     "Dormir sous moustiquaire imprégnée, bien s'hydrater"),
    ("Fièvre persistante", "Fièvre, frissons, vomissements", "Paludisme simple",
     [("Goutte épaisse", "Positive, 2 400 parasites/µl", "Parasitémie modérée"),
      ("Numération formule sanguine (NFS)", "Hb 11,2 g/dl, GB 6 800/mm3", "Discrète anémie")],
     [(AL, "1 comprimé matin et soir", "3 jours", 6), (FER, "1 comprimé par jour", "30 jours", 30)],
     "Revenir si la fièvre persiste après 48 h"),
    ("Toux et rhume", "Toux sèche, écoulement nasal", "Infection respiratoire haute", [],
     [(P, "1 comprimé 3 fois par jour", "5 jours", 15), (CET, "1 comprimé le soir", "7 jours", 7)],
     "Repos, boissons chaudes"),
    ("Douleurs au ventre", "Épigastralgies, brûlures", "Gastrite", [],
     [(OME, "1 gélule le matin à jeun", "28 jours", 28)], "Éviter l'alcool, le piment et les repas tardifs"),
    ("Diarrhée", "Selles liquides 5 fois par jour, crampes", "Gastro-entérite aiguë",
     [("Selles - parasites (KAOP)", "Absence de parasites", "Examen normal")],
     [(SRO, "1 sachet dans 1 litre d'eau", "3 jours", 6), (MET, "1 comprimé 3 fois par jour", "5 jours", 15)],
     "Lavage des mains, eau potable"),
    ("Fatigue", "Asthénie, vertiges à l'effort", "Anémie",
     [("Numération formule sanguine (NFS)", "Hb 9,4 g/dl", "Anémie microcytaire"), ("Glycémie", "0,92 g/l", "Normale")],
     [(FER, "1 comprimé par jour", "30 jours", 30)], "Alimentation riche en fer"),
    ("Contrôle de tension", "Céphalées occasionnelles", "Hypertension artérielle",
     [("Créatininémie", "9 mg/l", "Normale"), ("Glycémie", "1,05 g/l", "Normale")],
     [(AML, "1 comprimé le matin", "30 jours", 30)], "Réduire le sel, activité physique régulière"),
    ("Brûlures urinaires", "Pollakiurie, brûlures mictionnelles", "Infection urinaire",
     [("Examen cytobactériologique des urines (ECBU)", "E. coli > 10^5 UFC/ml", "Infection confirmée")],
     [(CIP, "1 comprimé matin et soir", "5 jours", 10)], "Boire 2 litres d'eau par jour"),
    ("Douleurs du dos", "Lombalgie après effort", "Lombalgie commune", [],
     [(IBU, "1 comprimé 3 fois par jour pendant les repas", "5 jours", 15)], "Éviter le port de charges lourdes"),
    ("Difficulté à respirer", "Dyspnée sifflante nocturne", "Asthme", [],
     [(SAL, "2 bouffées en cas de crise", "30 jours", 1)], "Éviter la poussière et la fumée"),
]
ORL = [
    ("Mal d'oreille", "Otalgie droite, baisse de l'audition", "Otite externe", [],
     [(OFL, "5 gouttes matin et soir", "7 jours", 1), (P, "1 comprimé 3 fois par jour", "3 jours", 9)], "Ne pas mouiller l'oreille"),
    ("Mal de gorge", "Dysphagie, fièvre modérée", "Angine", [],
     [(AMX, "1 gélule matin, midi et soir", "6 jours", 18)], "Terminer le traitement antibiotique"),
]
DENTAIRE = [
    ("Mal de dents", "Douleur pulsatile molaire inférieure", "Carie dentaire", [],
     [(BAIN, "1 bain de bouche après brossage", "7 jours", 1), (IBU, "1 comprimé 3 fois par jour", "3 jours", 9)],
     "Brossage deux fois par jour"),
    ("Gencives qui saignent", "Gingivorragies au brossage", "Gingivite", [],
     [(BAIN, "2 bains de bouche par jour", "10 jours", 1)], "Détartrage tous les six mois"),
]
AVIS = {
    5: ["Accueil chaleureux et rapide.", "Très bonne prise en charge, merci.", "Le médecin prend le temps d'expliquer."],
    4: ["Bon service, attente raisonnable.", "Personnel à l'écoute.", ""],
    3: ["Correct, mais la salle d'attente est petite.", "Attente un peu longue le matin."],
    2: ["Un médicament prescrit n'était pas disponible.", "Plus d'une heure d'attente au laboratoire."],
    1: ["J'ai attendu trop longtemps sans information."],
}


class Command(BaseCommand):
    help = "Remplit la base avec des données fictives réalistes."

    def add_arguments(self, parser):
        parser.add_argument("--reinitialiser", action="store_true", help="Efface TOUTES les données puis recommence.")

    def handle(self, *args, **options):
        if not settings.DEMO_MODE:
            raise CommandError("Refusé : DEMO_MODE n'est pas activé dans backend/.env.")
        with transaction.atomic():
            if options["reinitialiser"]:
                for modele in (JournalAudit, AvisPatient, Document, PrestationFinanciere, Prescription, Medicament,
                               ExamenComplementaire, Consultation, Visite, Patient, Utilisateur, Role, CentreSante):
                    qs = modele.objects.all()
                    qs._raw_delete(qs.db)  # le journal refuse la suppression ordinaire
            elif Role.objects.exists():
                raise CommandError("La base contient déjà des données. Ajoutez --reinitialiser pour repartir de zéro.")
            self.hasard = random.Random(2026)
            self.peupler()
        for modele in (CentreSante, Role, Utilisateur, JournalAudit, AvisPatient, Patient, Visite, Document,
                       Consultation, ExamenComplementaire, Medicament, Prescription, PrestationFinanciere):
            self.stdout.write(f"  {modele._meta.db_table:<24}{modele.objects.count():>6}")
        self.stdout.write(self.style.SUCCESS("Jeu de démonstration prêt."))

    # -- outils

    def tracer(self, agent, operation, objet, moment, details=None):
        if not isinstance(objet, str):
            objet = f"{objet._meta.db_table.upper()}:{objet.pk}"
        self.lignes_journal.append(JournalAudit(
            utilisateur=agent, operation=operation, objet_cible=objet, date_heure=moment, details=details or {}
        ))

    def agent(self, service, centre, specialite=None):
        candidats = [a for a in self.agents if a.role.libelle_role == service
                     and (specialite is None or a.specialite == specialite)]
        return next((a for a in candidats if a.centre == centre), candidats[0])

    def peupler(self):
        h = self.hasard
        self.lignes_journal = []
        self.centres, roles = creer_centres_et_roles(CODES)
        empreinte = make_password(MOT_DE_PASSE)
        self.agents = [
            Utilisateur.objects.create(
                nom_complet=nom, identifiant_connexion=ident, mot_de_passe_hash=empreinte, role=roles[service],
                specialite=spe, centre=None if c is None else self.centres[c],
            ) for nom, ident, service, spe, c in AGENTS
        ]
        self.admin = self.agents[-1]
        self.medicaments = [
            Medicament.objects.create(nom_medicament=n, forme_dosage=f, reference_api=f"STK-{i:04d}")
            for i, (n, f) in enumerate(MEDICAMENTS, 1)
        ]
        self.catalogue = {t["type"]: t for t in referentiels.TYPES_EXAMENS}
        patients = [self.patient(i) for i in range(1, 121)]
        self.doublons(patients)

        aujourdhui = timezone.localdate()
        for recul in range(92, 0, -1):
            jour = aujourdhui - timedelta(days=recul)
            base = 2 if jour.weekday() >= 5 else 4
            for centre in self.centres:
                combien = h.randint(1, base) if centre == self.centres[1] else h.randint(2, base + 2)
                heures = sorted(self.heure() for _ in range(combien))
                for rang, (patient, moment) in enumerate(zip(h.sample(patients, combien), heures), 1):
                    self.visite_passee(patient, centre, timezone.make_aware(datetime.combine(jour, moment)), rang)
            if h.random() < 0.55:
                note = h.choices([5, 4, 3, 2, 1], [34, 36, 18, 8, 4])[0]
                AvisPatient.objects.create(
                    centre=h.choice(self.centres), note_satisfaction=note, commentaire=h.choice(AVIS[note]), date_avis=jour
                )
        self.journee_en_cours(patients)
        self.signalements()
        JournalAudit.objects.bulk_create(sorted(self.lignes_journal, key=lambda l: l.date_heure))

    def heure(self):
        heure = self.hasard.choices(range(24), [1, 1, 1, 1, 1, 1, 2, 8, 14, 14, 12, 9, 5, 5, 8, 9, 8, 5, 3, 2, 2, 1, 1, 1])[0]
        return time(heure, self.hasard.randrange(60))

    # -- patients

    def patient(self, i):
        h = self.hasard
        sexe = h.choice("FM")
        categorie = h.choices(
            ["Étudiant", "Enseignant", "Personnel administratif et technique", "Famille du personnel", "Patient extérieur"],
            [55, 9, 12, 14, 10])[0]
        etudiant = categorie == "Étudiant"
        age = {"Étudiant": lambda: h.randint(17, 26), "Famille du personnel": lambda: h.choice([1, 3, 6, 8, 11, 13, 16, 34, 41, 63]),
               "Patient extérieur": lambda: h.randint(2, 70)}.get(categorie, lambda: h.randint(28, 62))()
        protection = h.choices(["NON_ASSURE", "CMU", "AP", "CMU_AP", "INDIGENT"],
                               [30, 45, 10, 10, 5] if etudiant else [20, 35, 22, 20, 3])[0]
        ville = h.choice(["Yamoussoukro", "Yamoussoukro", "Bouaké", "Abidjan", "Toumodi", "Daloa"])
        professions = {"Étudiant": "Étudiant(e)", "Enseignant": "Enseignant-chercheur",
                       "Personnel administratif et technique": h.choice(["Secrétaire", "Technicien", "Comptable", "Agent d'entretien"]),
                       "Famille du personnel": "Élève" if 6 <= age <= 18 else "Sans" if age < 6 else "Commerçant(e)",
                       "Patient extérieur": "Élève" if 6 <= age <= 18 else "Sans" if age < 6 else h.choice(["Commerçant(e)", "Chauffeur", "Agriculteur", "Couturière"])}
        return Patient.objects.create(
            nom=h.choice(NOMS), prenoms=h.choice(FEMMES if sexe == "F" else HOMMES), sexe=sexe, age=age,
            date_naissance=date.today() - timedelta(days=age * 365 + age // 4 + h.randint(1, 360)),
            lieu_naissance=ville, categorie_patient=categorie, profession=professions[categorie],
            service_personnel=h.choice(["Scolarité", "DFR Mathématiques-Informatique", "Intendance", "Bibliothèque"])
            if categorie in ("Enseignant", "Personnel administratif et technique") else "",
            en_cours_scolarisation=etudiant or 5 < age < 19,
            nationalite=h.choices(["Ivoirienne", "Burkinabè", "Béninoise", "Gabonaise"], [85, 7, 4, 4])[0],
            residence_habituelle=ville, residence_actuelle="Résidence universitaire" if etudiant else "Yamoussoukro",
            statut_conjugal="Célibataire" if age < 27 else h.choice(["Marié(e)", "Union libre", "Célibataire"]),
            contacts=f"07 {h.randint(10, 99)} {h.randint(10, 99)} {h.randint(10, 99)} {h.randint(10, 99)}",
            protection_sociale=protection, num_cmu=f"384{h.randint(10**9, 10**10 - 1)}" if "CMU" in protection else "",
            groupe_sanguin_rhesus=h.choice(["O+", "O+", "A+", "B+", "AB+", "O-", "", ""]),
            electrophorese_hb=h.choice(["AA", "AA", "AS", "", ""]),
            personne_urgence_nom_contact=f"{h.choice(NOMS).title()} {h.choice(FEMMES + HOMMES)}, 05 {h.randint(10, 99)} {h.randint(10, 99)} {h.randint(10, 99)} {h.randint(10, 99)}",
            matricule_ou_carte_etudiant=f"{h.randint(22, 26)}INP{i:05d}" if etudiant else "",
            ecole_departement_classe=h.choice(ECOLES) if etudiant else "",
        )

    def doublons(self, patients):
        """Deux doublons volontaires, pour essayer la fusion."""
        for p in [x for x in patients if x.categorie_patient == "Étudiant"][:2]:
            Patient.objects.create(
                nom=p.nom, prenoms=p.prenoms, sexe=p.sexe, age=p.age, categorie_patient=p.categorie_patient,
                en_cours_scolarisation=True, contacts=p.contacts,
            )

    # -- visites

    def scenario(self, patient, centre):
        """Service d'orientation, soignant et cas clinique cohérents entre eux."""
        h = self.hasard
        tirage = h.random()
        if tirage < 0.08:
            return "LABORATOIRE", None, None
        if tirage < 0.18:
            return "SOINS", self.agent("MEDECIN", centre, "Soins infirmiers"), None
        if tirage < 0.27:
            return "ORL", self.agent("MEDECIN", centre, "ORL"), h.choice(ORL)
        if tirage < 0.37:
            return "ODONTOLOGIE", self.agent("MEDECIN", centre, "Odontologie"), h.choice(DENTAIRE)
        cas = h.choices(GENERAL, [20, 12, 14, 9, 9, 6, 6 if patient.age > 35 else 0, 6, 6, 3])[0]
        return "MEDECINE", self.agent("MEDECIN", centre, "Médecine générale"), cas

    def creer_visite(self, patient, centre, moment, rang, orientation, cas, statut="EN_ATTENTE"):
        h = self.hasard
        type_ = "SOINS" if orientation == "SOINS" else h.choices(["CONSULTANT", "CONTROLE"], [80, 20])[0]
        accueil = self.agent("ACCUEIL", centre)
        prefixe = centre.nom_centre.split()[-1][0]
        visite = Visite.objects.create(
            patient=patient, centre=centre, utilisateur_accueil=accueil, date_heure_arrivee=moment,
            numero_ordre=f"{prefixe}{timezone.localtime(moment):%y%m%d}-{rang:03d}", type_visite=type_,
            motif=cas[0] if cas else {"SOINS": "Pansement", "LABORATOIRE": "Examens demandés à l'extérieur"}[orientation],
            mode_entree=h.choices(["Venu de lui-même", "Référé", "Urgence"], [88, 7, 5])[0],
            service_orientation=orientation, statut_visite=statut,
            grossesse=h.random() < 0.08 if patient.sexe == "F" and 18 <= patient.age <= 45 else None,
        )
        self.tracer(accueil, journal.CREATION, visite, moment, {"numero_ordre": visite.numero_ordre})
        return visite

    def examen(self, visite, type_, demande, resultat=None, interpretation="", fait=None):
        h = self.hasard
        labo = self.agent("LABORATOIRE", visite.centre)
        cdip = type_ == "Dépistage VIH (CDIP)"
        examen = ExamenComplementaire.objects.create(
            visite=visite, specialite_labo=self.catalogue[type_]["specialite"], type_examen=type_, date_demande=demande,
            patient_exterieur=visite.patient.categorie_patient == "Patient extérieur",
            **({
                "date_examen": fait, "utilisateur_labo": labo, "resultat": resultat, "interpretation": interpretation,
                "lieu_realisation": f"Laboratoire {visite.centre.nom_centre}",
                "cotation_b": self.catalogue[type_]["cotation_b"],
                "milda": "TDR" in type_ and resultat == "Positif" and h.random() < 0.5,
                "cdip_propose": cdip or h.random() < 0.15, "cdip_realise": cdip,
                "code_depistage_client": f"CDIP-{h.randint(1000, 9999)}" if cdip else "",
            } if fait else {}),
        )
        if fait:
            self.tracer(labo, journal.CREATION, f"RESULTAT:{examen.pk}", fait, {"visite": visite.numero_ordre})
            self.facturer(visite, "Laboratoire", examen.cotation_b * referentiels.TARIFS["valeur_b"])
        return examen

    def facturer(self, visite, nature, cout):
        if cout:
            mode = visite.patient.protection_sociale
            PrestationFinanciere.objects.create(
                visite=visite, nature_prestation=nature, cout_unitaire=cout, mode_prise_en_charge=mode,
                part_structure=services.part_prise_en_charge(cout, mode, referentiels.TARIFS),
            )

    def consultation(self, visite, praticien, cas, moment, validee=True):
        h = self.hasard
        soins = visite.type_visite == "SOINS"
        consultation = Consultation.objects.create(
            visite=visite, utilisateur_praticien=praticien, date_consultation=moment,
            symptomes="" if soins else cas[1],
            antecedents_medicaux=h.choice(["Aucun signalé", "Aucun signalé", "Paludisme à répétition", "Allergie à la pénicilline", "Drépanocytose AS"]),
            modes_de_vie=h.choice(["", "Ne fume pas, sport régulier", "Consommation occasionnelle d'alcool"]),
            recherche_tuberculose=h.choices(["Non recherchée", "Recherchée - négative", "Recherchée - suspicion"], [70, 28, 2])[0],
            examen_physique="" if soins else "État général conservé, conscience claire",
            diagnostic_retenu=("Soins infirmiers" if soins else cas[2]) if validee else "",
            actes_realises=h.choice(["Pansement simple", "Injection intramusculaire", "Ablation de fils"]) if soins else
            {"Carie dentaire": "Obturation provisoire", "Gingivite": "Détartrage"}.get(cas[2], "") if validee else "",
            conseils_hygieno_dietetiques=cas[5] if cas and validee else "",
        )
        self.tracer(praticien, journal.CREATION, consultation, moment, {"visite": visite.numero_ordre})
        if validee:
            nature = ("Urgences" if visite.mode_entree == "Urgence" else "Odontologie"
                      if visite.service_orientation == "ODONTOLOGIE" else "Autres" if soins else "Consultations")
            gratuit = visite.type_visite == "CONTROLE" and nature == "Consultations"
            self.facturer(visite, nature, 0 if gratuit else referentiels.TARIFS["natures"][nature])
        return consultation

    def ordonnance(self, consultation, cas, servie=None):
        h = self.hasard
        for indice, posologie, duree, quantite in cas[4]:
            delivree = h.choices([quantite, quantite // 2, 0], [88, 7, 5])[0] if servie else 0
            Prescription.objects.create(
                consultation=consultation, medicament=self.medicaments[indice], posologie=posologie, duree=duree,
                voie_administration={OFL: "Auriculaire", BAIN: "Orale", SAL: "Inhalée"}.get(indice, "Orale"),
                quantite_prescrite=quantite, quantite_delivree=delivree, date_delivrance=servie,
            )
        if servie:
            self.tracer(self.agent("PHARMACIE", consultation.visite.centre), journal.MODIFICATION,
                        f"PRESCRIPTION:{consultation.pk}", servie, {"delivrance": len(cas[4])})

    def encaisser(self, visite, moment):
        h = self.hasard
        for p in visite.prestations.all():
            du = p.cout_unitaire - p.part_structure
            p.montant_recu = du if h.random() < 0.95 else du // 2
            p.date_facturation = moment
            p.save()
            self.tracer(self.agent("CAISSE", visite.centre), journal.MODIFICATION, p, moment, {
                "encaissement": p.montant_recu, "part_structure": p.part_structure, "reste_a_payer": p.reste_a_payer,
            })

    def visite_passee(self, patient, centre, moment, rang):
        h = self.hasard
        minutes = lambda a, b: timedelta(minutes=h.randint(a, b))
        orientation, praticien, cas = self.scenario(patient, centre)
        visite = self.creer_visite(patient, centre, moment, rang, orientation, cas, "TERMINEE")
        fil = moment + minutes(8, 45)
        if orientation == "LABORATOIRE":
            type_, resultat = h.choice([("Dépistage VIH (CDIP)", "Résultat remis au patient"), ("Glycémie", "0,88 g/l"),
                                        ("Groupe sanguin et rhésus", "O positif"), ("Antigène HBs", "Négatif"),
                                        ("Frottis cervico-vaginal", "Absence de lésion") if patient.sexe == "F" and patient.age > 25
                                        else ("Bilan lipidique", "Cholestérol total 1,7 g/l"), ("Autre examen", "Sans particularité")])
            self.examen(visite, type_, fil, resultat, "" if "VIH" in type_ else "Normal", fil + minutes(20, 70))
            fil += timedelta(minutes=75)
        else:
            for type_, resultat, interpretation in (cas[3] if cas else []):
                self.examen(visite, type_, fil, resultat, interpretation, fil + minutes(20, 60))
            fil += minutes(65, 80) if cas and cas[3] else minutes(8, 20)
            consultation = self.consultation(visite, praticien, cas, fil)
            if cas:
                self.ordonnance(consultation, cas, fil + minutes(5, 25))
            if patient.en_cours_scolarisation and cas and h.random() < 0.3:
                jour = timezone.localdate(fil)
                self.document(visite, "BILLET_ABSENCE", fil, praticien, date_debut=jour, date_fin=jour + timedelta(days=h.randint(1, 3)))
            elif h.random() < 0.1:
                self.document(visite, "FICHE_VISITE", fil, praticien)
            elif cas and cas[3] and h.random() < 0.2:
                self.document(visite, "RESULTATS", fil, praticien)
        self.encaisser(visite, fil + minutes(5, 30))

    def document(self, visite, type_, moment, agent, **dates):
        document = Document.objects.create(visite=visite, type_document=type_, date_generation=moment, **dates)
        document.fichier_url = f"/api/documents/{document.pk}/"
        document.save()
        self.tracer(agent, journal.IMPRESSION, document, moment, {"visite": visite.numero_ordre})

    def journee_en_cours(self, patients):
        """Un patient au moins à chaque étape, dans chaque centre."""
        maintenant = timezone.now()
        debut, _ = services.bornes_du_jour()
        libres = iter(self.hasard.sample(patients, 40))
        for centre in self.centres:
            etapes = ["TERMINEE", "A_LA_CAISSE", "PHARMACIE", "RESULTATS_PRETS", "ATTENTE_RESULTATS", "EN_COURS",
                      "LABORATOIRE", "ORL", "ODONTOLOGIE", "SOINS", "EN_ATTENTE", "EN_ATTENTE", "EN_ATTENTE"]
            for rang, etape in enumerate(etapes, 1):
                patient = next(libres)
                arrivee = max(debut, maintenant - timedelta(minutes=(len(etapes) - rang) * 14 + 6))
                fil = lambda m: min(maintenant, arrivee + timedelta(minutes=m))
                if etape in ("LABORATOIRE", "SOINS"):
                    self.creer_visite(patient, centre, arrivee, rang, etape, None)
                    continue
                if etape in ("ORL", "ODONTOLOGIE"):
                    self.creer_visite(patient, centre, arrivee, rang, etape, (ORL if etape == "ORL" else DENTAIRE)[0])
                    continue
                cas = GENERAL[(rang + centre.pk) % 3] if etape in ("EN_ATTENTE", "EN_COURS") else GENERAL[0 if rang % 2 else 1]
                medecin = self.agent("MEDECIN", centre, "Médecine générale")
                visite = self.creer_visite(patient, centre, arrivee, rang, "MEDECINE", cas)
                if etape in ("EN_ATTENTE",):
                    continue
                if etape != "EN_COURS":
                    for type_, resultat, interpretation in cas[3]:
                        fait = None if etape == "ATTENTE_RESULTATS" else fil(30)
                        self.examen(visite, type_, fil(8), resultat, interpretation, fait)
                validee = etape in ("TERMINEE", "A_LA_CAISSE", "PHARMACIE")
                consultation = self.consultation(visite, medecin, cas, fil(40), validee)
                if validee:
                    self.ordonnance(consultation, cas, None if etape == "PHARMACIE" else fil(48))
                    if etape != "A_LA_CAISSE":
                        self.encaisser(visite, fil(55))
                services.actualiser_statut(visite)

    def signalements(self):
        maintenant = timezone.now()
        exemples = [
            ("ACCUEIL", 0, "Fiche patient", "Le numéro de téléphone saisi appartient à un autre patient.", False, None),
            ("CAISSE", 1, "Encaissement du matin", "Mauvais mode de prise en charge choisi, le patient a la CMU.", True, None),
            ("PHARMACIE", 0, "Ordonnance d'hier", "Quantité délivrée saisie en double.", False, "INTERPELLATION"),
            ("LABORATOIRE", 1, "Résultat de glycémie", "Résultat enregistré sur la mauvaise demande.", True, "RESOLU"),
        ]
        for rang, (service, c, reference, description, urgent, suite) in enumerate(exemples):
            auteur = self.agent(service, self.centres[c])
            ligne = JournalAudit.objects.create(
                utilisateur=auteur, operation=journal.SIGNALEMENT, objet_cible="SIGNALEMENT",
                date_heure=maintenant - timedelta(hours=3 * rang + 1),
                details={"service": service, "centre": self.centres[c].nom_centre, "reference": reference,
                         "description": description, "urgent": urgent},
            )
            if suite:
                self.tracer(self.admin, journal.SUIVI_SIGNALEMENT, f"SIGNALEMENT:{ligne.pk}", ligne.date_heure + timedelta(minutes=40), {
                    "action": suite,
                    "message": "Pouvez-vous préciser le numéro d'ordre concerné ?" if suite == "INTERPELLATION" else "Corrigé avec l'agent concerné.",
                    **({"destinataire": auteur.pk, "destinataire_nom": auteur.nom_complet} if suite == "INTERPELLATION" else {}),
                })
