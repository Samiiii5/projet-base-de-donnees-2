"""Règles métier partagées : numérotation, avancement du parcours, facturation."""
import re

from django.db import IntegrityError, transaction
from django.db.models import Q, Value
from django.db.models.functions import Coalesce, Concat, Lower
from django.db.models import CharField, Func
from django.utils import timezone

from . import journal, referentiels
from .apps import sans_accent
from .erreurs import Conflit
from .models import Consultation, Patient, PrestationFinanciere, Visite

ACCENTS = "àâäáãéèêëíîïìóôöòõúùûüçñÀÂÄÁÃÉÈÊËÍÎÏÌÓÔÖÒÕÚÙÛÜÇÑ"
SANS_ACCENTS = "aaaaaeeeeiiiiooooouuuucnAAAAAEEEEIIIIOOOOOUUUUCN"


def bornes_du_jour(jour=None):
    from datetime import datetime, time, timedelta

    jour = jour or timezone.localdate()
    debut = timezone.make_aware(datetime.combine(jour, time.min))
    return debut, debut + timedelta(days=1)


# --- Patients ---------------------------------------------------------------

def rechercher_patients(texte, limite=20):
    """Chaque mot doit se retrouver dans l'identité, sans tenir compte des accents."""
    mots = sans_accent(texte).split()[:6]
    if not mots:
        return Patient.objects.none()
    champs = [
        "nom", "prenoms", "matricule_ou_carte_etudiant", "contacts", "ecole_departement_classe", "profession",
    ]
    morceaux = []
    for champ in champs:
        morceaux += [Coalesce(champ, Value("")), Value(" ")]
    qs = Patient.objects.annotate(
        identite=Lower(Func(
            Concat(*morceaux, output_field=CharField()), Value(ACCENTS), Value(SANS_ACCENTS),
            function="TRANSLATE", output_field=CharField(),
        ))
    )
    for mot in mots:
        filtre = Q(identite__contains=mot)
        chiffres = re.sub(r"\D", "", mot)
        if re.fullmatch(r"p?-?0*\d+", mot) and chiffres and len(chiffres) < 10:
            filtre |= Q(pk=int(chiffres))
        qs = qs.filter(filtre)
    return qs[:limite]


def doublons_probables(donnees, exclure=None):
    """Même matricule, ou mêmes nom et prénoms (à la date de naissance près)."""
    nom, prenoms = sans_accent(donnees.get("nom")), sans_accent(donnees.get("prenoms"))
    matricule = sans_accent(donnees.get("matricule_ou_carte_etudiant"))
    naissance = donnees.get("date_naissance")
    trouves = {}
    if matricule:
        for p in Patient.objects.filter(matricule_ou_carte_etudiant__iexact=matricule)[:5]:
            trouves[p.pk] = p
    if nom and prenoms:
        for p in rechercher_patients(f"{nom} {prenoms}", 30):
            identique = sans_accent(p.nom) == nom and sans_accent(p.prenoms) == prenoms
            if identique and (not naissance or not p.date_naissance or p.date_naissance == naissance):
                trouves[p.pk] = p
    trouves.pop(exclure, None)
    return list(trouves.values())


@transaction.atomic
def fusionner(garde_id, doublon_id, auteur):
    if garde_id == doublon_id:
        raise Conflit("Choisissez deux dossiers différents.")
    dossiers = {p.pk: p for p in Patient.objects.select_for_update().filter(pk__in=[garde_id, doublon_id])}
    if len(dossiers) != 2:
        raise Conflit("Un des deux dossiers n'existe plus.")
    garde, doublon = dossiers[garde_id], dossiers[doublon_id]
    completes = []
    for champ in Patient._meta.concrete_fields:
        if champ.primary_key or champ.name in ("age", "tranche_age", "type_population"):
            continue
        if getattr(garde, champ.name) in ("", None) and getattr(doublon, champ.name) not in ("", None):
            setattr(garde, champ.name, getattr(doublon, champ.name))
            completes.append(champ.name)
    visites = list(doublon.visites.values_list("pk", flat=True))
    doublon.visites.update(patient=garde)
    identite = f"{doublon.nom} {doublon.prenoms}"
    doublon.delete()
    garde.save()
    journal.tracer(auteur, journal.FUSION, f"PATIENT:{garde.pk}", {
        "dossier_absorbe": doublon_id, "identite_absorbee": identite,
        "visites_deplacees": visites, "champs_completes": completes,
    })
    return garde


