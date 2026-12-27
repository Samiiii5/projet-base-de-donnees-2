from datetime import date, timedelta

from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.validators import UniqueValidator
from rest_framework.views import APIView

from .. import journal, referentiels, sauvegardes, services
from ..apps import sans_accent
from ..authentification import fermer_sessions, sessions_ouvertes
from ..erreurs import Conflit
from ..models import (
    CentreSante, ExamenComplementaire, JournalAudit, Medicament, Patient, PrestationFinanciere, ProtectionSociale,
    Role, Utilisateur, Visite,
)
from ..permissions import ADMINISTRATION, SERVICES
from ..serializers import (
    MedicamentSerializer, PatientAdministratif, PrestationSerializer, VisiteAdministration,
)
from .commun import entier, signalements_complets, valider


class VueAdmin(APIView):
    domaines = (ADMINISTRATION,)


# --- Comptes ----------------------------------------------------------------

class UtilisateurSerializer(serializers.ModelSerializer):
    service = serializers.SlugRelatedField(source="role", slug_field="libelle_role", queryset=Role.objects.all())
    id_centre = serializers.PrimaryKeyRelatedField(
        source="centre", queryset=CentreSante.objects.all(), allow_null=True, required=False
    )
    centre = serializers.CharField(source="centre.nom_centre", read_only=True, default=None)
    mot_de_passe = serializers.CharField(write_only=True, required=False, min_length=8, max_length=128)
    identifiant_connexion = serializers.RegexField(
        r"^[a-z0-9._-]{3,60}$",
        error_messages={"invalid": "3 caractères minimum : lettres sans accent, chiffres, point ou tiret."},
        validators=[UniqueValidator(Utilisateur.objects.all(), message="Cet identifiant est déjà utilisé.")],
    )

    class Meta:
        model = Utilisateur
        fields = [
            "id_utilisateur", "nom_complet", "identifiant_connexion", "service", "specialite", "id_centre", "centre",
            "statut_compte", "mot_de_passe",
        ]

    def to_internal_value(self, donnees):
        donnees = dict(donnees)
        if isinstance(donnees.get("identifiant_connexion"), str):
            donnees["identifiant_connexion"] = donnees["identifiant_connexion"].strip().lower()
        if donnees.get("mot_de_passe") == "":
            donnees.pop("mot_de_passe")
        return super().to_internal_value(donnees)

    def validate(self, donnees):
        mot_de_passe = donnees.pop("mot_de_passe", None)
        if mot_de_passe:
            donnees["mot_de_passe_hash"] = make_password(mot_de_passe)
        elif self.instance is None:
            raise serializers.ValidationError("Choisissez un mot de passe provisoire (8 caractères minimum).")
        if donnees.get("statut_compte") == Utilisateur.Statut.SUPPRIME:
            raise serializers.ValidationError("Utilisez le bouton Supprimer.")
        return donnees


class Utilisateurs(VueAdmin):
    def get(self, request):
        qs = Utilisateur.objects.exclude(statut_compte=Utilisateur.Statut.SUPPRIME).select_related("role", "centre")
        return Response(UtilisateurSerializer(qs, many=True).data)

    @transaction.atomic
    def post(self, request):
        agent = valider(UtilisateurSerializer, request).save()
        journal.tracer(request.user, journal.CREATION, agent, {
            "nom": agent.nom_complet, "service": agent.role.libelle_role,
        })
        return Response(UtilisateurSerializer(agent).data, status=201)


