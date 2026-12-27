"""Tableaux 42 à 47 du rapport mensuel.

Le cahier des charges cite ces tableaux par leur numéro sans en donner le contenu.
Ils sont construits ici à partir de ses nomenclatures (spécialités de laboratoire,
natures de prestation, protection sociale, tranches d'âge). Pour les aligner sur le
canevas officiel, il suffit de modifier les titres et les fonctions de ce fichier :
l'écran et l'export Word suivent.
"""
from collections import Counter

from ..models import TRANCHES_AGE, ExamenComplementaire, PrestationFinanciere, ProtectionSociale, Visite, age_au, tranche_pour


def _tableau(numero, titre, colonnes, lignes, lecture, total=True):
    if total:
        sommes = [sum(l[i] for l in lignes) for i in range(1, len(colonnes))]
        lignes = lignes + [["Total", *sommes]]
    return {
        "numero": numero, "titre": f"Tableau {numero} - {titre}", "colonnes": colonnes, "lignes": lignes,
        "total": total, "interpretation": lecture,
    }


def _tete(lignes, indice, unite):
    """Phrase de lecture : la ligne dominante et son poids."""
    total = sum(l[indice] for l in lignes)
    if not total:
        return "Aucune donnée sur la période."
    haut = max(lignes, key=lambda l: l[indice])
    montant = f"{haut[indice]:,}".replace(",", "\u202f")
    return f"« {haut[0]} » arrive en tête avec {montant} {unite}, soit {round(100 * haut[indice] / total)} % du total."


def t42(p):
    c = Counter()
    for spe, ext, b in p.examens().filter(date_examen__isnull=False).values_list(
        "specialite_labo", "patient_exterieur", "cotation_b"
    ):
        c[spe, "ext" if ext else "int"] += 1
        c[spe, "b"] += b
    lignes = [
        [s, c[s, "int"], c[s, "ext"], c[s, "int"] + c[s, "ext"], c[s, "b"]] for s, _ in ExamenComplementaire.SPECIALITES
    ]
    return _tableau(42, "Examens de laboratoire par spécialité",
                    ["Spécialité", "Patients internes", "Patients extérieurs", "Total examens", "Cotation B"],
                    lignes, _tete(lignes, 3, "examen(s)"))


def t43(p):
    faits = list(p.examens().filter(date_examen__isnull=False).values(
        "type_examen", "milda", "cdip_propose", "cdip_realise", "visite__centre_id"
    ))
    regles = [
        ("TDR Paludisme", lambda e: "tdr" in e["type_examen"].lower()),
        ("Goutte épaisse", lambda e: "goutte" in e["type_examen"].lower()),
        ("Glycémie", lambda e: "glycémie" in e["type_examen"].lower()),
        ("MILDA remises", lambda e: e["milda"]),
        ("CDIP / VIH proposés", lambda e: e["cdip_propose"]),
        ("CDIP / VIH réalisés", lambda e: e["cdip_realise"]),
    ]
    lignes = [
        [nom, *[sum(bool(r(e)) for e in faits if e["visite__centre_id"] == c.pk) for c in p.centres]]
        for nom, r in regles
    ]
    colonnes = ["Suivi", *[c.nom_centre for c in p.centres]]
    if len(p.centres) > 1:
        lignes = [[*l, sum(l[1:])] for l in lignes]
        colonnes.append("Ensemble")
    n = {l[0]: l[-1] for l in lignes}
    lecture = (
        f"{n['TDR Paludisme'] + n['Goutte épaisse']} examen(s) de recherche du paludisme ; "
        f"{n['CDIP / VIH réalisés']} dépistage(s) du VIH réalisé(s) pour {n['CDIP / VIH proposés']} proposé(s)."
    )
    return _tableau(43, "Paludisme, glycémie, MILDA et dépistage CDIP / VIH", colonnes, lignes, lecture, total=False)


def t44(p):
    c = Counter()
    for sexe, naissance, age, arrivee in p.visites().values_list(
        "patient__sexe", "patient__date_naissance", "patient__age", "date_heure_arrivee"
    ):
        c[tranche_pour(age_au(naissance, arrivee.date()) if naissance else age), sexe] += 1
    lignes = [[t, c[t, "F"], c[t, "M"], c[t, "F"] + c[t, "M"]] for t in TRANCHES_AGE]
    return _tableau(44, "Fréquentation par tranche d'âge et sexe",
                    ["Tranche d'âge", "Féminin", "Masculin", "Total"], lignes, _tete(lignes, 3, "visite(s)"))


def t45(p):
    c = Counter(p.visites().values_list("patient__protection_sociale", "type_visite"))
    lignes = [
        [m.label, *[c[m.value, t.value] for t in Visite.Type], sum(c[m.value, t.value] for t in Visite.Type)]
        for m in ProtectionSociale
    ]
    return _tableau(45, "Visites par protection sociale et type de visite",
                    ["Protection sociale", *[t.label for t in Visite.Type], "Total"], lignes,
                    _tete(lignes, 4, "visite(s)"))


def _finances(p, champ, valeurs):
    c = Counter()
    for cle, cout, recu, part in p.prestations().values_list(champ, "cout_unitaire", "montant_recu", "part_structure"):
        c[cle, "n"] += 1
        c[cle, "cout"] += cout
        c[cle, "recu"] += recu
        c[cle, "part"] += part
        c[cle, "reste"] += cout - recu - part
    return [[libelle, *[c[v, k] for k in ("n", "cout", "recu", "part", "reste")]] for v, libelle in valeurs]


MONTANTS = ["Nombre", "Montant facturé (F)", "Montant reçu (F)", "Part structure (F)", "Reste dû (F)"]


def t46(p):
    lignes = _finances(p, "nature_prestation", PrestationFinanciere.NATURES)
    return _tableau(46, "Recettes par nature de prestation", ["Nature de prestation", *MONTANTS], lignes,
                    _tete(lignes, 3, "F CFA reçus"))


def t47(p):
    lignes = _finances(p, "mode_prise_en_charge", ProtectionSociale.choices)
    return _tableau(47, "Part structure à recouvrer par mode de prise en charge",
                    ["Mode de prise en charge", *MONTANTS], lignes, _tete(lignes, 4, "F CFA à recouvrer"))


def tableaux_42_a_47(periode):
    return [t(periode) for t in (t42, t43, t44, t45, t46, t47)]