# --- Visites ----------------------------------------------------------------

def creer_visite(patient, centre, agent, **champs):
    debut, fin = bornes_du_jour()
    ouverte = patient.visites.filter(
        date_heure_arrivee__gte=debut, date_heure_arrivee__lt=fin, statut_visite=Visite.Statut.EN_ATTENTE
    ).first()
    if ouverte:
        raise Conflit(f"Ce patient est déjà dans la file du jour (n° {ouverte.numero_ordre}).")
    prefixe = f"{centre.nom_centre.split()[-1][0].upper()}{timezone.localdate():%y%m%d}-"
    for _ in range(5):
        dernier = (
            Visite.objects.filter(centre=centre, numero_ordre__startswith=prefixe)
            .order_by("-numero_ordre").values_list("numero_ordre", flat=True).first()
        )
        suivant = int(dernier.rsplit("-", 1)[1]) + 1 if dernier else 1
        try:
            with transaction.atomic():
                visite = Visite.objects.create(
                    patient=patient, centre=centre, utilisateur_accueil=agent,
                    numero_ordre=f"{prefixe}{suivant:03d}", **champs,
                )
                patient.save()  # met l'âge et la tranche d'âge à jour
                journal.tracer(agent, journal.CREATION, visite, {"numero_ordre": visite.numero_ordre})
                return visite
        except IntegrityError:
            continue  # un autre poste vient de prendre ce numéro
    raise Conflit("Le numéro d'ordre n'a pas pu être attribué. Réessayez.")


def est_validee(consultation):
    return bool(consultation and consultation.diagnostic_retenu)


def actualiser_statut(visite):
    """Le statut se déduit toujours de l'état réel du dossier : aucun service n'a à
    « envoyer » le patient au suivant."""
    S = Visite.Statut
    if visite.statut_visite == S.ANNULEE:
        return visite
    consultation = Consultation.objects.filter(visite=visite).first()
    examens = list(visite.examens.values_list("date_examen", flat=True))
    en_attente = any(d is None for d in examens)
    direct_labo = visite.service_orientation == Visite.Orientation.LABORATOIRE
    if est_validee(consultation) or (direct_labo and examens and not en_attente):
        a_regler = visite.prestations.filter(date_facturation__isnull=True).exists()
        statut = S.A_LA_CAISSE if a_regler else S.TERMINEE
    elif examens:
        statut = S.ATTENTE_RESULTATS if en_attente else S.RESULTATS_PRETS
    elif consultation:
        statut = S.EN_COURS
    else:
        statut = S.EN_ATTENTE
    if statut != visite.statut_visite:
        visite.statut_visite = statut
        visite.save(update_fields=["statut_visite"])
    return visite


# --- Facturation ------------------------------------------------------------

def part_prise_en_charge(cout, mode, tarifs=None):
    taux = (tarifs or referentiels.lire("TARIFS"))["couverture"].get(mode, 0)
    return cout * taux // 100


def transmettre_a_la_caisse(visite, nature, cout, agent):
    """Le service qui a réalisé l'acte transmet un montant, jamais le détail médical."""
    if cout <= 0:
        return None
    mode = visite.patient.protection_sociale
    prestation = PrestationFinanciere.objects.create(
        visite=visite, nature_prestation=nature, cout_unitaire=cout, mode_prise_en_charge=mode,
        part_structure=part_prise_en_charge(cout, mode),
    )
    journal.tracer(agent, journal.CREATION, prestation, {"nature": nature, "cout": cout})
    return prestation


def facturer_consultation(visite, agent):
    tarifs = referentiels.lire("TARIFS")
    if visite.mode_entree == "Urgence":
        nature = "Urgences"
    elif visite.service_orientation == Visite.Orientation.ODONTOLOGIE:
        nature = "Odontologie"
    elif visite.type_visite == Visite.Type.SOINS:
        nature = "Autres"
    else:
        nature = "Consultations"
    controle = visite.type_visite == Visite.Type.CONTROLE and nature == "Consultations"
    cout = tarifs["controle"] if controle else tarifs["natures"].get(nature, 0)
    return transmettre_a_la_caisse(visite, nature, cout, agent)