class UtilisateurDetail(VueAdmin):
    def _agent(self, pk):
        return get_object_or_404(
            Utilisateur.objects.select_for_update().exclude(statut_compte=Utilisateur.Statut.SUPPRIME), pk=pk
        )

    @transaction.atomic
    def patch(self, request, pk):
        agent = self._agent(pk)
        serializer = valider(UtilisateurSerializer, request, agent, partial=True)
        nouvelles = serializer.validated_data
        if agent.pk == request.user.pk and (
            nouvelles.get("statut_compte", "ACTIF") != "ACTIF" or nouvelles.get("role", agent.role) != agent.role
        ):
            raise Conflit("Vous ne pouvez pas retirer vos propres accès.")
        sensible = {"mot_de_passe_hash", "role", "statut_compte"}
        changements = journal.differences(agent, nouvelles, masquer=("mot_de_passe_hash",))
        if "mot_de_passe_hash" in changements:
            changements["mot_de_passe"] = changements.pop("mot_de_passe_hash")
        fermer = any(c in sensible and getattr(agent, c) != v for c, v in nouvelles.items())
        serializer.save()
        if changements:
            journal.tracer(request.user, journal.MODIFICATION, agent, changements)
        if fermer and agent.pk != request.user.pk:
            fermer_sessions(agent, request.user, "Compte modifié par l'administration")
        return Response(UtilisateurSerializer(agent).data)

    @transaction.atomic
    def delete(self, request, pk):
        """Le compte disparaît des écrans et ne peut plus se connecter. La ligne n'est
        effacée que si l'agent n'a rien signé : les actes passés gardent leur auteur."""
        agent = self._agent(pk)
        if agent.pk == request.user.pk:
            raise Conflit("Vous ne pouvez pas supprimer votre propre compte.")
        fermer_sessions(agent, request.user, "Compte supprimé")
        journal.tracer(request.user, journal.SUPPRESSION, agent, {
            "nom": agent.nom_complet, "identifiant": agent.identifiant_connexion,
        })
        signe = any(
            getattr(agent, lien).exists() for lien in ("journal", "visites_enregistrees", "consultations", "examens")
        )
        if signe:
            agent.statut_compte = Utilisateur.Statut.SUPPRIME
            agent.identifiant_connexion = f"supprime-{agent.pk}"  # l'identifiant redevient disponible
            agent.save()
        else:
            agent.delete()
        return Response(status=204)


class CodeService(VueAdmin):
    """Change le code d'accès commun d'un service. Le code n'est jamais relu."""

    @transaction.atomic
    def post(self, request, code):
        role = get_object_or_404(Role.objects.select_for_update(), libelle_role=code)
        nouveau = str(request.data.get("code_service") or "")
        if len(nouveau) < 6:
            raise ValidationError("Le code du service doit compter au moins 6 caractères.")
        role.permissions = {**role.permissions, "code_service_hash": make_password(nouveau)}
        role.save()
        journal.tracer(request.user, journal.MODIFICATION, role, {"code_service": "modifié"})
        return Response(status=204)


# --- Doublons et corrections ------------------------------------------------

class Doublons(VueAdmin):
    def get(self, request):
        groupes = {}
        # Même matricule, ou même identité (accents et ordre des prénoms ignorés).
        for p in Patient.objects.annotate(nb_visites=Count("visites")).order_by("pk"):
            identite = " ".join(sorted(sans_accent(f"{p.nom} {p.prenoms}").replace("-", " ").split()))
            cles = [f"i:{identite}"]
            if p.matricule_ou_carte_etudiant:
                cles.append(f"m:{sans_accent(p.matricule_ou_carte_etudiant)}")
            for cle in cles:
                groupes.setdefault(cle, []).append(p)
        vus, resultat = set(), []
        for cle, patients in groupes.items():
            ids = tuple(p.pk for p in patients)
            if len(ids) > 1 and ids not in vus:
                vus.add(ids)
                resultat.append({
                    "raison": "Même matricule" if cle.startswith("m:") else "Même nom et mêmes prénoms",
                    "patients": [{**PatientAdministratif(p).data, "nb_visites": p.nb_visites} for p in patients],
                })
        return Response(resultat)


class Fusion(VueAdmin):
    def post(self, request):
        patient = services.fusionner(
            entier(request.data.get("id_conserve"), 0, 0), entier(request.data.get("id_doublon"), 0, 0), request.user
        )
        return Response(PatientAdministratif(patient).data)


