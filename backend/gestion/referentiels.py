"""Listes de valeurs et tarifs.

Centres et médicaments ont leur table. Les tarifs et les types d'examens n'en ont pas
dans le MLDR : leurs valeurs de départ sont ici, et chaque mise à jour faite par
l'Administration est une nouvelle version enregistrée au journal (historique complet,
incluse dans les sauvegardes).
"""
from . import journal
from .models import (
    TRANCHES_AGE, Consultation, ExamenComplementaire, JournalAudit, Patient, Prescription, PrestationFinanciere,
    ProtectionSociale, Visite,
)

SPECIALITES_MEDICALES = ["Médecine générale", "ORL", "Odontologie", "Soins infirmiers"]
SPECIALITE_ORIENTATION = {
    "Médecine générale": "MEDECINE", "ORL": "ORL", "Odontologie": "ODONTOLOGIE", "Soins infirmiers": "SOINS",
}

# Montants et taux de départ, À VALIDER par l'établissement (écran Référentiels).
TARIFS = {
    "natures": {
        "Consultations": 1000, "Accouchement": 15000, "Urgences": 3000, "Mise en observation": 2500,
        "Laboratoire": 0, "Odontologie": 3000, "Petite chirurgie": 5000, "Autres": 500,
    },
    "controle": 0,
    "valeur_b": 100,
    "couverture": {"NON_ASSURE": 0, "CMU": 70, "AP": 80, "CMU_AP": 100, "INDIGENT": 100},
}
TYPES_EXAMENS = [
    {"specialite": s, "type": t, "cotation_b": b}
    for s, t, b in [
        ("Hématologie", "Numération formule sanguine (NFS)", 40),
        ("Hématologie", "Groupe sanguin et rhésus", 20),
        ("Hématologie", "Électrophorèse de l'hémoglobine", 50),
        ("Hématologie", "Vitesse de sédimentation", 10),
        ("Biochimie", "Glycémie", 10),
        ("Biochimie", "Créatininémie", 15),
        ("Biochimie", "Transaminases (ASAT / ALAT)", 30),
        ("Biochimie", "Bilan lipidique", 40),
        ("Bactériologie-virologie", "Examen cytobactériologique des urines (ECBU)", 40),
        ("Bactériologie-virologie", "Dépistage VIH (CDIP)", 0),
        ("Bactériologie-virologie", "Coproculture", 40),
        ("Parasitologie", "TDR Paludisme", 10),
        ("Parasitologie", "Goutte épaisse", 15),
        ("Parasitologie", "Selles - parasites (KAOP)", 15),
        ("Immunologie", "Antigène HBs", 30),
        ("Immunologie", "Sérologie de Widal", 25),
        ("Immunologie", "Test de grossesse", 15),
        ("Histologie", "Frottis cervico-vaginal", 50),
        ("Autres", "Autre examen", 10),
    ]
]
DEFAUTS = {"TARIFS": TARIFS, "TYPES_EXAMENS": TYPES_EXAMENS}


def lire(nom):
    ligne = JournalAudit.objects.filter(operation=journal.REFERENTIEL, objet_cible=f"REFERENTIEL:{nom}").first()
    return ligne.details["valeur"] if ligne else DEFAUTS[nom]


def ecrire(nom, valeur, utilisateur):
    journal.tracer(utilisateur, journal.REFERENTIEL, f"REFERENTIEL:{nom}", {"valeur": valeur})


def _options(choix):
    return [{"valeur": v, "libelle": l} for v, l in choix]


def listes():
    return {
        "tranches_age": TRANCHES_AGE,
        "sexes": _options(Patient.SEXES),
        "categories": [v for v, _ in Patient.CATEGORIES],
        "statuts_conjugaux": [v for v, _ in Patient.CONJUGAL],
        "groupes_sanguins": [v for v, _ in Patient.GROUPES],
        "protections": _options(ProtectionSociale.choices),
        "types_visite": _options(Visite.Type.choices),
        "orientations": _options(Visite.Orientation.choices),
        "modes_entree": [v for v, _ in Visite.MODES_ENTREE],
        "tuberculose": [v for v, _ in Consultation.TUBERCULOSE],
        "specialites_labo": [v for v, _ in ExamenComplementaire.SPECIALITES],
        "voies": [v for v, _ in Prescription.VOIES],
        "natures": [v for v, _ in PrestationFinanciere.NATURES],
        "specialites_medicales": SPECIALITES_MEDICALES,
    }
