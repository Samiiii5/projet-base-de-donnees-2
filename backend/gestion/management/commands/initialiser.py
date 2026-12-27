"""Première installation réelle : centres, rôles, codes de service et compte administrateur."""
import getpass
import secrets

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from ... import journal
from ...initialisation import creer_centres_et_roles
from ...models import Role, Utilisateur
from ...permissions import ADMINISTRATION, SERVICES


class Command(BaseCommand):
    help = "Prépare une base vide pour une utilisation réelle (sans données de démonstration)."

    def add_arguments(self, parser):
        parser.add_argument("--identifiant", default="admin")
        parser.add_argument("--nom", default="Administrateur")

    @transaction.atomic
    def handle(self, *args, **options):
        if Role.objects.exists():
            raise CommandError("La base est déjà initialisée.")
        mot_de_passe = getpass.getpass("Mot de passe de l'administrateur (8 caractères minimum) : ")
        if len(mot_de_passe) < 8:
            raise CommandError("Mot de passe trop court.")
        codes = {code: secrets.token_hex(4) for code in SERVICES}
        _, roles = creer_centres_et_roles(codes)
        admin = Utilisateur.objects.create(
            nom_complet=options["nom"], identifiant_connexion=options["identifiant"].lower(),
            mot_de_passe_hash=make_password(mot_de_passe), role=roles[ADMINISTRATION],
        )
        journal.tracer(admin, journal.CREATION, admin, {"installation": True})
        self.stdout.write("Codes communs des services (affichés une seule fois, à transmettre aux responsables) :")
        for code, valeur in codes.items():
            self.stdout.write(f"  {SERVICES[code]:<16} {valeur}")