class RecherchePatients(VueAdmin):
    def get(self, request):
        return Response(PatientAdministratif(
            services.rechercher_patients(request.query_params.get("q", "")), many=True
        ).data)


class DossierAdministratif(VueAdmin):
    """Correction après signalement : identité, visites et montants, jamais le médical
    (l'administration interpelle alors l'auteur, qui corrige lui-même)."""

    def get(self, request, pk):
        patient = get_object_or_404(Patient, pk=pk)
        visites = patient.visites.select_related("centre").prefetch_related("prestations")[:30]
        return Response({
            "patient": PatientAdministratif(patient).data,
            "visites": [{
                **VisiteAdministration(v).data, "prestations": PrestationSerializer(v.prestations.all(), many=True).data,
            } for v in visites],
        })

    @transaction.atomic
    def patch(self, request, pk):
        patient = get_object_or_404(Patient.objects.select_for_update(), pk=pk)
        serializer = valider(PatientAdministratif, request, patient, partial=True)
        changements = journal.differences(patient, serializer.validated_data)
        serializer.save()
        if changements:
            journal.tracer(request.user, journal.MODIFICATION, patient, {**changements, "correction": True})
        return Response(serializer.data)


class CorrigerVisite(VueAdmin):
    @transaction.atomic
    def patch(self, request, pk):
        visite = get_object_or_404(Visite.objects.select_for_update(), pk=pk)
        if request.data.get("annuler") is True:
            actes = visite.examens.exists() or visite.prestations.exists() or hasattr(visite, "consultation")
            if actes:
                raise Conflit("Des actes sont déjà rattachés à cette visite : elle ne peut plus être annulée.")
            visite.statut_visite = Visite.Statut.ANNULEE
            visite.save(update_fields=["statut_visite"])
            journal.tracer(request.user, journal.MODIFICATION, visite, {"visite": "annulée", "correction": True})
            return Response(VisiteAdministration(visite).data)
        serializer = valider(VisiteAdministration, request, visite, partial=True)
        changements = journal.differences(visite, serializer.validated_data)
        if "service_orientation" in changements and visite.statut_visite != Visite.Statut.EN_ATTENTE:
            raise Conflit("Le patient est déjà pris en charge : le service ne peut plus être changé.")
        serializer.save()
        if changements:
            journal.tracer(request.user, journal.MODIFICATION, visite, {**changements, "correction": True})
        return Response(serializer.data)


class CorrectionPrestation(serializers.ModelSerializer):
    class Meta:
        model = PrestationFinanciere
        fields = ["nature_prestation", "cout_unitaire", "mode_prise_en_charge", "montant_recu"]


class CorrigerPrestation(VueAdmin):
    @transaction.atomic
    def patch(self, request, pk):
        prestation = get_object_or_404(PrestationFinanciere.objects.select_for_update(), pk=pk)
        serializer = valider(CorrectionPrestation, request, prestation, partial=True)
        nouvelles = dict(serializer.validated_data)
        cout = nouvelles.get("cout_unitaire", prestation.cout_unitaire)
        mode = nouvelles.get("mode_prise_en_charge", prestation.mode_prise_en_charge)
        if (cout, mode) != (prestation.cout_unitaire, prestation.mode_prise_en_charge):
            nouvelles["part_structure"] = services.part_prise_en_charge(cout, mode)
        part = nouvelles.get("part_structure", prestation.part_structure)
        if nouvelles.get("montant_recu", prestation.montant_recu) + part > cout:
            raise ValidationError(f"Le montant reçu ne peut pas dépasser {cout - part} F pour cette couverture.")
        if prestation.date_facturation is None and nouvelles.get("montant_recu"):
            raise Conflit("Cette prestation n'est pas encore encaissée : c'est à la caisse de le faire.")
        changements = journal.differences(prestation, nouvelles)
        for champ, valeur in nouvelles.items():
            setattr(prestation, champ, valeur)
        prestation.save()
        if changements:
            journal.tracer(request.user, journal.MODIFICATION, prestation, {**changements, "correction": True})
        return Response(PrestationSerializer(prestation).data)


