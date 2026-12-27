"""Export Word du rapport mensuel : statistiques, graphiques et lecture étape par étape."""
import io

import matplotlib

matplotlib.use("Agg")

from docx import Document as DocumentWord
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from django.utils import timezone
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from .statistiques import SECTIONS, nombre, section

SARCELLE, ENCRE, GRIS = "#0F766E", "#1E293B", "#64748B"
SERIES = ["#00948B", "#E2703A"]


def _valeur(v):
    if v is None:
        return "-"
    if isinstance(v, bool):
        return "Oui" if v else "Non"
    if isinstance(v, int):
        return nombre(v)
    return str(v).replace(".", ",") if isinstance(v, float) else str(v)


def _image(g):
    """Figure matplotlib indépendante (pas de pyplot : sans danger entre requêtes)."""
    donnees, series = g["donnees"], g["series"]
    libelles = [d["libelle"] for d in donnees]
    hauteur = max(1.8, 0.34 * len(donnees) + 0.6) if g["forme"] == "barres" else 2.8
    fig = Figure(figsize=(6.4, hauteur), dpi=200, layout="constrained")
    ax = fig.subplots()
    ax.tick_params(colors=GRIS, labelsize=8, length=0)
    for bord in ("top", "right", "left"):
        ax.spines[bord].set_visible(False)
    ax.spines["bottom"].set_color("#CBD5E1")
    if g["forme"] == "barres":
        valeurs = [d["valeur"] or 0 for d in donnees]
        traits = ax.barh(range(len(libelles)), valeurs, height=0.55, color=SERIES[0])
        ax.set_yticks(range(len(libelles)), [l if len(l) < 42 else l[:40] + "…" for l in libelles], color=ENCRE)
        ax.invert_yaxis()
        ax.bar_label(traits, [nombre(v) for v in valeurs], padding=4, fontsize=8, color=ENCRE)
        ax.xaxis.set_visible(False)
        ax.spines["bottom"].set_visible(False)
        ax.margins(x=0.15)
    else:
        ax.grid(axis="y", color="#E2E8F0", linewidth=0.8)
        ax.set_axisbelow(True)
        positions = range(len(libelles))
        for i, s in enumerate(series):
            valeurs = [d.get(s["cle"]) for d in donnees]
            if g["forme"] == "courbe":
                ax.plot(positions, [float("nan") if v is None else v for v in valeurs], color=SERIES[i % 2],
                        linewidth=2, marker="o", markersize=3.5, label=s["libelle"])
            else:
                largeur = 0.7 / len(series)
                decalage = (i - (len(series) - 1) / 2) * largeur
                ax.bar([x + decalage for x in positions], valeurs, width=largeur * 0.92, color=SERIES[i % 2],
                       label=s["libelle"])
        pas = max(1, len(libelles) // 12)
        ax.set_xticks(list(positions)[::pas], libelles[::pas])
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        ax.yaxis.set_major_formatter(lambda v, _: nombre(int(v)))
        if len(series) > 1:
            ax.legend(frameon=False, fontsize=8, labelcolor=ENCRE, loc="lower left", bbox_to_anchor=(0, 1), ncols=2)
    flux = io.BytesIO()
    fig.savefig(flux, format="png")
    flux.seek(0)
    return flux


def _fond(cellule, couleur):
    proprietes = cellule._tc.get_or_add_tcPr()
    fond = OxmlElement("w:shd")
    fond.set(qn("w:val"), "clear")
    fond.set(qn("w:color"), "auto")
    fond.set(qn("w:fill"), couleur)
    proprietes.append(fond)


def _tableau(doc, colonnes, lignes, total=False):
    table = doc.add_table(rows=1, cols=len(colonnes), style="Table Grid")
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    entete = OxmlElement("w:tblHeader")
    entete.set(qn("w:val"), "true")
    table.rows[0]._tr.get_or_add_trPr().append(entete)

    def ecrire(cellule, valeur, gras=False, couleur=None):
        paragraphe = cellule.paragraphs[0]
        paragraphe.paragraph_format.space_after = Pt(2)
        paragraphe.paragraph_format.space_before = Pt(2)
        texte = paragraphe.add_run(_valeur(valeur))
        texte.font.size = Pt(9)
        texte.bold = gras
        if couleur:
            texte.font.color.rgb = RGBColor.from_string(couleur)
        if isinstance(valeur, (int, float)):
            paragraphe.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    for cellule, colonne in zip(table.rows[0].cells, colonnes):
        ecrire(cellule, colonne, True, "FFFFFF")
        _fond(cellule, SARCELLE[1:])
    for i, ligne in enumerate(lignes):
        derniere = total and i == len(lignes) - 1
        for cellule, valeur in zip(table.add_row().cells, ligne):
            ecrire(cellule, valeur, derniere)
            if derniere:
                _fond(cellule, "E6F4F2")
    doc.add_paragraph()


def _numero_de_page(paragraphe):
    for genre, texte in (("begin", None), (None, "PAGE"), ("end", None)):
        run = paragraphe.add_run()
        if genre:
            element = OxmlElement("w:fldChar")
            element.set(qn("w:fldCharType"), genre)
        else:
            element = OxmlElement("w:instrText")
            element.text = texte
        run._r.append(element)


def generer(periode, auteur):
    doc = DocumentWord()
    page = doc.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = Cm(2.2)
    page.top_margin = page.bottom_margin = Cm(2)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(11)
    for niveau, taille in ((1, 18), (2, 13), (3, 11)):
        style = doc.styles[f"Heading {niveau}"]
        style.font.name, style.font.size = "Calibri", Pt(taille)
        style.font.color.rgb = RGBColor.from_string(SARCELLE[1:] if niveau < 3 else ENCRE[1:])

    doc.add_paragraph("Centres de Santé de l'INP-HB").runs[0].bold = True
    titre = doc.add_paragraph()
    run = titre.add_run(f"Rapport mensuel d'activité\n{periode.libelle.capitalize()}")
    run.bold, run.font.size = True, Pt(26)
    run.font.color.rgb = RGBColor.from_string(SARCELLE[1:])
    doc.add_paragraph(f"Périmètre : {periode.perimetre}")
    doc.add_paragraph(f"Édité le {timezone.localtime():%d/%m/%Y à %H:%M} par {auteur}")

    sections = [section(code, periode) for code in SECTIONS]
    doc.add_heading("L'essentiel du mois", 1)
    for s in sections:
        if s["interpretation"]:
            p = doc.add_paragraph(style="List Bullet")
            p.add_run(f"{s['titre']} : ").bold = True
            p.add_run(s["interpretation"][0])

    for numero, s in enumerate(sections, 1):
        titre = doc.add_heading(f"Étape {numero}. {s['titre']}", 1)
        titre.paragraph_format.page_break_before = True
        if s["code"] == "rapport":
            for t in s["tableaux"]:
                doc.add_heading(t["titre"], 2)
                _tableau(doc, t["colonnes"], t["lignes"], t["total"])
                p = doc.add_paragraph()
                p.add_run("Lecture : ").bold = True
                p.add_run(t["interpretation"])
            continue
        doc.add_heading("Chiffres clés", 2)
        _tableau(doc, ["Indicateur", "Valeur", "Évolution sur un mois"], [
            [i["libelle"], f"{_valeur(i['valeur'])} {i['unite']}".strip(),
             f"{i['evolution']:+d} %" if "evolution" in i else "-"]
            for i in s["indicateurs"]
        ])
        doc.add_heading("Interprétation", 2)
        for phrase in s["interpretation"]:
            doc.add_paragraph(phrase, style="List Bullet")
        doc.add_heading("Graphiques", 2)
        for g in s["graphiques"]:
            if any(d.get(c["cle"]) for d in g["donnees"] for c in g["series"]):
                legende = doc.add_heading(g["titre"] + (f" ({g['unite']})" if g["unite"] else ""), 3)
                legende.paragraph_format.keep_with_next = True
                doc.add_picture(_image(g), width=Cm(16))
        for t in s["tableaux"]:
            if t["lignes"]:
                doc.add_heading(t["titre"], 2)
                _tableau(doc, t["colonnes"], t["lignes"])

    pied = page.footer.paragraphs[0]
    pied.add_run(f"Centres de Santé INP-HB - {periode.libelle} - page ")
    _numero_de_page(pied)
    flux = io.BytesIO()
    doc.save(flux)
    return flux.getvalue()
