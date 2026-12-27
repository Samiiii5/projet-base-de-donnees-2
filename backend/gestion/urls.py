from django.urls import path

from .vues import accueil, administration as adm, caisse, commun, direction, laboratoire, medecin, pharmacie, session

urlpatterns = [
    # Session
    path("session/options/", session.Options.as_view()),
    path("session/connexion/", session.Connexion.as_view()),
    path("session/demo/", session.ConnexionDemo.as_view()),
    path("session/relais/", session.Relais.as_view()),
    path("session/moi/", session.Moi.as_view()),
    path("session/deconnexion/", session.Deconnexion.as_view()),
    # Partagé
    path("listes/", commun.Listes.as_view()),
    path("avis/", commun.DeposerAvis.as_view()),
    path("signalements/", commun.Signalements.as_view()),
    path("signalements/<int:pk>/reponse/", commun.ReponseSignalement.as_view()),
    path("documents/", commun.Documents.as_view()),
    path("documents/<int:pk>/", commun.DocumentDetail.as_view()),
    path("examens/<int:pk>/piece-jointe/", laboratoire.PieceJointe.as_view()),
    # Accueil
    path("accueil/patients/", accueil.Patients.as_view()),
    path("accueil/patients/<int:pk>/", accueil.PatientDetail.as_view()),
    path("accueil/patients/<int:pk>/visites/", accueil.NouvelleVisite.as_view()),
    path("accueil/file/", accueil.FileDuJour.as_view()),
    path("accueil/visites/<int:pk>/", accueil.VisiteDetail.as_view()),
    # Corps médical
    path("medecin/file/", medecin.File.as_view()),
    path("medecin/patients/", medecin.RecherchePatients.as_view()),
    path("medecin/patients/<int:pk>/", medecin.DossierPatient.as_view()),
    path("medecin/visites/<int:pk>/", medecin.Dossier.as_view()),
    path("medecin/visites/<int:pk>/consultation/", medecin.SaisieConsultation.as_view()),
    path("medecin/visites/<int:pk>/examens/", medecin.DemanderExamens.as_view()),
    path("medecin/examens/<int:pk>/", medecin.AnnulerExamen.as_view()),
    # Laboratoire
    path("laboratoire/file/", laboratoire.File.as_view()),
    path("laboratoire/visites/<int:pk>/examens/", laboratoire.AjouterExamens.as_view()),
    path("laboratoire/examens/<int:pk>/resultat/", laboratoire.Resultat.as_view()),
    path("laboratoire/historique/", laboratoire.Historique.as_view()),
    path("laboratoire/suivi/", laboratoire.Suivi.as_view()),
    # Pharmacie
    path("pharmacie/file/", pharmacie.File.as_view()),
    path("pharmacie/ordonnances/<int:pk>/delivrer/", pharmacie.Delivrer.as_view()),
    path("pharmacie/historique/", pharmacie.Historique.as_view()),
    path("pharmacie/plus-delivres/", pharmacie.PlusDelivres.as_view()),
    # Caisse
    path("caisse/file/", caisse.File.as_view()),
    path("caisse/visites/", caisse.VisitesDuJour.as_view()),
    path("caisse/restes/", caisse.RestesAPayer.as_view()),
    path("caisse/visites/<int:pk>/prestations/", caisse.Prestations.as_view()),
    path("caisse/visites/<int:pk>/encaisser/", caisse.Encaisser.as_view()),
    path("caisse/prestations/<int:pk>/", caisse.RetirerPrestation.as_view()),
    path("caisse/recettes/", caisse.Recettes.as_view()),
    # Direction
    path("direction/statistiques/<str:code>/", direction.Statistiques.as_view()),
    path("direction/parcours/", direction.Parcours.as_view()),
    path("direction/rapport/", direction.RapportWord.as_view()),
    # Administration
    path("administration/utilisateurs/", adm.Utilisateurs.as_view()),
    path("administration/utilisateurs/<int:pk>/", adm.UtilisateurDetail.as_view()),
    path("administration/services/<str:code>/code/", adm.CodeService.as_view()),
    path("administration/doublons/", adm.Doublons.as_view()),
    path("administration/fusion/", adm.Fusion.as_view()),
    path("administration/patients/", adm.RecherchePatients.as_view()),
    path("administration/patients/<int:pk>/", adm.DossierAdministratif.as_view()),
    path("administration/visites/<int:pk>/", adm.CorrigerVisite.as_view()),
    path("administration/prestations/<int:pk>/", adm.CorrigerPrestation.as_view()),
    path("administration/signalements/", adm.CentreSignalements.as_view()),
    path("administration/signalements/<int:pk>/", adm.SuiviSignalement.as_view()),
    path("administration/journal/", adm.Journal.as_view()),
    path("administration/sessions/", adm.Sessions.as_view()),
    path("administration/sessions/<int:pk>/", adm.FermerSession.as_view()),
    path("administration/sauvegardes/", adm.Sauvegardes.as_view()),
    path("administration/tarifs/", adm.Tarifs.as_view()),
    path("administration/types-examens/", adm.TypesExamens.as_view()),
    path("administration/referentiels/<str:nom>/", adm.ReferentielTable.as_view()),
    path("administration/referentiels/<str:nom>/<int:pk>/", adm.ReferentielLigne.as_view()),
]
