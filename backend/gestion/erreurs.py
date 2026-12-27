"""Réponses d'erreur en français courant, toujours sous la forme {"message": ...}."""
from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response


class Conflit(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Cette action n'est plus possible : le dossier a changé entre-temps."


class TropDeTentatives(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = "Trop de tentatives. Patientez dix minutes avant de réessayer."


def _premier_message(detail):
    if isinstance(detail, dict):
        for cle, valeur in detail.items():
            message = _premier_message(valeur)
            if message:
                if cle in ("non_field_errors", "detail", "message") or isinstance(valeur, dict):
                    return message
                return f"{str(cle).replace('_', ' ').capitalize()} : {message}"
        return ""
    if isinstance(detail, (list, tuple)):
        return next((m for m in map(_premier_message, detail) if m), "")
    return str(detail)


def gestionnaire(exc, context):
    from rest_framework.views import exception_handler  # import tardif : évite un cycle avec DRF

    if isinstance(exc, ProtectedError):
        return Response({"message": "Suppression impossible : cet élément est encore utilisé."}, status=409)
    reponse = exception_handler(exc, context)
    if reponse is not None:
        champs = reponse.data if isinstance(exc, ValidationError) and isinstance(reponse.data, dict) else {}
        reponse.data = {"message": _premier_message(reponse.data), "champs": champs}
    return reponse
