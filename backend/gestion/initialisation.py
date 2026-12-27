"""Rôles et centres : communs à l'installation réelle et au jeu de démonstration."""
from django.contrib.auth.hashers import make_password

from .models import CentreSante, Role
from .permissions import SERVICES

CENTRES = [
    ("INP-HB Centre", "Campus INP-HB Centre, Yamoussoukro"),
    ("INP-HB Nord", "Campus INP-HB Nord, Yamoussoukro"),
]


def creer_centres_et_roles(codes_service):
    centres = [CentreSante.objects.get_or_create(nom_centre=n, defaults={"adresse": a})[0] for n, a in CENTRES]
    roles = {}
    for code in SERVICES:
        roles[code], cree = Role.objects.get_or_create(libelle_role=code)
        if cree:
            roles[code].permissions = {
                "domaines": [code], "code_service_hash": make_password(codes_service[code]),
            }
            roles[code].save()
    return centres, roles