# --- Signalements -----------------------------------------------------------

class CentreSignalements(VueAdmin):
    def get(self, request):
        lignes = JournalAudit.objects.filter(operation=journal.SIGNALEMENT).select_related("utilisateur")[:200]
        return Response(signalements_complets(lignes))


class SuiviSignalement(VueAdmin):
    def post(self, request, pk):
        ligne = get_object_or_404(JournalAudit, pk=pk, operation=journal.SIGNALEMENT)
        action = request.data.get("action")
        message = str(request.data.get("message") or "").strip()[:1000]
        if action not in ("INTERPELLATION", "RESOLU", "REJETE"):
            raise ValidationError("Action inconnue.")
        if action != "RESOLU" and not message:
            raise ValidationError("Écrivez un message.")
        details = {"action": action, "message": message}
        if action == "INTERPELLATION":
            destinataire = get_object_or_404(
                Utilisateur, pk=entier(request.data.get("id_destinataire"), ligne.utilisateur_id),
                statut_compte=Utilisateur.Statut.ACTIF,
            )
            details.update(destinataire=destinataire.pk, destinataire_nom=destinataire.nom_complet)
        journal.tracer(request.user, journal.SUIVI_SIGNALEMENT, f"SIGNALEMENT:{pk}", details)
        return Response(signalements_complets([ligne])[0])


# --- Journal, sessions, sauvegardes -----------------------------------------

