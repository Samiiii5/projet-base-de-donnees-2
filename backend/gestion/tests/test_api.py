import io
import json

from django.contrib.auth.hashers import make_password
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings
from docx import Document as DocumentWord
from rest_framework.test import APIClient

from gestion import journal, services
from gestion.initialisation import creer_centres_et_roles
from gestion.models import (
    Consultation, JournalAudit, Medicament, Patient, Prescription, PrestationFinanciere, Utilisateur, Visite,
)
from gestion.permissions import MULTI_CENTRES, SERVICES

RAPIDE = override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
SECRETS = ["MOTIF-SECRET", "SYMPTOME-SECRET", "DIAGNOSTIC-SECRET", "ACTE-SECRET", "CONSEIL-SECRET", "RESULTAT-SECRET"]


@RAPIDE
class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.centres, cls.roles = creer_centres_et_roles({c: f"code-{c}" for c in SERVICES})
        cls.agents = {}
        for code in SERVICES:
            for i, centre in enumerate(cls.centres):
                cls.agents[code, i] = Utilisateur.objects.create(
                    nom_complet=f"{code} {i}", identifiant_connexion=f"{code.lower()}{i}", role=cls.roles[code],
                    mot_de_passe_hash=make_password("motdepasse"), centre=centre,
                    specialite="Médecine générale" if code == "MEDECIN" else "",
                )
        cls.para = Medicament.objects.create(nom_medicament="Paracétamol", forme_dosage="500 mg")
        cls.fer = Medicament.objects.create(nom_medicament="Fer", forme_dosage="Comprimé")

    def poste(self, code, centre=0):
        client = APIClient()
        r = client.post("/api/session/connexion/", {
            "service": code, "code_service": f"code-{code}", "identifiant": f"{code.lower()}{centre}",
            "mot_de_passe": "motdepasse", "id_centre": self.centres[centre].pk,
        }, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['jeton']}")
        client.default_format = "json"
        return client

    def patient(self, **champs):
        return Patient.objects.create(**{
            "nom": "KOUAMÉ", "prenoms": "Adjoua Grâce", "sexe": "F", "age": 20, "categorie_patient": "Étudiant",
            "en_cours_scolarisation": True, "protection_sociale": "CMU", "num_cmu": "384", "contacts": "0701020304",
            "matricule_ou_carte_etudiant": "24INP001", **champs,
        })

    def visite(self, accueil, patient, **champs):
        r = accueil.post(f"/api/accueil/patients/{patient.pk}/visites/", {
            "type_visite": "CONSULTANT", "service_orientation": "MEDECINE", "motif": "MOTIF-SECRET", **champs,
        }, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.data["id_visite"]

    def parcours(self):
        """Accueil -> médecin -> labo -> médecin -> pharmacie et caisse."""
        accueil, medecin, labo = self.poste("ACCUEIL"), self.poste("MEDECIN"), self.poste("LABORATOIRE")
        pk = self.visite(accueil, self.patient())
        r = medecin.post(f"/api/medecin/visites/{pk}/examens/", {
            "examens": [{"specialite_labo": "Parasitologie", "type_examen": "TDR Paludisme"}]}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        examen = labo.get("/api/laboratoire/file/").data["examens"][0]
        r = labo.post(f"/api/laboratoire/examens/{examen['id_examen']}/resultat/", {
            "resultat": "RESULTAT-SECRET", "lieu_realisation": "Labo Centre", "cotation_b": 10}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(Visite.objects.get(pk=pk).statut_visite, "RESULTATS_PRETS")
        r = self.valider(medecin, pk)
        self.assertEqual(r.status_code, 200, r.content)
        return pk, medecin, labo

    def valider(self, medecin, pk, **champs):
        return medecin.post(f"/api/medecin/visites/{pk}/consultation/", {
            "symptomes": "SYMPTOME-SECRET", "diagnostic_retenu": "DIAGNOSTIC-SECRET", "actes_realises": "ACTE-SECRET",
            "conseils_hygieno_dietetiques": "CONSEIL-SECRET", "groupe_sanguin_rhesus": "O+",
            "prescriptions": [{"id_medicament": self.para.pk, "posologie": "1 cp x3", "voie_administration": "Orale",
                               "duree": "3 jours", "quantite_prescrite": 9}], **champs,
        }, format="json")


class Schema(TestCase):
    def test_exactement_13_tables_et_aucune_constante(self):
        tables = set(connection.introspection.table_names()) - {"django_migrations"}
        self.assertEqual(tables, {
            "centre_sante", "role", "utilisateur", "journal_audit", "avis_patient", "patient", "visite", "document",
            "consultation", "examen_complementaire", "medicament", "prescription", "prestation_financiere",
        })
        with connection.cursor() as curseur:
            colonnes = {c.name for t in tables for c in connection.introspection.get_table_description(curseur, t)}
        for interdit in ("temperature", "poids", "tension"):
            self.assertFalse([c for c in colonnes if interdit in c])


class Connexions(Base):
    def test_double_entree(self):
        client = APIClient()
        bon = {"service": "ACCUEIL", "code_service": "code-ACCUEIL", "identifiant": "accueil0",
               "mot_de_passe": "motdepasse", "id_centre": self.centres[0].pk}
        for champ, valeur in (("code_service", "faux"), ("mot_de_passe", "faux"), ("service", "CAISSE"), ("identifiant", "x")):
            r = client.post("/api/session/connexion/", {**bon, champ: valeur}, format="json")
            self.assertEqual(r.status_code, 403, champ)
        self.assertEqual(JournalAudit.objects.filter(operation=journal.ECHEC_CONNEXION).count(), 4)
        self.assertEqual(client.post("/api/session/connexion/", bon, format="json").status_code, 200)

    def test_blocage_apres_cinq_echecs(self):
        client = APIClient()
        corps = {"service": "ACCUEIL", "code_service": "x", "identifiant": "accueil0", "mot_de_passe": "x"}
        codes = [client.post("/api/session/connexion/", corps, format="json").status_code for _ in range(6)]
        self.assertEqual(codes, [403] * 5 + [429])

    def test_deconnexion_invalide_le_jeton(self):
        poste = self.poste("ACCUEIL")
        self.assertEqual(poste.get("/api/session/moi/").status_code, 200)
        self.assertEqual(poste.post("/api/session/deconnexion/").status_code, 204)
        self.assertEqual(poste.get("/api/session/moi/").status_code, 401)

    def test_relais_et_remplacement(self):
        poste = self.poste("ACCUEIL")
        r = poste.post("/api/session/relais/", {"identifiant": "accueil1", "mot_de_passe": "motdepasse"}, format="json")
        self.assertEqual(r.data["agent"]["nom_complet"], "ACCUEIL 1")
        self.assertEqual(r.data["centre"]["id"], self.centres[0].pk)
        self.assertEqual(poste.get("/api/session/moi/").status_code, 401)
        self.assertEqual(poste.post("/api/session/relais/").status_code, 401)

    def test_compte_desactive_ou_session_fermee(self):
        poste, admin = self.poste("CAISSE"), self.poste("ADMINISTRATION")
        agent = self.agents["CAISSE", 0]
        r = admin.patch(f"/api/administration/utilisateurs/{agent.pk}/", {"statut_compte": "INACTIF"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(poste.get("/api/session/moi/").status_code, 401)

    def test_demo_fermee_par_defaut(self):
        with override_settings(DEMO_MODE=False):
            self.assertEqual(APIClient().post("/api/session/demo/", {"service": "MEDECIN"}).status_code, 404)
        with override_settings(DEMO_MODE=True):
            for code in SERVICES:
                r = APIClient().post("/api/session/demo/", {"service": code}, format="json")
                self.assertEqual(r.data["service"], code)
                self.assertEqual(r.data["centre"] is None, code in MULTI_CENTRES)


class Cloisonnement(Base):
    ROUTES = {
        "ACCUEIL": ["accueil/patients/?q=k", "accueil/file/"],
        "MEDECIN": ["medecin/file/", "medecin/patients/?q=k"],
        "LABORATOIRE": ["laboratoire/file/", "laboratoire/historique/", "laboratoire/suivi/"],
        "PHARMACIE": ["pharmacie/file/", "pharmacie/historique/", "pharmacie/plus-delivres/"],
        "CAISSE": ["caisse/file/", "caisse/visites/", "caisse/restes/", "caisse/recettes/"],
        "DIRECTION": [f"direction/statistiques/{s}/" for s in (
            "suivi", "accueil", "consultations", "laboratoire", "pharmacie", "caisse", "avis", "rapport")]
        + ["direction/parcours/"],
        "ADMINISTRATION": [f"administration/{r}/" for r in (
            "utilisateurs", "doublons", "patients", "signalements", "journal", "sessions", "sauvegardes", "tarifs",
            "types-examens", "referentiels/centres", "referentiels/medicaments")],
    }

    def test_chaque_route_est_reservee_a_son_service(self):
        postes = {code: self.poste(code) for code in SERVICES}
        for proprietaire, routes in self.ROUTES.items():
            for route in routes:
                self.assertEqual(APIClient().get(f"/api/{route}").status_code, 401, route)
                for code, poste in postes.items():
                    attendu = 200 if code == proprietaire else 403
                    self.assertEqual(poste.get(f"/api/{route}").status_code, attendu, f"{code} {route}")

    def lire_tout(self, code, extra=()):
        poste = self.poste(code)
        return "".join(
            json.dumps(poste.get(f"/api/{r}").json(), ensure_ascii=False) for r in [*self.ROUTES[code], *extra, "listes/"]
        )

    def test_secret_medical(self):
        pk, *_ = self.parcours()
        patient = Visite.objects.get(pk=pk).patient_id
        lus = {
            "CAISSE": self.lire_tout("CAISSE"),
            "PHARMACIE": self.lire_tout("PHARMACIE"),
            "ACCUEIL": self.lire_tout("ACCUEIL", [f"accueil/patients/{patient}/"]),
            "ADMINISTRATION": self.lire_tout("ADMINISTRATION", [f"administration/patients/{patient}/"]),
            "LABORATOIRE": self.lire_tout("LABORATOIRE"),
        }
        permis = {"ACCUEIL": {"MOTIF-SECRET"}, "LABORATOIRE": {"RESULTAT-SECRET"}}
        for code, texte in lus.items():
            self.assertIn("KOUAMÉ", texte)
            for secret in SECRETS:
                if secret not in permis.get(code, ()):
                    self.assertNotIn(secret, texte, code)
            self.assertNotIn("\"groupe_sanguin_rhesus\":", texte, code)
        for mot in ("Paracétamol", "TDR", "motif", "orientation_libelle", "posologie"):
            self.assertNotIn(mot, lus["CAISSE"])
        self.assertIn("Paracétamol", lus["PHARMACIE"])
        self.assertNotIn("TDR", lus["PHARMACIE"])
        self.assertNotIn("Paracétamol", lus["ACCUEIL"])
        self.assertNotIn("KOUAMÉ", self.lire_tout("DIRECTION"))

    def test_cloisonnement_entre_centres(self):
        pk, *_ = self.parcours()
        for code, route in (("MEDECIN", f"medecin/visites/{pk}/"),):
            self.assertEqual(self.poste(code, 1).get(f"/api/{route}").status_code, 404)
        self.assertEqual(self.poste("PHARMACIE", 1).get("/api/pharmacie/file/").data, [])
        self.assertEqual(self.poste("CAISSE", 1).get("/api/caisse/file/").data, [])
        r = self.poste("CAISSE", 1).post(f"/api/caisse/visites/{pk}/encaisser/", {"lignes": []}, format="json")
        self.assertEqual(r.status_code, 404)


class Accueil(Base):
    def test_recherche_sans_accent(self):
        p = self.patient()
        poste = self.poste("ACCUEIL")
        for q in ("kouame", "GRACE kouamé", "24inp001", "0701020304", f"P-{p.pk:06d}"):
            self.assertEqual([x["id_patient"] for x in poste.get("/api/accueil/patients/", {"q": q}).data], [p.pk], q)
        self.assertEqual(poste.get("/api/accueil/patients/", {"q": "zzz"}).data, [])

    def test_creation_et_anti_doublon(self):
        poste = self.poste("ACCUEIL")
        corps = {"nom": "yao", "prenoms": "Koffi", "date_naissance": "2005-03-02", "sexe": "M",
                 "categorie_patient": "Étudiant", "protection_sociale": "NON_ASSURE"}
        r = poste.post("/api/accueil/patients/", corps, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual((r.data["nom"], r.data["tranche_age"]), ("YAO", services.Patient.objects.get().tranche_age))
        self.assertEqual(poste.post("/api/accueil/patients/", corps, format="json").status_code, 409)
        r = poste.post("/api/accueil/patients/", {**corps, "confirmer_creation": True}, format="json")
        self.assertEqual(r.status_code, 201)
        r = poste.post("/api/accueil/patients/", {**corps, "nom": "X", "date_naissance": None}, format="json")
        self.assertIn("âge", r.data["message"])

    def test_numeros_et_visite_unique_en_attente(self):
        poste = self.poste("ACCUEIL")
        a, b = self.patient(), self.patient(nom="B", matricule_ou_carte_etudiant="")
        self.visite(poste, a)
        r = poste.post(f"/api/accueil/patients/{a.pk}/visites/", {
            "type_visite": "CONTROLE", "service_orientation": "ORL"}, format="json")
        self.assertEqual(r.status_code, 409)
        self.visite(poste, b)
        self.assertEqual([n[-3:] for n in Visite.objects.order_by("pk").values_list("numero_ordre", flat=True)], ["001", "002"])

    def test_annulation_seulement_avant_prise_en_charge(self):
        poste, medecin = self.poste("ACCUEIL"), self.poste("MEDECIN")
        pk = self.visite(poste, self.patient())
        medecin.put(f"/api/medecin/visites/{pk}/consultation/", {"symptomes": "x"}, format="json")
        r = poste.patch(f"/api/accueil/visites/{pk}/", {"annuler": True}, format="json")
        self.assertEqual(r.status_code, 409)


class Parcours(Base):
    def test_propagation_complete(self):
        pk, medecin, _ = self.parcours()
        visite = Visite.objects.get(pk=pk)
        self.assertEqual(visite.statut_visite, "A_LA_CAISSE")
        pharmacie, caisse = self.poste("PHARMACIE"), self.poste("CAISSE")
        ordonnance = pharmacie.get("/api/pharmacie/file/").data[0]
        url = f"/api/pharmacie/ordonnances/{ordonnance['id_consultation']}/delivrer/"
        ligne = {"id_medicament": self.para.pk, "quantite_delivree": 10}
        self.assertEqual(pharmacie.post(url, {"lignes": [ligne]}, format="json").status_code, 400)
        ligne["quantite_delivree"] = 5
        self.assertEqual(pharmacie.post(url, {"lignes": [ligne]}, format="json").status_code, 200)
        self.assertEqual(pharmacie.get("/api/pharmacie/file/").data, [])
        self.assertEqual(len(pharmacie.get("/api/pharmacie/historique/?a_completer=1").data), 1)

        file = caisse.get("/api/caisse/file/").data[0]
        montants = {p["nature_prestation"]: (p["cout_unitaire"], p["part_structure"]) for p in file["prestations"]}
        self.assertEqual(montants, {"Laboratoire": (1000, 700), "Consultations": (1000, 700)})
        lignes = [{"id_prestation": p["id_prestation"], "mode_prise_en_charge": "CMU", "montant_verse": 300}
                  for p in file["prestations"]]
        lignes[0]["montant_verse"] = 301
        self.assertEqual(caisse.post(f"/api/caisse/visites/{pk}/encaisser/", {"lignes": lignes}, format="json").status_code, 400)
        lignes[0]["montant_verse"] = 100
        r = caisse.post(f"/api/caisse/visites/{pk}/encaisser/", {"lignes": lignes}, format="json")
        self.assertEqual((r.status_code, r.data["encaisse"]), (200, 400), r.content)
        self.assertEqual(len(caisse.get("/api/caisse/restes/").data), 1)
        self.assertEqual(caisse.get("/api/caisse/recettes/").data["totaux"]["recu"], 400)
        visite.refresh_from_db()
        self.assertEqual(visite.statut_visite, "TERMINEE")

        # Une ligne délivrée est verrouillée ; la correction du diagnostic reste possible à l'auteur.
        self.assertEqual(self.valider(medecin, pk, prescriptions=[]).status_code, 409)
        self.assertEqual(self.valider(medecin, pk).status_code, 200)
        self.assertEqual(PrestationFinanciere.objects.count(), 2)

    def test_validation_exige_un_diagnostic(self):
        medecin = self.poste("MEDECIN")
        pk = self.visite(self.poste("ACCUEIL"), self.patient())
        self.assertEqual(self.valider(medecin, pk, diagnostic_retenu="").status_code, 400)
        self.assertEqual(self.valider(medecin, pk, prescriptions=[{"id_medicament": self.para.pk}]).status_code, 400)
        # Rien ne doit rester d'une validation refusée
        self.assertFalse(Consultation.objects.exists())
        self.assertEqual(self.valider(medecin, pk).status_code, 200)
        self.assertEqual(self.valider(medecin, pk, prescriptions=[
            {"id_medicament": self.fer.pk, "posologie": "1/j", "quantite_prescrite": 30}]).status_code, 200)
        self.assertEqual(Prescription.objects.get().medicament, self.fer)

    def test_patient_adresse_directement_au_laboratoire(self):
        labo = self.poste("LABORATOIRE")
        pk = self.visite(self.poste("ACCUEIL"), self.patient(categorie_patient="Patient extérieur"),
                         service_orientation="LABORATOIRE", motif="")
        self.assertEqual(self.poste("MEDECIN").get("/api/medecin/file/").data["file"], [])
        self.assertEqual(labo.get("/api/laboratoire/file/").data["a_preciser"][0]["id_visite"], pk)
        labo.post(f"/api/laboratoire/visites/{pk}/examens/", {
            "examens": [{"specialite_labo": "Biochimie", "type_examen": "Glycémie"}]}, format="json")
        examen = labo.get("/api/laboratoire/file/").data["examens"][0]
        self.assertTrue(examen["patient_exterieur"])
        labo.post(f"/api/laboratoire/examens/{examen['id_examen']}/resultat/", {
            "resultat": "1 g/l", "lieu_realisation": "Labo", "cotation_b": 10}, format="json")
        self.assertEqual(Visite.objects.get(pk=pk).statut_visite, "A_LA_CAISSE")

    def test_documents(self):
        pk, medecin, labo = self.parcours()
        billet = {"id_visite": pk, "type_document": "BILLET_ABSENCE"}
        self.assertEqual(medecin.post("/api/documents/", billet, format="json").status_code, 400)
        billet.update(date_debut="2026-05-04", date_fin="2026-05-03")
        self.assertEqual(medecin.post("/api/documents/", billet, format="json").status_code, 400)
        billet["date_fin"] = "2026-05-06"
        r = medecin.post("/api/documents/", billet, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertNotIn("DIAGNOSTIC-SECRET", r.content.decode())
        self.assertEqual(labo.get(r.data["document"]["fichier_url"]).status_code, 403)
        self.assertEqual(labo.post("/api/documents/", billet, format="json").status_code, 403)
        r = labo.post("/api/documents/", {"id_visite": pk, "type_document": "RESULTATS"}, format="json")
        self.assertIn("RESULTAT-SECRET", r.content.decode())
        self.assertNotIn("DIAGNOSTIC-SECRET", r.content.decode())

    def test_piece_jointe(self):
        import tempfile
        from pathlib import Path

        _, medecin, labo = self.parcours()
        pk = labo.get("/api/laboratoire/historique/").data[0]["id_examen"]
        url = f"/api/examens/{pk}/piece-jointe/"
        with tempfile.TemporaryDirectory() as dossier, override_settings(FICHIERS_PRIVES=Path(dossier)):
            faux = io.BytesIO(b"<script>"); faux.name = "x.pdf"
            self.assertEqual(labo.post(url, {"fichier": faux}, format="multipart").status_code, 400)
            vrai = io.BytesIO(b"%PDF-1.4 test"); vrai.name = "x.pdf"
            self.assertEqual(labo.post(url, {"fichier": vrai}, format="multipart").status_code, 200)
            self.assertEqual(b"".join(medecin.get(url).streaming_content), b"%PDF-1.4 test")
            self.assertEqual(self.poste("CAISSE").get(url).status_code, 403)


class Gouvernance(Base):
    def test_journal_en_ajout_seul_et_sans_secret(self):
        self.parcours()
        lignes = JournalAudit.objects.all()
        self.assertFalse([l for l in lignes for s in SECRETS if s in json.dumps(l.details)])
        with self.assertRaises(RuntimeError):
            lignes[0].save()
        with self.assertRaises(RuntimeError):
            lignes[0].delete()

    def test_fusion(self):
        admin, accueil = self.poste("ADMINISTRATION"), self.poste("ACCUEIL")
        a = self.patient(contacts="")
        b = self.patient(contacts="0799", prenoms="Adjoua Grace")
        self.visite(accueil, b)
        self.assertEqual(len(admin.get("/api/administration/doublons/").data), 1)
        r = admin.post("/api/administration/fusion/", {"id_conserve": a.pk, "id_doublon": b.pk}, format="json")
        self.assertEqual((r.status_code, r.data["contacts"]), (200, "0799"))
        self.assertEqual(a.visites.count(), 1)
        self.assertFalse(Patient.objects.filter(pk=b.pk).exists())
        self.assertTrue(JournalAudit.objects.filter(operation=journal.FUSION).exists())

    def test_signalement_interpellation_reponse(self):
        caisse, admin = self.poste("CAISSE"), self.poste("ADMINISTRATION")
        caisse.post("/api/signalements/", {"description": "Erreur", "reference": "C-1"}, format="json")
        s = admin.get("/api/administration/signalements/").data[0]
        url = f"/api/administration/signalements/{s['id']}/"
        admin.post(url, {"action": "INTERPELLATION", "message": "Lequel ?"}, format="json")
        self.assertTrue(caisse.get("/api/signalements/").data[0]["a_repondre"])
        reponse = f"/api/signalements/{s['id']}/reponse/"
        self.assertEqual(self.poste("ACCUEIL").post(reponse, {"message": "x"}, format="json").status_code, 403)
        self.assertEqual(caisse.post(reponse, {"message": "Le 3"}, format="json").status_code, 204)
        self.assertEqual(admin.post(url, {"action": "RESOLU"}, format="json").data["statut"], "RESOLU")

    def test_comptes(self):
        admin = self.poste("ADMINISTRATION")
        corps = {"nom_complet": "Nouveau", "identifiant_connexion": "nouveau", "service": "CAISSE",
                 "id_centre": None, "mot_de_passe": "court"}
        url = "/api/administration/utilisateurs/"
        self.assertEqual(admin.post(url, corps, format="json").status_code, 400)
        r = admin.post(url, {**corps, "mot_de_passe": "bien-plus-long"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertNotIn("hash", r.content.decode())
        self.assertEqual(admin.delete(f"{url}{r.data['id_utilisateur']}/").status_code, 204)
        self.assertFalse(Utilisateur.objects.filter(pk=r.data["id_utilisateur"]).exists())
        # Un agent qui a signé des actes garde sa ligne, sans pouvoir se connecter.
        self.poste("CAISSE")
        agent = self.agents["CAISSE", 0]
        self.assertEqual(admin.delete(f"{url}{agent.pk}/").status_code, 204)
        agent.refresh_from_db()
        self.assertEqual(agent.statut_compte, "SUPPRIME")
        self.assertEqual(admin.delete(f"{url}{self.agents['ADMINISTRATION', 0].pk}/").status_code, 409)

    def test_corrections_et_referentiels(self):
        pk, *_ = self.parcours()
        admin = self.poste("ADMINISTRATION")
        p = PrestationFinanciere.objects.filter(visite=pk).first()
        r = admin.patch(f"/api/administration/prestations/{p.pk}/", {"mode_prise_en_charge": "AP"}, format="json")
        self.assertEqual(r.data["part_structure"], 800)
        self.assertEqual(admin.patch(f"/api/administration/visites/{pk}/", {"annuler": True}, format="json").status_code, 409)
        tarifs = admin.get("/api/administration/tarifs/").json()
        tarifs["valeur_b"] = 250
        self.assertEqual(admin.put("/api/administration/tarifs/", tarifs, format="json").data["valeur_b"], 250)
        tarifs["natures"].pop("Autres")
        self.assertEqual(admin.put("/api/administration/tarifs/", tarifs, format="json").status_code, 400)
        url = "/api/administration/referentiels/medicaments/"
        self.assertEqual(admin.delete(f"{url}{self.para.pk}/").status_code, 409)
        self.assertEqual(admin.delete(f"{url}{self.fer.pk}/").status_code, 204)

    def test_avis_public_anonyme(self):
        r = APIClient().post("/api/avis/", {"id_centre": self.centres[0].pk, "note_satisfaction": 6}, format="json")
        self.assertEqual(r.status_code, 400)
        r = APIClient().post("/api/avis/", {"id_centre": self.centres[0].pk, "note_satisfaction": 5}, format="json")
        self.assertEqual(r.status_code, 201)


@RAPIDE
class Demonstration(TestCase):
    @override_settings(DEMO_MODE=True)
    def test_jeu_complet_et_rapport(self):
        call_command("peupler_demo", stdout=io.StringIO())
        from gestion import models

        for nom in ("Utilisateur", "JournalAudit", "AvisPatient", "Patient", "Visite", "Document", "Consultation",
                    "ExamenComplementaire", "Medicament", "Prescription", "PrestationFinanciere"):
            self.assertGreaterEqual(getattr(models, nom).objects.count(), 10, nom)
        client = APIClient()
        r = client.post("/api/session/demo/", {"service": "DIRECTION"}, format="json")
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['jeton']}")
        r = client.get("/api/direction/rapport/")
        texte = "\n".join(p.text for p in DocumentWord(io.BytesIO(r.content)).paragraphs)
        for numero in range(42, 48):
            self.assertIn(f"Tableau {numero}", texte)
        self.assertEqual(client.get("/api/direction/statistiques/caisse/?centre=999").status_code, 404)
        # Base vide sur la période : aucun calcul ne doit échouer
        self.assertEqual(client.get("/api/direction/rapport/?mois=2001-01").status_code, 200)
