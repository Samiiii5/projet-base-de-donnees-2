"""Cloisonnement côté serveur : une vue sans domaine déclaré reste fermée à tous."""
from rest_framework.permissions import BasePermission

ACCUEIL = "ACCUEIL"
MEDECIN = "MEDECIN"
LABORATOIRE = "LABORATOIRE"
PHARMACIE = "PHARMACIE"
CAISSE = "CAISSE"
DIRECTION = "DIRECTION"
ADMINISTRATION = "ADMINISTRATION"

SERVICES = {
    ACCUEIL: "Accueil",
    MEDECIN: "Médecin",
    LABORATOIRE: "Laboratoire",
    PHARMACIE: "Pharmacie",
    CAISSE: "Caisse",
    DIRECTION: "Direction",
    ADMINISTRATION: "Administration",
}
TOUS = tuple(SERVICES)
MULTI_CENTRES = (DIRECTION, ADMINISTRATION)


class DomaineRequis(BasePermission):
    message = "Votre service n'a pas accès à ces informations."

    def has_permission(self, request, view):
        if request.user is None:
            return False
        ouverts = set(request.user.role.permissions.get("domaines", []))
        return bool(ouverts & set(getattr(view, "domaines", ())))
