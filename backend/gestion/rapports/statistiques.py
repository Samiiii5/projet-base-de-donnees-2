"""Statistiques de la Direction.

Chaque section est décrite une seule fois (indicateurs, graphiques, tableaux,
interprétation) ; l'écran et le rapport Word affichent exactement le même contenu.
Seuls des chiffres agrégés sortent d'ici : aucun nom de patient.
"""
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from django.db.models import Q
from django.utils import timezone

from .. import journal
from ..models import (
    TRANCHES_AGE, AvisPatient, CentreSante, Consultation, ExamenComplementaire, JournalAudit, Prescription,
    PrestationFinanciere, ProtectionSociale, Visite, age_au, tranche_pour,
)
from .tableaux import tableaux_42_a_47

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]


def nombre(n):
    return f"{n:,}".replace(",", "\u202f")


def pourcent(partie, total):
    return round(100 * partie / total) if total else 0


def pluriel(n, mot, mots=None):
    return f"{nombre(n)} {mot if n < 2 else mots or mot + 's'}"


class Periode:
    """Un mois civil et un périmètre (un centre, ou None pour les deux)."""

    def __init__(self, mois=None, centre=None):
        try:
            repere = datetime.strptime(mois or "", "%Y-%m")
        except ValueError:
            repere = timezone.localtime().replace(tzinfo=None)
        self.annee, self.mois = repere.year, repere.month
        self.debut = timezone.make_aware(datetime(self.annee, self.mois, 1))
        suivant = datetime(self.annee + self.mois // 12, self.mois % 12 + 1, 1)
        self.fin = timezone.make_aware(suivant)
        self.centre = centre
        self.centres = [centre] if centre else list(CentreSante.objects.all())
        self.code = f"{self.annee}-{self.mois:02d}"
        self.libelle = f"{MOIS[self.mois - 1]} {self.annee}"
        self.perimetre = centre.nom_centre if centre else "Les deux centres (consolidé)"

    def precedente(self):
        veille = self.debut - timedelta(days=1)
        return Periode(f"{veille.year}-{veille.month:02d}", self.centre)

    @property
    def jours(self):
        """Jusqu'à aujourd'hui pour le mois en cours : pas de courbe à zéro dans le futur."""
        fin = min(self.fin, timezone.now() + timedelta(days=1))
        return max(1, (fin - self.debut).days)

    def visites(self):
        qs = Visite.objects.filter(date_heure_arrivee__gte=self.debut, date_heure_arrivee__lt=self.fin)
        qs = qs.exclude(statut_visite=Visite.Statut.ANNULEE)
        return qs.filter(centre=self.centre) if self.centre else qs

    def consultations(self):
        return Consultation.objects.filter(visite__in=self.visites()).exclude(diagnostic_retenu="")

    def examens(self):
        return ExamenComplementaire.objects.filter(visite__in=self.visites())

    def prescriptions(self):
        return Prescription.objects.filter(consultation__visite__in=self.visites())

    def prestations(self):
        """Prestations encaissées dans le mois."""
        qs = PrestationFinanciere.objects.filter(date_facturation__gte=self.debut, date_facturation__lt=self.fin)
        return qs.filter(visite__centre=self.centre) if self.centre else qs

    def avis(self):
        qs = AvisPatient.objects.filter(
            date_avis__gte=timezone.localdate(self.debut), date_avis__lt=timezone.localdate(self.fin)
        )
        return qs.filter(centre=self.centre) if self.centre else qs


# --- Briques ----------------------------------------------------------------

def indicateur(libelle, valeur, unite="", precedent=None, aide=""):
    resultat = {"libelle": libelle, "valeur": valeur, "unite": unite, "aide": aide}
    if precedent and isinstance(valeur, (int, float)):
        resultat["evolution"] = round(100 * (valeur - precedent) / precedent)
    return resultat


def graphique(code, titre, forme, donnees, series=None, unite=""):
    """forme : « courbe », « colonnes » ou « barres » (horizontales)."""
    return {
        "code": code, "titre": titre, "forme": forme, "unite": unite, "donnees": donnees,
        "series": series or [{"cle": "valeur", "libelle": titre}],
    }


def barres(code, titre, compteur, ordre=None, limite=None, unite=""):
    paires = [(o, compteur.get(o, 0)) for o in ordre] if ordre else Counter(compteur).most_common(limite)
    return graphique(code, titre, "barres", [{"libelle": l, "valeur": v} for l, v in paires], unite=unite)


def courbe_par_jour(code, titre, periode, lignes, unite=""):
    """lignes : (date, id_centre, quantité). Une courbe par centre en vue consolidée."""
    cumul = defaultdict(int)
    for moment, id_centre, quantite in lignes:
        cumul[(timezone.localtime(moment).day, id_centre)] += quantite
    donnees = [
        {"libelle": str(j), **{f"c{c.pk}": cumul[(j, c.pk)] for c in periode.centres}}
        for j in range(1, periode.jours + 1)
    ]
    series = [{"cle": f"c{c.pk}", "libelle": c.nom_centre, "centre": c.pk} for c in periode.centres]
    return graphique(code, titre, "courbe", donnees, series, unite)


def premier(compteur):
    return Counter(compteur).most_common(1)[0] if compteur else (None, 0)


def evolution_texte(valeur, precedent, libelle):
    if not precedent:
        return ""
    ecart = pourcent(valeur - precedent, precedent) if valeur >= precedent else -pourcent(precedent - valeur, precedent)
    if ecart == 0:
        return f" Le volume est stable par rapport au mois précédent ({nombre(precedent)} {libelle})."
    sens = "en hausse" if ecart > 0 else "en baisse"
    return f" Ce volume est {sens} de {abs(ecart)} % par rapport au mois précédent ({nombre(precedent)} {libelle})."


# --- Sections ---------------------------------------------------------------

def suivi(p):
    visites = list(p.visites().values_list("pk", "date_heure_arrivee", "centre_id", "statut_visite"))
    total = len(visites)
    avant = p.precedente().visites().count()
    statuts = Counter(v[3] for v in visites)
    consultations = dict(p.consultations().values_list("visite_id", "date_consultation"))
    examens = p.examens()
    avec_examen = examens.values("visite").distinct().count()
    examens_rendus = avec_examen - examens.filter(date_examen__isnull=True).values("visite").distinct().count()
    ordonnances = p.prescriptions().values("consultation").distinct().count()
    servies = ordonnances - p.prescriptions().filter(date_delivrance__isnull=True).values("consultation").distinct().count()
    terminees = statuts[Visite.Statut.TERMINEE]
    attentes = [
        (consultations[pk] - arrivee).total_seconds() / 60 for pk, arrivee, *_ in visites
        if pk in consultations and consultations[pk] >= arrivee
    ]
    attente = round(sum(attentes) / len(attentes)) if attentes else 0

    signales = JournalAudit.objects.filter(
        operation=journal.SIGNALEMENT, date_heure__gte=p.debut, date_heure__lt=p.fin
    )
    if p.centre:
        signales = signales.filter(details__centre=p.centre.nom_centre)
    clos = set(JournalAudit.objects.filter(operation=journal.SUIVI_SIGNALEMENT).filter(
        Q(details__action="RESOLU") | Q(details__action="REJETE")
    ).values_list("objet_cible", flat=True))
    ouverts = sum(f"SIGNALEMENT:{pk}" not in clos for pk in signales.values_list("pk", flat=True))

    etapes = [
        ("Enregistrées à l'accueil", total), ("Consultations validées", len(consultations)),
        ("Avec examens rendus", examens_rendus), ("Avec ordonnance traitée", servies),
        ("Parcours terminés", terminees),
    ]
    texte = []
    if total:
        texte.append(
            f"{pluriel(total, 'visite')} en {p.libelle}." + evolution_texte(total, avant, "visites")
            + f" {pourcent(terminees, total)} % des parcours sont terminés."
        )
        if attentes:
            texte.append(f"Il s'écoule en moyenne {attente} minutes entre l'arrivée et la validation de la consultation.")
        if ordonnances:
            texte.append(f"La pharmacie a traité {servies} ordonnance(s) sur {ordonnances} ({pourcent(servies, ordonnances)} %).")
        if ouverts:
            texte.append(
                f"Attention : {pluriel(ouverts, 'signalement')} d'erreur à traiter par l'administration "
                "avant de considérer ces chiffres comme définitifs."
            )
    return {
        "indicateurs": [
            indicateur("Visites du mois", total, precedent=avant),
            indicateur("Parcours terminés", pourcent(terminees, total), "%"),
            indicateur("De l'arrivée à la fin de consultation", attente, "min", aide="Durée moyenne"),
            indicateur("Signalements à traiter", ouverts),
        ],
        "graphiques": [
            courbe_par_jour("visites_jour", "Visites par jour", p, [(d, c, 1) for _, d, c, _ in visites]),
            graphique("etapes", "Où en sont les visites du mois", "barres",
                      [{"libelle": l, "valeur": v} for l, v in etapes]),
            barres("statuts", "Statut actuel des visites",
                   {s.label: statuts[s.value] for s in Visite.Statut if s != Visite.Statut.ANNULEE},
                   ordre=[s.label for s in Visite.Statut if s != Visite.Statut.ANNULEE]),
        ],
        "tableaux": [], "interpretation": texte,
    }


def accueil(p):
    lignes = list(p.visites().values(
        "patient_id", "date_heure_arrivee", "centre_id", "type_visite", "service_orientation",
        "patient__sexe", "patient__categorie_patient", "patient__date_naissance", "patient__age",
    ))
    total, avant = len(lignes), p.precedente().visites().count()
    ages = Counter()
    for l in lignes:
        naissance = l["patient__date_naissance"]
        age = age_au(naissance, l["date_heure_arrivee"].date()) if naissance else l["patient__age"]
        ages[(tranche_pour(age), l["patient__sexe"])] += 1
    types = Counter(Visite.Type(l["type_visite"]).label for l in lignes)
    orientations = Counter(Visite.Orientation(l["service_orientation"]).label for l in lignes)
    categories = Counter(l["patient__categorie_patient"] for l in lignes)
    heures = Counter(timezone.localtime(l["date_heure_arrivee"]).hour // 3 * 3 for l in lignes)
    patients = {l["patient_id"] for l in lignes}
    connus = Visite.objects.filter(patient__in=patients, date_heure_arrivee__lt=p.debut).values("patient").distinct().count()
    nouveaux = len(patients) - connus
    texte = []
    if total:
        cat, n = premier(categories)
        texte.append(
            f"L'accueil a enregistré {pluriel(total, 'visite')} pour {pluriel(len(patients), 'patient')}, "
            f"dont {nombre(nouveaux)} venu(s) pour la première fois." + evolution_texte(total, avant, "visites")
        )
        texte.append(f"Catégorie la plus représentée : {cat} ({pourcent(n, total)} % des visites).")
        h, n = premier(heures)
        texte.append(f"Le créneau le plus chargé est {h} h - {h + 3} h ({pourcent(n, total)} % des arrivées).")
    return {
        "indicateurs": [
            indicateur("Visites enregistrées", total, precedent=avant),
            indicateur("Patients différents", len(patients)),
            indicateur("Nouveaux patients", nouveaux, aide="Première visite connue"),
            indicateur("Premières consultations", types["Première consultation"]),
        ],
        "graphiques": [
            graphique("ages", "Visites par tranche d'âge et sexe", "colonnes",
                      [{"libelle": t.replace(" ans", ""), "F": ages[(t, "F")], "M": ages[(t, "M")]} for t in TRANCHES_AGE],
                      [{"cle": "F", "libelle": "Femmes"}, {"cle": "M", "libelle": "Hommes"}]),
            graphique("heures", "Heures d'arrivée", "colonnes",
                      [{"libelle": f"{h}h-{h + 3}h", "valeur": heures[h]} for h in range(0, 24, 3)]),
            barres("types", "Types de visite", types, [t.label for t in Visite.Type]),
            barres("orientations", "Services d'orientation", orientations, [o.label for o in Visite.Orientation]),
            barres("categories", "Catégories de patients", categories),
        ],
        "tableaux": [], "interpretation": texte,
    }


def consultations(p):
    lignes = list(p.consultations().values(
        "date_consultation", "visite__centre_id", "diagnostic_retenu", "recherche_tuberculose",
        "utilisateur_praticien__specialite", "visite__type_visite", "visite__grossesse",
    ))
    total, avant = len(lignes), p.precedente().consultations().count()
    hors_soins = [l for l in lignes if l["visite__type_visite"] != Visite.Type.SOINS]
    diagnostics = Counter(l["diagnostic_retenu"].strip().capitalize() for l in hors_soins)
    specialites = Counter(l["utilisateur_praticien__specialite"] or "Non précisée" for l in lignes)
    tb = sum(l["recherche_tuberculose"] != "Non recherchée" for l in lignes)
    grossesses = sum(bool(l["visite__grossesse"]) for l in lignes)
    texte = []
    if total:
        texte.append(f"{pluriel(total, 'consultation validée', 'consultations validées')}." + evolution_texte(total, avant, "consultations"))
        if diagnostics:
            diag, n = premier(diagnostics)
            texte.append(f"Premier motif médical : {diag} ({pluriel(n, 'cas', 'cas')}, {pourcent(n, len(hors_soins))} % des diagnostics).")
        palu = sum(n for d, n in diagnostics.items() if "palu" in d.lower())
        if palu:
            texte.append(f"Le paludisme représente {pourcent(palu, len(hors_soins))} % des diagnostics posés.")
        texte.append(f"La tuberculose a été recherchée dans {pourcent(tb, total)} % des consultations.")
    return {
        "indicateurs": [
            indicateur("Consultations validées", total, precedent=avant),
            indicateur("Diagnostics différents", len(diagnostics)),
            indicateur("Tuberculose recherchée", pourcent(tb, total), "%"),
            indicateur("Patientes enceintes", grossesses),
        ],
        "graphiques": [
            courbe_par_jour("consultations_jour", "Consultations par jour", p,
                            [(l["date_consultation"], l["visite__centre_id"], 1) for l in lignes
                             if p.debut <= l["date_consultation"] < p.fin]),
            barres("diagnostics", "Diagnostics les plus fréquents", diagnostics, limite=10),
            barres("specialites", "Consultations par spécialité", specialites),
        ],
        "tableaux": [], "interpretation": texte,
    }


def laboratoire(p):
    lignes = list(p.examens().values(
        "specialite_labo", "type_examen", "date_demande", "date_examen", "cotation_b", "patient_exterieur", "milda",
        "cdip_propose", "cdip_realise", "visite__centre_id",
    ))
    faits = [l for l in lignes if l["date_examen"]]
    avant = p.precedente().examens().filter(date_examen__isnull=False).count()
    specialites = Counter(l["specialite_labo"] for l in faits)
    types = Counter(l["type_examen"] for l in faits)
    delais = [(l["date_examen"] - l["date_demande"]).total_seconds() / 60 for l in faits]
    delai = round(sum(delais) / len(delais)) if delais else 0
    exterieurs = sum(l["patient_exterieur"] for l in faits)
    propose, realise = sum(l["cdip_propose"] for l in faits), sum(l["cdip_realise"] for l in faits)
    cles = {
        "TDR Paludisme": sum("tdr" in l["type_examen"].lower() for l in faits),
        "Goutte épaisse": sum("goutte" in l["type_examen"].lower() for l in faits),
        "Glycémie": sum("glycémie" in l["type_examen"].lower() for l in faits),
        "MILDA remises": sum(l["milda"] for l in faits),
        "CDIP proposés": propose, "CDIP réalisés": realise,
    }
    texte = []
    if lignes:
        spe, n = premier(specialites)
        texte.append(
            f"{pluriel(len(faits), 'examen rendu', 'examens rendus')} sur {nombre(len(lignes))} demandé(s)."
            + evolution_texte(len(faits), avant, "examens")
        )
        if spe:
            texte.append(f"La spécialité la plus sollicitée est : {spe} ({pourcent(n, len(faits))} % des examens).")
            texte.append(f"Un résultat est rendu en {delai} minutes en moyenne ; {pourcent(exterieurs, len(faits))} % des examens concernent des patients extérieurs.")
        if propose:
            texte.append(f"Le dépistage du VIH a été accepté et réalisé dans {pourcent(realise, propose)} % des cas où il a été proposé.")
    return {
        "indicateurs": [
            indicateur("Examens rendus", len(faits), precedent=avant),
            indicateur("Examens en attente", len(lignes) - len(faits)),
            indicateur("Délai moyen de rendu", delai, "min"),
            indicateur("Total des cotations B", sum(l["cotation_b"] for l in faits)),
        ],
        "graphiques": [
            courbe_par_jour("examens_jour", "Examens rendus par jour", p,
                            [(l["date_examen"], l["visite__centre_id"], 1) for l in faits if l["date_examen"] < p.fin]),
            barres("specialites_labo", "Examens par spécialité", specialites,
                   [s for s, _ in ExamenComplementaire.SPECIALITES]),
            barres("suivi_labo", "Suivis particuliers", cles, list(cles)),
            barres("types_examens", "Examens les plus demandés", types, limite=8),
        ],
        "tableaux": [], "interpretation": texte,
    }


def pharmacie(p):
    lignes = list(p.prescriptions().values(
        "consultation_id", "medicament__nom_medicament", "medicament__forme_dosage", "quantite_prescrite",
        "quantite_delivree", "date_delivrance", "consultation__visite__centre_id",
    ))
    ordonnances = {l["consultation_id"] for l in lignes}
    avant = p.precedente().prescriptions().values("consultation").distinct().count()
    traitees = [l for l in lignes if l["date_delivrance"]]
    quantites = Counter()
    for l in traitees:
        quantites[f"{l['medicament__nom_medicament']} {l['medicament__forme_dosage']}".strip()] += l["quantite_delivree"]
    prescrit = sum(l["quantite_prescrite"] for l in traitees)
    delivre = sum(l["quantite_delivree"] for l in traitees)
    etat = {
        "Délivrées en totalité": sum(l["quantite_delivree"] == l["quantite_prescrite"] for l in traitees),
        "Délivrées en partie": sum(0 < l["quantite_delivree"] < l["quantite_prescrite"] for l in traitees),
        "Non disponibles": sum(l["quantite_delivree"] == 0 for l in traitees),
        "À traiter": len(lignes) - len(traitees),
    }
    texte = []
    if lignes:
        texte.append(
            f"{pluriel(len(ordonnances), 'ordonnance reçue', 'ordonnances reçues')}, soit {pluriel(len(lignes), 'ligne')} de médicaments."
            + evolution_texte(len(ordonnances), avant, "ordonnances")
        )
        if traitees:
            texte.append(f"{pourcent(delivre, prescrit)} % des quantités prescrites ont été délivrées.")
        if delivre:
            med, n = premier(quantites)
            texte.append(f"Médicament le plus délivré : {med} ({pluriel(n, 'unité')}).")
        if etat["Non disponibles"]:
            texte.append(f"{pluriel(etat['Non disponibles'], 'ligne')} n'ont pas pu être servies : vérifier les stocks concernés.")
    return {
        "indicateurs": [
            indicateur("Ordonnances reçues", len(ordonnances), precedent=avant),
            indicateur("Quantités délivrées", delivre),
            indicateur("Taux de délivrance", pourcent(delivre, prescrit), "%", aide="Délivré / prescrit"),
            indicateur("Lignes à traiter", etat["À traiter"]),
        ],
        "graphiques": [
            courbe_par_jour("delivrances_jour", "Quantités délivrées par jour", p, [
                (l["date_delivrance"], l["consultation__visite__centre_id"], l["quantite_delivree"])
                for l in traitees if l["date_delivrance"] < p.fin
            ]),
            barres("medicaments", "Médicaments les plus délivrés", quantites, limite=10, unite="unités"),
            barres("etat_lignes", "État des lignes de prescription", etat, list(etat)),
        ],
        "tableaux": [], "interpretation": texte,
    }


def caisse(p):
    lignes = list(p.prestations().values(
        "nature_prestation", "cout_unitaire", "montant_recu", "part_structure", "mode_prise_en_charge",
        "date_facturation", "visite__centre_id",
    ))
    recu = sum(l["montant_recu"] for l in lignes)
    part = sum(l["part_structure"] for l in lignes)
    cout = sum(l["cout_unitaire"] for l in lignes)
    avant = sum(p.precedente().prestations().values_list("montant_recu", flat=True))
    natures, modes = Counter(), Counter()
    for l in lignes:
        natures[l["nature_prestation"]] += l["montant_recu"]
        modes[ProtectionSociale(l["mode_prise_en_charge"]).label] += l["part_structure"]
    reste = cout - recu - part
    texte = []
    if lignes:
        texte.append(f"{nombre(recu)} F CFA encaissés sur {pluriel(len(lignes), 'prestation')}." + evolution_texte(recu, avant, "F CFA"))
        if recu:
            nat, n = premier(natures)
            texte.append(f"Première source de recettes : {nat} ({pourcent(n, recu)} %).")
        texte.append(f"La part prise en charge à recouvrer s'élève à {nombre(part)} F CFA, soit {pourcent(part, cout)} % du montant facturé.")
        if reste:
            texte.append(f"{nombre(reste)} F CFA restent dus par des patients.")
    return {
        "indicateurs": [
            indicateur("Recettes encaissées", recu, "F", precedent=avant),
            indicateur("Part structure à recouvrer", part, "F"),
            indicateur("Restes à payer", reste, "F"),
            indicateur("Prestations facturées", len(lignes)),
        ],
        "graphiques": [
            courbe_par_jour("recettes_jour", "Recettes par jour", p, [
                (l["date_facturation"], l["visite__centre_id"], l["montant_recu"]) for l in lignes
            ], "F"),
            barres("natures", "Recettes par nature de prestation", natures,
                   [n for n, _ in PrestationFinanciere.NATURES], unite="F"),
            barres("part_modes", "Part structure par couverture sociale", modes,
                   [m.label for m in ProtectionSociale if m != ProtectionSociale.NON_ASSURE], unite="F"),
        ],
        "tableaux": [], "interpretation": texte,
    }


def avis(p):
    lignes = list(p.avis().values("note_satisfaction", "commentaire", "date_avis", "centre__nom_centre"))
    notes = Counter(l["note_satisfaction"] for l in lignes)
    total = len(lignes)
    moyenne = round(sum(l["note_satisfaction"] for l in lignes) / total, 1) if total else 0
    satisfaits = notes[4] + notes[5]
    # Six derniers mois, par centre
    historique, repere = [], p
    for _ in range(6):
        ligne = {"libelle": f"{MOIS[repere.mois - 1][:4]}. {str(repere.annee)[2:]}"}
        par_centre = defaultdict(list)
        for id_centre, note in repere.avis().values_list("centre_id", "note_satisfaction"):
            par_centre[id_centre].append(note)
        for c in p.centres:
            v = par_centre[c.pk]
            ligne[f"c{c.pk}"] = round(sum(v) / len(v), 1) if v else None
        historique.insert(0, ligne)
        repere = repere.precedente()
    texte = []
    if total:
        texte.append(f"{pluriel(total, 'avis', 'avis')} anonymes, note moyenne de {str(moyenne).replace('.', ',')} sur 5.")
        texte.append(f"{pourcent(satisfaits, total)} % des répondants donnent 4 ou 5.")
        if notes[1] + notes[2]:
            texte.append(f"{pluriel(notes[1] + notes[2], 'avis', 'avis')} avec une note de 1 ou 2 : lire les commentaires pour identifier les points à améliorer.")
        if total < 10:
            texte.append("Le nombre d'avis est faible : ces résultats sont indicatifs.")
    return {
        "indicateurs": [
            indicateur("Avis reçus", total),
            indicateur("Note moyenne", moyenne, "/ 5"),
            indicateur("Patients satisfaits", pourcent(satisfaits, total), "%", aide="Notes 4 et 5"),
        ],
        "graphiques": [
            graphique("notes", "Répartition des notes", "colonnes",
                      [{"libelle": f"{n} / 5", "valeur": notes[n]} for n in range(1, 6)]),
            graphique("notes_mois", "Note moyenne sur six mois", "courbe", historique,
                      [{"cle": f"c{c.pk}", "libelle": c.nom_centre, "centre": c.pk} for c in p.centres], "/ 5"),
        ],
        "tableaux": [{
            "titre": "Commentaires du mois", "colonnes": ["Date", "Centre", "Note", "Commentaire"],
            "lignes": [
                [f"{l['date_avis']:%d/%m/%Y}", l["centre__nom_centre"], f"{l['note_satisfaction']} / 5", l["commentaire"]]
                for l in lignes if l["commentaire"]
            ],
        }],
        "interpretation": texte,
    }


def rapport(p):
    return {"indicateurs": [], "graphiques": [], "tableaux": tableaux_42_a_47(p), "interpretation": []}


SECTIONS = {
    "suivi": ("Suivi global des parcours patients", suivi),
    "accueil": ("Accueil", accueil),
    "consultations": ("Consultations", consultations),
    "laboratoire": ("Laboratoire", laboratoire),
    "pharmacie": ("Pharmacie", pharmacie),
    "caisse": ("Caisse", caisse),
    "avis": ("Avis patients anonymes", avis),
    "rapport": ("Tableaux 42 à 47 du rapport mensuel", rapport),
}


def section(code, periode):
    titre, construire = SECTIONS[code]
    contenu = construire(periode)
    if not contenu["interpretation"] and code != "rapport":
        contenu["interpretation"] = ["Aucune activité enregistrée sur cette période."]
    return {
        "code": code, "titre": titre, "mois": periode.code, "mois_libelle": periode.libelle,
        "perimetre": periode.perimetre, **contenu,
    }