class Journal(VueAdmin):
    TAILLE = 40

    def get(self, request):
        q = request.query_params
        qs = JournalAudit.objects.select_related("utilisateur__role")
        if q.get("operation"):
            qs = qs.filter(operation=q["operation"])
        if q.get("utilisateur"):
            qs = qs.filter(utilisateur=entier(q["utilisateur"], 0, 0))
        if q.get("q"):
            qs = qs.filter(Q(objet_cible__icontains=q["q"]) | Q(utilisateur__nom_complet__icontains=q["q"]))
        for champ, borne in (("du", "gte"), ("au", "lt")):
            try:
                jour = date.fromisoformat(q.get(champ, ""))
            except ValueError:
                continue
            debut, _ = services.bornes_du_jour(jour if borne == "gte" else jour + timedelta(days=1))
            qs = qs.filter(**{f"date_heure__{borne}": debut})
        total, page = qs.count(), entier(q.get("page"))
        lignes = qs[(page - 1) * self.TAILLE:page * self.TAILLE]
        return Response({
            "total": total, "page": page, "pages": max(1, -(-total // self.TAILLE)),
            "operations": [{"valeur": v, "libelle": l} for v, l in journal.LIBELLES.items()],
            "lignes": [{
                "id": l.pk, "date": l.date_heure, "operation": l.operation,
                "operation_libelle": journal.LIBELLES.get(l.operation, l.operation), "objet": l.objet_cible,
                "details": {} if l.operation == journal.REFERENTIEL else l.details,
                "agent": l.utilisateur.nom_complet if l.utilisateur else "Inconnu",
                "service": SERVICES.get(l.utilisateur.role.libelle_role, "") if l.utilisateur else "",
            } for l in lignes],
        })


class Sessions(VueAdmin):
    def get(self, request):
        return Response([{
            "id": l.pk, "agent": l.utilisateur.nom_complet, "service": SERVICES[l.utilisateur.role.libelle_role],
            "centre": l.details.get("centre"), "ouverte_le": l.date_heure,
            "remplacement": l.details.get("remplacement", False), "actuelle": l.pk == request.auth.ligne.pk,
        } for l in sessions_ouvertes()])


class FermerSession(VueAdmin):
    def delete(self, request, pk):
        ligne = get_object_or_404(sessions_ouvertes(), pk=pk)
        journal.tracer(request.user, journal.SESSION_FERMEE, ligne.objet_cible, {"motif": "Fermée par l'administration"})
        return Response(status=204)


class Sauvegardes(VueAdmin):
    def get(self, request):
        return Response(sauvegardes.lister())

    def post(self, request):
        nom = sauvegardes.creer()
        journal.tracer(request.user, journal.SAUVEGARDE, f"SAUVEGARDE:{nom}")
        return Response(sauvegardes.lister(), status=201)


# --- Référentiels -----------------------------------------------------------

class CentreSerializer(serializers.ModelSerializer):
    class Meta:
        model = CentreSante
        fields = ["id_centre", "nom_centre", "adresse"]


TABLES = {"centres": (CentreSante, CentreSerializer), "medicaments": (Medicament, MedicamentSerializer)}


def table(nom):
    if nom not in TABLES:
        raise ValidationError("Référentiel inconnu.")
    return TABLES[nom]


class ReferentielTable(VueAdmin):
    def get(self, request, nom):
        modele, classe = table(nom)
        return Response(classe(modele.objects.all(), many=True).data)

    @transaction.atomic
    def post(self, request, nom):
        objet = valider(table(nom)[1], request).save()
        journal.tracer(request.user, journal.CREATION, objet, {"libelle": str(objet)})
        return Response(table(nom)[1](objet).data, status=201)


class ReferentielLigne(VueAdmin):
    @transaction.atomic
    def patch(self, request, nom, pk):
        modele, classe = table(nom)
        objet = get_object_or_404(modele, pk=pk)
        serializer = valider(classe, request, objet, partial=True)
        changements = journal.differences(objet, serializer.validated_data)
        serializer.save()
        journal.tracer(request.user, journal.MODIFICATION, objet, changements)
        return Response(serializer.data)

    @transaction.atomic
    def delete(self, request, nom, pk):
        objet = get_object_or_404(table(nom)[0], pk=pk)
        journal.tracer(request.user, journal.SUPPRESSION, objet, {"libelle": str(objet)})
        objet.delete()
        return Response(status=204)


NATURES = [v for v, _ in PrestationFinanciere.NATURES]


class SaisieTarifs(serializers.Serializer):
    natures = serializers.DictField(child=serializers.IntegerField(min_value=0, max_value=10_000_000))
    controle = serializers.IntegerField(min_value=0, max_value=10_000_000)
    valeur_b = serializers.IntegerField(min_value=0, max_value=100_000)
    couverture = serializers.DictField(child=serializers.IntegerField(min_value=0, max_value=100))

    def validate(self, donnees):
        if set(donnees["natures"]) != set(NATURES) or set(donnees["couverture"]) != set(ProtectionSociale.values):
            raise serializers.ValidationError("La grille de tarifs est incomplète.")
        return donnees


class SaisieTypeExamen(serializers.Serializer):
    specialite = serializers.ChoiceField(choices=ExamenComplementaire.SPECIALITES)
    type = serializers.CharField(max_length=120)
    cotation_b = serializers.IntegerField(min_value=0, max_value=1000)


class Tarifs(VueAdmin):
    def get(self, request):
        return Response(referentiels.lire("TARIFS"))

    def put(self, request):
        referentiels.ecrire("TARIFS", valider(SaisieTarifs, request).validated_data, request.user)
        return Response(referentiels.lire("TARIFS"))


class TypesExamens(VueAdmin):
    def get(self, request):
        return Response(referentiels.lire("TYPES_EXAMENS"))

    def put(self, request):
        donnees = valider(SaisieTypeExamen, request, many=True, allow_empty=False).validated_data
        referentiels.ecrire("TYPES_EXAMENS", [dict(d) for d in donnees], request.user)
        return Response(referentiels.lire("TYPES_EXAMENS"))
