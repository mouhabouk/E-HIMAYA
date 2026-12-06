// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for French (`fr`).
class AppLocalizationsFr extends AppLocalizations {
  AppLocalizationsFr([String locale = 'fr']) : super(locale);

  @override
  String get appTitle => 'e-Himaya';

  @override
  String get actionContinue => 'Continuer';

  @override
  String get actionCancel => 'Annuler';

  @override
  String get actionSave => 'Enregistrer';

  @override
  String get actionLater => 'Plus tard';

  @override
  String get actionRetry => 'Réessayer';

  @override
  String get copied => 'Code de suivi copié.';

  @override
  String get copyTrackingCode => 'Copier le code de suivi';

  @override
  String callNumber(String number) {
    return 'Appeler le $number';
  }

  @override
  String get charterTitle => 'Conditions d\'utilisation';

  @override
  String charterVersionLabel(String version) {
    return 'Version $version';
  }

  @override
  String get charterIntro =>
      'e-Himaya est la plateforme nationale de signalement des urgences à la Protection civile. Avant de l’utiliser, lisez comment vos données sont traitées et quelles sont vos obligations.';

  @override
  String get charterCheckbox =>
      'J\'ai lu les conditions d\'utilisation et je les accepte ; je sais qu\'une fausse alerte volontaire engage ma responsabilité.';

  @override
  String charterAcceptedOn(String date) {
    return 'Acceptée le $date';
  }

  @override
  String get roleTitle => 'Qui êtes-vous ?';

  @override
  String get roleCitizen => 'Citoyen';

  @override
  String get roleCitizenDesc =>
      'Signaler une urgence, envoyer un SOS et suivre vos signalements.';

  @override
  String get roleInstitution => 'Institution';

  @override
  String get roleInstitutionDesc =>
      'Institution publique ou privée disposant d’un compte enregistré.';

  @override
  String get institutionTitle => 'Institutions';

  @override
  String get institutionBody =>
      'Inscrivez votre établissement depuis le téléphone : votre numéro et un code SMS, puis votre e-mail professionnel et un code reçu, puis la fiche avec le matricule fiscal ou le numéro RNE. Le compte reste « en attente de vérification » jusqu\'à sa confirmation par l\'administration.';

  @override
  String get institutionLogin => 'Mon établissement a un compte : se connecter';

  @override
  String get citizenModeTitle => 'Comment souhaitez-vous signaler ?';

  @override
  String get citizenAnonymous => 'Continuer sans compte';

  @override
  String get citizenAnonymousDesc =>
      'Le plus rapide. Aucune information personnelle n’est demandée.';

  @override
  String get citizenRegister => 'Créer un compte';

  @override
  String get citizenRegisterDesc =>
      'Suivez vos signalements sur tout appareil ; vos signalements sont mieux qualifiés.';

  @override
  String get citizenLogin => 'J’ai déjà un compte';

  @override
  String get citizenLoginDesc => 'Connectez-vous avec votre compte e-Himaya.';

  @override
  String get changeRole => 'Changer de profil';

  @override
  String get loginCancelled => 'Connexion annulée.';

  @override
  String get loginFailed =>
      'Échec de la connexion. Vérifiez votre connexion et réessayez.';

  @override
  String get profileTitle => 'Compléter votre profil';

  @override
  String get profileIntro =>
      'Ces informations serviront à vérifier vos signalements. Vous pouvez les compléter plus tard depuis les paramètres.';

  @override
  String get profileFirstName => 'Prénom';

  @override
  String get profileLastName => 'Nom';

  @override
  String get profileCin => 'Numéro de CIN';

  @override
  String get profileCinHint => '8 chiffres';

  @override
  String profileCinStored(String last4) {
    return 'La CIN enregistrée se termine par $last4 ; ressaisissez-la pour enregistrer.';
  }

  @override
  String get profilePhone => 'Numéro de téléphone';

  @override
  String get profileGouvernorat => 'Gouvernorat';

  @override
  String get profileDelegation => 'Délégation';

  @override
  String get profileAddress => 'Adresse (facultatif)';

  @override
  String get profileSaved => 'Profil enregistré.';

  @override
  String get validationRequired => 'Obligatoire.';

  @override
  String get validationCin => 'La CIN comporte exactement 8 chiffres.';

  @override
  String get validationPhone => 'Saisissez les 8 chiffres après +216.';

  @override
  String get geoLoadFailed => 'Impossible de charger la liste.';

  @override
  String get navHome => 'Accueil';

  @override
  String get navReports => 'Mes signalements';

  @override
  String get navSettings => 'Paramètres';

  @override
  String get homeTagline => 'En cas d’urgence, chaque seconde compte.';

  @override
  String get homeNewReport => 'Nouveau signalement';

  @override
  String get homeNewReportDesc =>
      'Incendie, inondation, accident… avec photos, vidéo ou voix.';

  @override
  String get homeEmergencyDesc =>
      'Appeler directement le 198, 190, 197 ou 193, même hors ligne.';

  @override
  String get homeTrackDesc => 'Suivre un signalement avec son code.';

  @override
  String pendingSyncBanner(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count signalements en attente d’envoi',
      one: '1 signalement en attente d’envoi',
    );
    return '$_temp0';
  }

  @override
  String get sosButtonLabel => 'SOS';

  @override
  String get sosHint =>
      'Touchez deux fois ou maintenez pour envoyer votre position.';

  @override
  String get sosArmed => 'Touchez encore pour envoyer le SOS.';

  @override
  String get sosSending => 'Envoi du SOS…';

  @override
  String get sosConfirmTitle => 'Envoyer un SOS ?';

  @override
  String get sosConfirmBody =>
      'Votre position actuelle sera envoyée à la Protection civile.';

  @override
  String get sosConfirmAction => 'Envoyer le SOS';

  @override
  String get sosNoLocation =>
      'Votre position n’est pas disponible. Activez la localisation ou appelez la Protection civile.';

  @override
  String get sosQueuedTitle => 'SOS enregistré';

  @override
  String get anonBlockedBody =>
      'Le signalement sans compte est suspendu sur cet appareil. Créez un compte pour continuer à signaler.';

  @override
  String get emergencyTitle => 'Numéros d’urgence';

  @override
  String get emergencyIntro =>
      'Les appels passent directement par votre carte SIM, même sans internet.';

  @override
  String get emergencyCivilProtection => 'Protection civile';

  @override
  String get emergencySamu => 'SAMU (aide médicale urgente)';

  @override
  String get emergencyPolice => 'Police secours';

  @override
  String get emergencyNationalGuard => 'Garde nationale';

  @override
  String emergencyCallSemantics(String name, String number) {
    return 'Appeler $name, $number';
  }

  @override
  String get dialFailed => 'Cet appareil ne peut pas passer d’appels.';

  @override
  String get categorySos => 'SOS';

  @override
  String get categoryFire => 'Incendie';

  @override
  String get categoryFlood => 'Inondation';

  @override
  String get categoryTrafficAccident => 'Accident de la route';

  @override
  String get categoryDrowning => 'Noyade';

  @override
  String get categoryLandslide => 'Glissement de terrain';

  @override
  String get categoryEarthquake => 'Séisme';

  @override
  String get categoryChemicalLeak => 'Fuite chimique';

  @override
  String get categoryMedical => 'Urgence médicale';

  @override
  String get categoryOther => 'Autre';

  @override
  String get statusReceived => 'Reçu';

  @override
  String get statusInProgress => 'En cours de traitement';

  @override
  String get statusIntervened => 'Intervention effectuée';

  @override
  String get statusOngoing => 'Intervention en cours';

  @override
  String get statusClosed => 'Intervention clôturée';

  @override
  String get statusRejected => 'Rejeté';

  @override
  String get statusUnknown => 'Statut inconnu';

  @override
  String get newReportTitle => 'Nouveau signalement';

  @override
  String get chooseCategory => 'Que se passe-t-il ?';

  @override
  String get reportLocation => 'Localisation';

  @override
  String get locationLocating => 'Localisation en cours…';

  @override
  String locationAccuracy(int meters) {
    return 'Position trouvée, précision ±$meters m';
  }

  @override
  String get locationManual => 'Position placée sur la carte';

  @override
  String get locationAdjustHint =>
      'Déplacez la carte pour placer l’épingle sur l’incident.';

  @override
  String get locationUnavailable =>
      'Pas encore de position GPS. Placez l’épingle sur la carte ou réessayez.';

  @override
  String get locationPermissionDenied =>
      'La localisation est désactivée ou refusée. Placez l’épingle sur la carte.';

  @override
  String get locationOutsideTunisia =>
      'La position doit se trouver en Tunisie.';

  @override
  String get locationRefresh => 'Utiliser ma position';

  @override
  String get mapPinSemantics => 'Épingle de la position du signalement';

  @override
  String get reportDescription => 'Description (facultatif)';

  @override
  String get reportDescriptionHint => 'Que voyez-vous ? Y a-t-il des blessés ?';

  @override
  String get reportAttachments => 'Photos, vidéos et message vocal';

  @override
  String get attachTakePhoto => 'Prendre une photo';

  @override
  String get attachPickPhoto => 'Galerie photos';

  @override
  String get attachRecordVideo => 'Filmer une vidéo';

  @override
  String get attachPickVideo => 'Choisir une vidéo';

  @override
  String attachmentPhoto(int n) {
    return 'Photo $n';
  }

  @override
  String attachmentVideo(int n) {
    return 'Vidéo $n';
  }

  @override
  String attachmentTooLarge(int maxMb) {
    return 'Ce fichier est trop volumineux (maximum $maxMb Mo).';
  }

  @override
  String get attachmentUnsupported => 'Ce format de fichier n’est pas accepté.';

  @override
  String attachmentLimit(int max) {
    return 'Au maximum $max fichiers par signalement.';
  }

  @override
  String get removeAttachment => 'Retirer la pièce jointe';

  @override
  String get pickerFailed =>
      'Impossible d’ouvrir l’appareil photo ou la galerie.';

  @override
  String get audioTitle => 'Message vocal';

  @override
  String get audioMaxDuration => '5 minutes max.';

  @override
  String get audioRecord => 'Enregistrer';

  @override
  String get audioStop => 'Arrêter';

  @override
  String get audioPlay => 'Écouter l’enregistrement';

  @override
  String get audioPause => 'Pause';

  @override
  String get audioReRecord => 'Réenregistrer';

  @override
  String get audioDelete => 'Supprimer l’enregistrement';

  @override
  String audioRecording(String duration) {
    return 'Enregistrement… $duration';
  }

  @override
  String get audioPermissionDenied => 'L’accès au microphone a été refusé.';

  @override
  String get audioFailed => 'L’enregistrement n’a pas pu démarrer.';

  @override
  String get reportSubmit => 'Envoyer le signalement';

  @override
  String get reportNeedsLocation =>
      'Attendez votre position ou placez l’épingle sur la carte.';

  @override
  String get reportOfflineNote =>
      'Sans réseau, le signalement est enregistré chiffré sur le téléphone et envoyé automatiquement plus tard.';

  @override
  String get reportSaveFailed =>
      'Le signalement n’a pas pu être enregistré. Réessayez.';

  @override
  String get reportQueuedTitle => 'Signalement enregistré';

  @override
  String get reportTempCodeLabel => 'Code provisoire';

  @override
  String get reportQueuedBody =>
      'Conservez ce code. Il sera remplacé par le code de suivi définitif dès que la Protection civile aura reçu votre signalement.';

  @override
  String get reportReceivedBody =>
      'Votre signalement a été reçu par la Protection civile. Utilisez ce code pour le suivre.';

  @override
  String get reportBackHome => 'Retour à l’accueil';

  @override
  String get temporaryCodeNote => 'Code provisoire, en attente d’envoi';

  @override
  String get myReportsTitle => 'Mes signalements';

  @override
  String get myReportsEmpty => 'Aucun signalement pour le moment.';

  @override
  String get myReportsOffline => 'Actualisation impossible depuis le serveur.';

  @override
  String get reportPendingSync => 'En attente d’envoi';

  @override
  String get reportConflict => 'Version du serveur conservée';

  @override
  String get reportFailed => 'Non accepté';

  @override
  String get reportBlocked => 'Compte requis';

  @override
  String reportUploadingMedia(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count pièces jointes en cours d’envoi',
      one: '1 pièce jointe en cours d’envoi',
    );
    return '$_temp0';
  }

  @override
  String reportMediaRejected(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count pièces jointes refusées',
      one: '1 pièce jointe refusée',
    );
    return '$_temp0';
  }

  @override
  String get trackTitle => 'Suivre un signalement';

  @override
  String get trackingCodeLabel => 'Code de suivi';

  @override
  String get trackHint => 'EH-26-61-0004821';

  @override
  String get trackAction => 'Suivre';

  @override
  String get trackInvalid => 'Saisissez un code comme EH-26-61-0004821.';

  @override
  String get trackHistory => 'Historique';

  @override
  String receivedAt(String date) {
    return 'Reçu le $date';
  }

  @override
  String get settingsTitle => 'Paramètres';

  @override
  String get settingsLanguage => 'Langue';

  @override
  String get languageArabic => 'العربية';

  @override
  String get languageFrench => 'Français';

  @override
  String get languageEnglish => 'English';

  @override
  String get settingsTheme => 'Apparence';

  @override
  String get themeSystem => 'Comme le téléphone';

  @override
  String get themeLight => 'Clair';

  @override
  String get themeDark => 'Sombre';

  @override
  String get settingsIdentity => 'Identité';

  @override
  String get identityAnonymous => 'Sans compte (cet appareil)';

  @override
  String get identityRegistered => 'Connecté';

  @override
  String identityRegisteredAs(String name) {
    return 'Connecté en tant que $name';
  }

  @override
  String get identityNone => 'Non connecté';

  @override
  String get settingsRegister => 'Créer un compte';

  @override
  String get settingsProfile => 'Mon profil';

  @override
  String get settingsLogout => 'Se déconnecter';

  @override
  String get logoutConfirmTitle => 'Se déconnecter ?';

  @override
  String get logoutConfirmBody =>
      'Les signalements en attente restent sur ce téléphone et seront envoyés après une nouvelle connexion ou si vous continuez sans compte.';

  @override
  String get settingsCharter => 'Conditions d\'utilisation';

  @override
  String get errorAuthenticationRequired =>
      'Votre session a expiré. Veuillez vous reconnecter.';

  @override
  String get errorInvalidDeviceKey =>
      'Cet appareil n’a pas pu être identifié. Redémarrez l’application.';

  @override
  String get errorAnonBlocked =>
      'Le signalement sans compte est suspendu sur cet appareil. Veuillez créer un compte.';

  @override
  String get errorAccountSuspended => 'Votre compte est suspendu.';

  @override
  String get errorConsentRequired =>
      'Veuillez accepter les conditions d\'utilisation avant de signaler.';

  @override
  String get errorRateLimited => 'Trop de requêtes. Patientez un instant.';

  @override
  String get errorUnknownCharterVersion =>
      'Les conditions d\'utilisation ont changé. Merci de les relire.';

  @override
  String get errorClientUuidConflict =>
      'Ce signalement est en conflit avec un autre sur le serveur.';

  @override
  String get errorNotFound => 'Introuvable. Vérifiez le code.';

  @override
  String get errorValidation => 'Certaines informations sont invalides.';

  @override
  String get errorNetwork =>
      'Pas de connexion au serveur. Nouvel essai automatique.';

  @override
  String get errorServer => 'Le service est momentanément indisponible.';

  @override
  String get errorUnknown => 'Une erreur est survenue.';

  @override
  String get errorMediaRefused => 'La pièce jointe a été refusée.';

  @override
  String get errorMediaTooLarge => 'La pièce jointe est trop volumineuse.';

  @override
  String get errorUnsupportedMediaType =>
      'Ce format de pièce jointe n’est pas accepté.';

  @override
  String get errorTooManyMedia =>
      'Ce signalement a déjà le nombre maximal de pièces jointes.';

  @override
  String get errorUploadWindowClosed =>
      'Les pièces jointes ne peuvent être ajoutées que dans les 24 heures suivant le signalement.';

  @override
  String get errorMediaRejected =>
      'La pièce jointe a été altérée pendant l’envoi et refusée.';

  @override
  String get errorOrgNotFound =>
      'Établissement introuvable, ou vous n’en êtes plus membre.';

  @override
  String get errorOrgNotActive =>
      'Cet établissement n’est pas actif (en cours d’examen, rejeté ou suspendu) : il ne peut pas signaler.';

  @override
  String get errorOrgRoleRequired =>
      'Votre rôle dans cet établissement ne permet pas cette action.';

  @override
  String get reportAsTitle => 'Signaler en tant que';

  @override
  String get reportAsSelf => 'Moi-même';

  @override
  String get reportAsInstitutionUnnamed => 'Établissement';

  @override
  String get reportOrgRefused => 'Refusé pour l’établissement';

  @override
  String get reportOrgNotFoundBody =>
      'Ce signalement n’a pas pu être envoyé au nom de l’établissement : il est introuvable ou vous n’en êtes plus membre. Il est conservé sur ce téléphone. Vous pouvez l’envoyer en votre nom.';

  @override
  String get reportOrgNotActiveBody =>
      'Ce signalement n’a pas pu être envoyé au nom de l’établissement car celui-ci n’est pas actif. Il est conservé sur ce téléphone. Vous pouvez l’envoyer en votre nom.';

  @override
  String get reportResendAsSelf => 'Envoyer en mon nom';

  @override
  String get reportResentAsSelf => 'Le signalement sera envoyé en votre nom.';

  @override
  String get settingsSosReportAs => 'SOS';

  @override
  String get settingsSosReportAsHint =>
      'Le bouton SOS envoie l’alerte en tant que :';

  @override
  String get myInstitutionTitle => 'Mon établissement';

  @override
  String get myInstitutionsTitle => 'Mes établissements';

  @override
  String get myInstitutionsEmpty => 'Vous n’êtes membre d’aucun établissement.';

  @override
  String get homeInstitutionDesc =>
      'Fiche de sécurité, équipe et signalements de votre établissement';

  @override
  String get orgKindIndustrial => 'Industrielle';

  @override
  String get orgKindOther => 'Autre';

  @override
  String get orgStatusPendingReview => 'En cours d’examen';

  @override
  String get orgStatusActive => 'Active';

  @override
  String get orgStatusRejected => 'Rejetée';

  @override
  String get orgStatusSuspended => 'Suspendue';

  @override
  String get orgFamilyHighRise => 'Immeuble de grande hauteur';

  @override
  String get orgFamilyIndustrial => 'Établissement industriel';

  @override
  String get orgFamilyErp => 'Établissement recevant du public';

  @override
  String get orgFamilyWorkplace => 'Lieu de travail';

  @override
  String orgErpCategory(int category) {
    return 'catégorie $category';
  }

  @override
  String get orgTeamRepresentative => 'Représentant';

  @override
  String get orgTeamMember => 'Membre';

  @override
  String get trainingValid => 'valide';

  @override
  String get trainingExpiring => 'expire bientôt';

  @override
  String get trainingExpired => 'expirée';

  @override
  String get trainingUnknown => 'inconnue';

  @override
  String orgTraining(String status) {
    return 'Formation : $status';
  }

  @override
  String get orgCapacity => 'Capacité (nombre maximal de personnes)';

  @override
  String get orgAddress => 'Adresse';

  @override
  String get orgClassification => 'Classement';

  @override
  String get orgClassificationProvisional =>
      'Provisoire : calculé avec des seuils encore à valider par la Protection civile.';

  @override
  String get orgAlerts => 'Alertes';

  @override
  String orgAlertsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count alertes',
      one: '1 alerte',
    );
    return '$_temp0';
  }

  @override
  String get orgNoAlerts => 'Aucune alerte';

  @override
  String get orgSafetyTeam => 'Équipe de sécurité';

  @override
  String get orgTeamEmpty => 'Aucune équipe de sécurité enregistrée.';

  @override
  String orgCallMember(String name) {
    return 'Appeler $name';
  }

  @override
  String orgHazmatTitle(int count) {
    return 'Matières dangereuses ($count)';
  }

  @override
  String get orgHazmatEmpty => 'Aucune matière dangereuse enregistrée.';

  @override
  String orgUnNumber(String number) {
    return 'ONU $number';
  }

  @override
  String orgOfflineCopy(String date) {
    return 'Hors ligne : copie enregistrée le $date.';
  }

  @override
  String get orgPortalNote =>
      'La modification détaillée de l’établissement (fiche, équipe, matières dangereuses, documents, certificat) se fait sur le portail des établissements.';

  @override
  String get orgOpenPortal => 'Ouvrir le portail';

  @override
  String get orgPortalUnavailable =>
      'Impossible d’ouvrir le portail sur ce téléphone.';

  @override
  String get orgRecentReports => 'Signalements récents de l’établissement';

  @override
  String get orgReportsEmpty => 'Aucun signalement pour le moment.';

  @override
  String orgReportBy(String name) {
    return 'Par $name';
  }

  @override
  String get notificationsTitle => 'Notifications';

  @override
  String get activeAlertsTitle => 'Alertes en cours';

  @override
  String get activeAlertsNone => 'Aucune alerte en cours pour votre zone.';

  @override
  String get inboxTitle => 'Messages';

  @override
  String get inboxEmpty => 'Aucun message pour l’instant.';

  @override
  String get inboxNoIdentity =>
      'Choisissez comment utiliser l’application pour recevoir des messages.';

  @override
  String get inboxLoadMore => 'Afficher les messages plus anciens';

  @override
  String get inboxAlertActive => 'Alerte en cours';

  @override
  String get inboxAlertEnded => 'Alerte terminée';

  @override
  String get alertTitle => 'Alerte';

  @override
  String get alertOpen => 'Ouvrir l’alerte';

  @override
  String alertUntil(String time) {
    return 'Jusqu’au $time';
  }

  @override
  String alertPublishedAt(String time) {
    return 'Émise le $time';
  }

  @override
  String get alertNotActive => 'Cette alerte est terminée ou a été levée.';

  @override
  String get alertAreaNational => 'Tout le pays';

  @override
  String get alertAreaZone => 'Zone délimitée sur la carte';

  @override
  String alertAreaGouvernorats(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count gouvernorats',
      one: '1 gouvernorat',
    );
    return '$_temp0';
  }

  @override
  String get severityHigh => 'Alerte rouge';

  @override
  String get severityMedium => 'Alerte orange';

  @override
  String get severityLow => 'Alerte jaune';

  @override
  String get severityExtreme => 'Alerte maximale';

  @override
  String get hazardHeavyRain => 'Fortes pluies';

  @override
  String get hazardFlood => 'Inondation';

  @override
  String get hazardStorm => 'Tempête';

  @override
  String get hazardWind => 'Vent violent';

  @override
  String get hazardHeatWave => 'Canicule';

  @override
  String get hazardColdWave => 'Vague de froid';

  @override
  String get hazardSea => 'Mer agitée';

  @override
  String get hazardForestFire => 'Feu de forêt';

  @override
  String get hazardChemical => 'Risque chimique';

  @override
  String get hazardOther => 'Autre risque';

  @override
  String get topicActivity => 'Activité';

  @override
  String get topicAwareness => 'Sensibilisation';

  @override
  String get topicTraining => 'Formation';

  @override
  String get topicWorldDay => 'Journée mondiale';

  @override
  String get topicOther => 'Information';

  @override
  String get settingsAlerts => 'Alertes et notifications';

  @override
  String get settingsLocationAlerts => 'Alertes là où je suis';

  @override
  String get settingsLocationAlertsHelp =>
      'Utilise la position approximative du téléphone (environ 1 km) pour vous envoyer les alertes de la zone où vous êtes.';

  @override
  String get channelAlerts => 'Alertes urgentes';

  @override
  String get channelAlertsDesc =>
      'Alertes de la Protection civile et appels aux volontaires.';

  @override
  String get channelGeneral => 'Informations';

  @override
  String get channelGeneralDesc =>
      'Suivi de vos signalements et messages d’information.';

  @override
  String get pushSimulationBadge => 'Mode simulation';

  @override
  String get pushSimulationHelp =>
      'Les notifications proviennent du simulateur local, pas de Firebase. Aucune livraison par un vrai service push.';

  @override
  String get tipsTitle => 'Conseils de sécurité';

  @override
  String get tipsIntro =>
      'Les bons gestes et ce qu’il faut éviter. Disponibles sans connexion.';

  @override
  String get tipsDo => 'À faire';

  @override
  String get tipsDont => 'À éviter';

  @override
  String get tipEarthquake => 'Séisme';

  @override
  String get homeTipsDesc =>
      'Les bons gestes en cas d’urgence, même hors ligne.';

  @override
  String get volunteerTitle => 'Volontariat';

  @override
  String get homeVolunteerDesc =>
      'Rejoignez les volontaires et répondez aux appels près de chez vous.';

  @override
  String get volunteerIntro =>
      'Les volontaires aident les équipes de la Protection civile lors des urgences, selon leurs compétences. Votre candidature est examinée avant tout appel.';

  @override
  String get volunteerApply => 'Devenir volontaire';

  @override
  String get volunteerApplication => 'Ma candidature';

  @override
  String get volunteerStatusPending => 'En cours d’examen';

  @override
  String get volunteerStatusApproved => 'Acceptée';

  @override
  String get volunteerStatusRejected => 'Refusée';

  @override
  String get volunteerStatusSuspended => 'Suspendue';

  @override
  String get volunteerStatusWithdrawn => 'Retirée';

  @override
  String get volunteerPendingHelp =>
      'Votre candidature sera examinée par la Protection civile. Vous recevrez la décision par e-mail.';

  @override
  String get volunteerApprovedHelp =>
      'Vous pouvez vous déclarer disponible et recevoir des appels près de chez vous.';

  @override
  String get volunteerRejectedHelp =>
      'Votre candidature n’a pas été acceptée. Vous pouvez la corriger et la soumettre à nouveau.';

  @override
  String get volunteerSuspendedHelp =>
      'Votre volontariat est suspendu : vous ne recevrez pas d’appels.';

  @override
  String get volunteerWithdrawnHelp =>
      'Vous vous êtes retiré. Vous pouvez postuler à nouveau à tout moment.';

  @override
  String volunteerReason(String reason) {
    return 'Motif : $reason';
  }

  @override
  String volunteerPeriodFrom(String from) {
    return 'À partir du $from';
  }

  @override
  String volunteerPeriodRange(String from, String to) {
    return 'Du $from au $to';
  }

  @override
  String get availabilityContinuous => 'Continue';

  @override
  String get availabilityIntermittent => 'Intermittente';

  @override
  String get volunteerEdit => 'Modifier ma candidature';

  @override
  String get volunteerResubmit => 'Postuler à nouveau';

  @override
  String get volunteerWithdraw => 'Me retirer';

  @override
  String get volunteerWithdrawConfirm =>
      'Vous ne recevrez plus d’appels et votre position ne sera plus partagée.';

  @override
  String get volunteerReady => 'Disponible pour intervenir';

  @override
  String get volunteerReadyHelp =>
      'Tant que vous êtes disponible, la Protection civile voit votre position pour vous appeler.';

  @override
  String volunteerReadyUntil(String time) {
    return 'Disponible jusqu’au $time';
  }

  @override
  String get volunteerReadyFor => 'Pendant';

  @override
  String hoursShort(int hours) {
    return '$hours h';
  }

  @override
  String get volunteerLocationPrivacy =>
      'Votre position n’est partagée que pendant votre disponibilité, est effacée à sa fin et n’est jamais archivée.';

  @override
  String get locationConsentTitle =>
      'Partager votre position pendant votre disponibilité ?';

  @override
  String get locationConsentBody =>
      'Pendant votre disponibilité, votre position est transmise à la Protection civile de votre gouvernorat pour qu’elle appelle les volontaires les plus proches d’un incident.\n\n• Qui la voit : les opérateurs de la Protection civile, sur une carte arrondie à environ 100 m ; les distances sont arrondies aussi.\n• Combien de temps : seulement pendant votre disponibilité. Elle est gardée en mémoire, effacée à la fin de la disponibilité et jamais archivée.\n• Vous pouvez retirer ce consentement à tout moment sur cet écran ; la disponibilité prend alors fin aussitôt.';

  @override
  String get locationConsentAccept => 'J’accepte';

  @override
  String get locationConsentSwitch =>
      'Partager ma position pendant ma disponibilité';

  @override
  String get locationConsentSwitchOn =>
      'Consentement donné. Le retirer met fin à la disponibilité et efface votre position.';

  @override
  String get locationConsentSwitchOff => 'Nécessaire pour être disponible.';

  @override
  String get locationConsentWithdrawn =>
      'Consentement retiré : votre position est effacée.';

  @override
  String get volunteerNoFix =>
      'Votre position n’a pas pu être déterminée. Réessayez à l’extérieur.';

  @override
  String get volunteerSkills => 'Compétences';

  @override
  String get volunteerSkillsRequired => 'Choisissez au moins une compétence.';

  @override
  String get volunteerOtherSkill => 'Autre compétence';

  @override
  String get volunteerAvailability => 'Disponibilité';

  @override
  String get volunteerPeriod => 'Période de volontariat';

  @override
  String get volunteerFrom => 'Début';

  @override
  String get volunteerTo => 'Fin';

  @override
  String get volunteerNoEnd => 'Sans date de fin';

  @override
  String get volunteerNotes => 'Remarques (facultatif)';

  @override
  String get volunteerProfileNote =>
      'Vos nom, téléphone et gouvernorat sont repris de votre profil.';

  @override
  String get volunteerSubmit => 'Envoyer ma candidature';

  @override
  String get volunteerSubmitted => 'Candidature envoyée.';

  @override
  String get fieldRequired => 'Obligatoire';

  @override
  String get skillFirstAid => 'Secourisme';

  @override
  String get skillDiving => 'Plongée';

  @override
  String get skillHeavyVehicles => 'Véhicules lourds';

  @override
  String get skillFirefighting => 'Lutte contre l’incendie';

  @override
  String get skillSearchRescue => 'Recherche et sauvetage';

  @override
  String get skillLogistics => 'Logistique';

  @override
  String get skillMedical => 'Médical';

  @override
  String get skillOther => 'Autre';

  @override
  String get calloutsTitle => 'Appels d’intervention';

  @override
  String get calloutsDesc => 'Demandes d’aide près de chez vous.';

  @override
  String get calloutsEmpty => 'Aucun appel pour le moment.';

  @override
  String get calloutAccept => 'J’y vais';

  @override
  String get calloutDecline => 'Indisponible';

  @override
  String get calloutArrived => 'Je suis sur place';

  @override
  String get calloutEtaLabel => 'Arrivée dans (minutes)';

  @override
  String calloutEta(int minutes) {
    return 'Arrivée dans $minutes min';
  }

  @override
  String calloutSkill(String skill) {
    return 'Compétence : $skill';
  }

  @override
  String calloutDistance(String distance) {
    return 'À $distance';
  }

  @override
  String get calloutAnswerSent => 'En attente de réponse';

  @override
  String get calloutAnswerAccepted => 'En route';

  @override
  String get calloutAnswerDeclined => 'Décliné';

  @override
  String get calloutAnswerExpired => 'Expiré';

  @override
  String get calloutAnswerArrived => 'Sur place';

  @override
  String distanceMeters(int meters) {
    return '$meters m';
  }

  @override
  String distanceKm(String km) {
    return '$km km';
  }

  @override
  String get errorRegistrationRequired =>
      'Un compte est nécessaire pour devenir volontaire.';

  @override
  String get errorNotVolunteer => 'Vous n’avez pas postulé comme volontaire.';

  @override
  String get errorProfileIncomplete =>
      'Complétez d’abord votre profil (téléphone et gouvernorat).';

  @override
  String get errorInvalidPeriod =>
      'La période est invalide (fin avant le début ou au-delà de deux ans).';

  @override
  String get errorVolunteerNotApproved =>
      'Votre candidature de volontaire n’est pas acceptée.';

  @override
  String get errorOutsidePeriod =>
      'Aujourd’hui est hors de votre période de volontariat.';

  @override
  String get errorNotReady => 'Vous n’êtes plus disponible.';

  @override
  String get errorLocationRequired =>
      'Votre position est nécessaire pour être disponible.';

  @override
  String get errorLocationConsentRequired =>
      'Acceptez de partager votre position avant d’être disponible.';

  @override
  String get errorCalloutClosed => 'Cet appel est clos.';

  @override
  String get errorEtaRequired => 'Indiquez une durée entre 1 et 600 minutes.';

  @override
  String get errorInvalidTransition => 'Cette action n’est plus possible.';

  @override
  String get errorVersionConflict =>
      'Vos données ont changé entre-temps. Rechargez et réessayez.';

  @override
  String get locationServiceDisabled =>
      'La localisation est désactivée sur ce téléphone.';

  @override
  String get volunteerLocationDenied =>
      'Autorisez l’accès à la localisation pour vous déclarer disponible.';

  @override
  String get actionNotNow => 'Pas maintenant';

  @override
  String get channelCritical => 'Alertes officielles critiques';

  @override
  String get channelCriticalDesc =>
      'Les alertes les plus graves de la protection civile, entendues même en mode Ne pas déranger (seulement si vous l\'avez autorisé).';

  @override
  String get alertCheckTitle => 'Vérifier la réception des alertes';

  @override
  String get alertCheckSubtitle =>
      'Ce qui pourrait empêcher les alertes de vous parvenir';

  @override
  String get alertCheckIntro =>
      'Les alertes officielles ont leur propre son, vibration et canal, séparés des autres applications. Certains réglages du téléphone peuvent tout de même les faire taire : vérifiez-les ici.';

  @override
  String get alertCheckAllGood =>
      'Rien ne bloque les alertes officielles sur ce téléphone.';

  @override
  String get alertCheckFix => 'Corriger';

  @override
  String get alertChannelSettings =>
      'Réglages du son et de la vibration des alertes';

  @override
  String get issueNotificationsOff => 'Les notifications sont désactivées';

  @override
  String get issueNotificationsOffHelp =>
      'Sans notifications, vous ne recevrez ni alertes ni sollicitations.';

  @override
  String get issueChannelMuted => 'Les alertes officielles sont en sourdine';

  @override
  String get issueChannelMutedHelp =>
      'La catégorie « Alertes officielles » a été réduite dans les réglages du téléphone : elle ne sonne plus et ne s\'affiche plus en haut de l\'écran.';

  @override
  String get issueDnd => 'Le mode Ne pas déranger est activé';

  @override
  String get issueDndHelp =>
      'Les alertes peuvent arriver sans son. Vous pouvez laisser passer les alertes officielles les plus graves.';

  @override
  String get issueFullScreen =>
      'Les alertes plein écran ne sont pas autorisées';

  @override
  String get issueFullScreenHelp =>
      'Les alertes les plus graves doivent s\'ouvrir par-dessus l\'écran de verrouillage. Autorisez les « notifications plein écran » pour e-Himaya.';

  @override
  String get issueBatteryOptimized =>
      'L\'optimisation de la batterie peut retarder les sollicitations';

  @override
  String get issueBatteryOptimizedHelp =>
      'Vous êtes de garde : le téléphone peut mettre l\'application en veille et retarder les sollicitations. Exemptez e-Himaya pendant votre volontariat.';

  @override
  String get issuePushUnavailable =>
      'Les notifications push sont indisponibles';

  @override
  String get issuePushUnavailableHelp =>
      'Ce téléphone ne peut pas recevoir de push (par exemple sans services Google) : les alertes ne sont vérifiées que lorsque l\'application est ouverte.';

  @override
  String get testAlertButton => 'Envoyer une alerte de test';

  @override
  String get testAlertTitle => 'Test — alerte officielle';

  @override
  String get testAlertBody =>
      'Voici à quoi ressemble une alerte de la protection civile. Aucune action n\'est nécessaire.';

  @override
  String get testAlertSent => 'Alerte de test envoyée.';

  @override
  String get criticalAlertsTitle => 'Alertes critiques en mode Ne pas déranger';

  @override
  String get criticalAlertsIntro =>
      'Vous pouvez laisser sonner les alertes officielles les plus graves (danger de mort : inondation, incendie, évacuation) même en mode Ne pas déranger.';

  @override
  String get criticalAlertsHow =>
      'Seules les alertes de gravité maximale l\'utilisent. Le téléphone vous demandera d\'accorder à e-Himaya l\'« accès à Ne pas déranger » ; vous pouvez le désactiver ici à tout moment.';

  @override
  String get criticalAlertsEnable => 'Autoriser les alertes critiques';

  @override
  String get criticalAlertsEnabled =>
      'Les alertes critiques peuvent sonner en mode Ne pas déranger.';

  @override
  String get criticalAlertsDisable => 'Désactiver';

  @override
  String get batteryExemptTitle => 'Recevoir les sollicitations à temps';

  @override
  String get batteryExemptBody =>
      'Vous êtes de garde. Pour économiser la batterie, le téléphone peut mettre e-Himaya en veille et livrer les sollicitations en retard. Exempter l\'application de l\'optimisation de la batterie l\'évite ; e-Himaya n\'utilise la localisation que lorsqu\'elle est ouverte et que vous êtes disponible.';

  @override
  String get batteryExemptAllow => 'Exempter l\'application';

  @override
  String get batterySaverTitle => 'Économiseur de batterie';

  @override
  String get batterySaverHelp =>
      'Vérifie moins souvent les mises à jour, partage moins souvent votre position de volontaire et garde les grandes vidéos pour le Wi-Fi. Les alertes et les SOS ne sont jamais retardés.';

  @override
  String get batterySaverAuto => 'Automatique (batterie faible)';

  @override
  String get batterySaverOn => 'Toujours activé';

  @override
  String get batterySaverOff => 'Désactivé';

  @override
  String get batterySaverActive => 'actif';

  @override
  String get batterySaverInactive => 'inactif';

  @override
  String batteryLevel(int percent) {
    return 'batterie $percent %';
  }

  @override
  String get pushCalloutTitle => 'Sollicitation';

  @override
  String get pushOpenToSee => 'Ouvrez l\'application pour voir le détail.';

  @override
  String pushReportTitle(String code) {
    return 'Signalement $code';
  }

  @override
  String get myDataTitle => 'Mes données';

  @override
  String get myDataSubtitle =>
      'Télécharger une copie ou supprimer votre compte';

  @override
  String get myDataIntro =>
      'Vous pouvez obtenir une copie de toutes les données personnelles qu\'e-Himaya détient sur vous (profil, consentements, signalements, dossier de volontaire, appareils), au plus 3 fois par jour. Gardez ce fichier privé : il contient des données personnelles.';

  @override
  String get myDataDownload => 'Télécharger mes données';

  @override
  String get myDataCopy => 'Copier';

  @override
  String get myDataCopied => 'Copié dans le presse-papiers.';

  @override
  String get myDataSave => 'Enregistrer le fichier';

  @override
  String myDataSaved(String path) {
    return 'Enregistré : $path';
  }

  @override
  String get myDataSaveFailed => 'Le fichier n\'a pas pu être enregistré.';

  @override
  String get deleteAccountTitle => 'Supprimer mon compte';

  @override
  String get deleteAccountSubtitle =>
      'Vos données personnelles sont effacées ; c\'est irréversible.';

  @override
  String get deleteAccountExplain =>
      'Votre profil, vos consentements, vos appareils et votre dossier de volontaire sont effacés et votre compte est fermé. Les signalements envoyés sont conservés sans votre nom, comme l\'exige la loi. Tout ce qui est stocké sur ce téléphone est effacé et l\'application recommence depuis le début.';

  @override
  String get deleteAccountExplainAnonymous =>
      'L\'identité anonyme de ce téléphone est supprimée sur le serveur. Les signalements envoyés sont conservés sans lien avec ce téléphone, comme l\'exige la loi. Tout ce qui est stocké sur ce téléphone est effacé et l\'application recommence depuis le début.';

  @override
  String get deleteAccountWord => 'SUPPRIMER';

  @override
  String deleteAccountTypeWord(String word) {
    return 'Tapez $word pour confirmer';
  }

  @override
  String get deleteAccountConfirm => 'Supprimer définitivement';

  @override
  String get deleteAccountDone => 'Votre compte a été supprimé.';

  @override
  String get deleteAccountLastAdmin =>
      'Vous êtes le dernier administrateur d\'une institution. Confiez d\'abord l\'administration à un autre membre, puis supprimez votre compte.';

  @override
  String get lockedAlertOpenApp => 'Déverrouiller pour ouvrir l\'application';

  @override
  String get liveBadge => 'EN DIRECT';

  @override
  String get homeLive => 'Direct vidéo';

  @override
  String get homeLiveDesc =>
      'Filmez l’incident en direct pour la Protection civile.';

  @override
  String get liveTitle => 'Diffusion en direct';

  @override
  String get liveIntro =>
      'L’image de la caméra et le son du micro sont transmis en direct à la salle des opérations de la Protection civile, enregistrés et liés à votre signalement. Votre position est envoyée pendant toute la diffusion.';

  @override
  String get livePermissionRationale =>
      'La diffusion a besoin de la caméra, du micro et de votre position. Le téléphone vous demandera l’autorisation au démarrage ; ils ne servent que pendant la diffusion.';

  @override
  String get liveCategoryLabel => 'Type d’incident';

  @override
  String get liveStart => 'Démarrer le direct';

  @override
  String get liveStop => 'Arrêter le direct';

  @override
  String get liveMute => 'Couper le micro';

  @override
  String get liveUnmute => 'Activer le micro';

  @override
  String get liveSwitchCamera => 'Changer de caméra';

  @override
  String get livePreparing => 'Préparation du direct…';

  @override
  String get liveConnecting => 'Connexion au serveur vidéo…';

  @override
  String liveReconnecting(int attempt, int max) {
    return 'Connexion perdue. Tentative $attempt sur $max…';
  }

  @override
  String get liveWeakNetwork =>
      'Le réseau est trop faible pour le direct. Vous pouvez enregistrer un court clip et l’envoyer à la place.';

  @override
  String get liveLocationOff =>
      'Localisation désactivée : votre position n’est pas envoyée pendant le direct.';

  @override
  String get liveLocationOn => 'Position envoyée pendant le direct';

  @override
  String liveEndsIn(String time) {
    return 'Le direct s’arrête automatiquement dans $time';
  }

  @override
  String liveReportCode(String code) {
    return 'Signalement $code';
  }

  @override
  String liveSemanticsOnAir(String duration) {
    return 'Direct en cours depuis $duration';
  }

  @override
  String get liveEndedTitle => 'Direct terminé';

  @override
  String get liveEndedByUser =>
      'Vous avez arrêté le direct. L’enregistrement est conservé avec votre signalement.';

  @override
  String get liveEndedByOperator =>
      'L’opérateur a mis fin au direct. Merci, les images sont bien arrivées.';

  @override
  String liveEndedMaxDuration(int minutes) {
    return 'Le direct a atteint sa durée maximale ($minutes min).';
  }

  @override
  String get liveEndedByServer => 'La plateforme a mis fin au direct.';

  @override
  String get liveEndedLocked =>
      'Le direct s’est arrêté car le téléphone est revenu à l’écran verrouillé.';

  @override
  String liveDuration(String duration) {
    return 'Durée : $duration';
  }

  @override
  String get liveFailedTitle => 'Direct impossible';

  @override
  String get liveFailNoLocation =>
      'Votre position est introuvable, le signalement ne peut pas être créé. Appelez le 198.';

  @override
  String get liveFailReportNotSent =>
      'Votre signalement est enregistré sur le téléphone et partira dès le retour du réseau. Vous pouvez enregistrer un clip qui y sera joint.';

  @override
  String get liveFailPermission =>
      'L’accès à la caméra ou au micro a été refusé. Autorisez-le dans les réglages du téléphone pour diffuser.';

  @override
  String get liveFailCamera =>
      'La caméra n’est pas disponible (une autre application l’utilise peut-être).';

  @override
  String get liveFailConnection =>
      'Impossible de joindre le serveur vidéo malgré plusieurs tentatives.';

  @override
  String get liveFailLocked =>
      'Le direct n’est pas disponible depuis l’alerte sur écran verrouillé. Déverrouillez d’abord le téléphone.';

  @override
  String get liveFallbackTitle => 'Envoyer un clip vidéo à la place';

  @override
  String get liveFallbackBody =>
      'Enregistrez un clip de 60 secondes au plus : il est envoyé automatiquement avec votre signalement, même sur un réseau faible.';

  @override
  String get liveRecordClip => 'Enregistrer un clip (60 s)';

  @override
  String get liveClipQueued =>
      'Le clip est enregistré et sera envoyé avec votre signalement.';

  @override
  String get liveClipFailed => 'Le clip n’a pas pu être enregistré.';

  @override
  String get liveRetry => 'Réessayer';

  @override
  String get liveOpenSettings => 'Ouvrir les réglages';

  @override
  String get liveDone => 'Terminé';

  @override
  String get liveLeaveTitle => 'Arrêter le direct ?';

  @override
  String get liveLeaveBody =>
      'Le direct est en cours. Quitter arrête l’envoi de l’image et de la position.';

  @override
  String get liveSimulationBadge => 'Mode simulation';

  @override
  String get liveSimulationHelp =>
      'Ce direct passe par la plateforme de simulation et n’atteint aucune vraie salle des opérations.';

  @override
  String get reportGoLive => 'Direct pour ce signalement';

  @override
  String get errorStreamAlreadyActive =>
      'Un direct est déjà en cours pour ce signalement.';

  @override
  String get errorStreamNotActive => 'Ce direct est terminé.';

  @override
  String get errorReportClosed =>
      'Ce signalement est clôturé : impossible d’y ouvrir un direct.';

  @override
  String get weatherTitle => 'Météo près de vous';

  @override
  String get weatherLoading => 'Chargement de la météo…';

  @override
  String get weatherNoLocation =>
      'Autorisez l’accès à la position pour voir la météo là où vous êtes.';

  @override
  String get weatherUseLocation => 'Utiliser ma position';

  @override
  String get weatherOutsideCoverage =>
      'Les prévisions météo ne couvrent que la Tunisie.';

  @override
  String get weatherOffline =>
      'Pas d’internet : la météo s’affichera au retour de la connexion.';

  @override
  String get weatherUnavailable => 'La météo n’a pas pu être chargée.';

  @override
  String get weatherRetry => 'Réessayer';

  @override
  String get weatherNotRefreshed =>
      'Non actualisée : dernières données reçues.';

  @override
  String weatherUpdated(String time) {
    return 'Mise à jour $time';
  }

  @override
  String weatherCachedAt(String time) {
    return 'Copie hors ligne du $time';
  }

  @override
  String get weatherNow => 'Maintenant';

  @override
  String get weatherNextHours => 'Prochaines heures';

  @override
  String weatherTemperature(String value) {
    return '$value °C';
  }

  @override
  String weatherWind(String speed) {
    return 'Vent $speed km/h';
  }

  @override
  String weatherGusts(String speed) {
    return 'rafales $speed km/h';
  }

  @override
  String weatherHumidity(String value) {
    return 'Humidité $value %';
  }

  @override
  String weatherRain(String value) {
    return 'Pluie $value mm/h';
  }

  @override
  String weatherRain24h(String value) {
    return '$value mm sur 24 h';
  }

  @override
  String weatherFireDanger(String level) {
    return 'Danger d’incendie : $level';
  }

  @override
  String get weatherFireLow => 'faible';

  @override
  String get weatherFireModerate => 'modéré';

  @override
  String get weatherFireHigh => 'élevé';

  @override
  String get weatherFireVeryHigh => 'très élevé';

  @override
  String get weatherFireExtreme => 'extrême';

  @override
  String weatherHeavyRain(String level) {
    return 'Fortes pluies : $level';
  }

  @override
  String get weatherRainWatch => 'vigilance';

  @override
  String get weatherRainWarning => 'alerte';

  @override
  String get weatherCondClear => 'Ciel dégagé';

  @override
  String get weatherCondCloudy => 'Nuageux';

  @override
  String get weatherCondFog => 'Brouillard';

  @override
  String get weatherCondRain => 'Pluie';

  @override
  String get weatherCondSnow => 'Neige';

  @override
  String get weatherCondStorm => 'Orage';

  @override
  String get weatherAlertsTitle => 'Alertes météo en vigueur';

  @override
  String weatherSource(String source) {
    return 'Données : $source';
  }

  @override
  String get weatherSimulationBadge => 'Mode simulation';

  @override
  String get weatherSimulationHelp =>
      'Ces valeurs météo sont simulées, ce ne sont pas des mesures réelles.';

  @override
  String get offlineFallbackTitle => 'Pas de connexion internet';

  @override
  String get offlineFallbackBody =>
      'Votre signalement est enregistré sur le téléphone et sera envoyé automatiquement au retour d’internet. Pour alerter la protection civile dès maintenant :';

  @override
  String get offlineSendSms => 'Envoyer par SMS';

  @override
  String get offlineSmsHelp =>
      'Ouvre votre application SMS avec un court message (type et position du signalement). C’est vous qui appuyez sur Envoyer.';

  @override
  String get offlineSmsFee =>
      'Votre opérateur peut facturer le prix d’un SMS normal.';

  @override
  String get offlineSmsFailed =>
      'L’application SMS n’a pas pu être ouverte. Appelez le 198.';

  @override
  String get rewardsTitle => 'Mes récompenses';

  @override
  String get homeRewardsDesc =>
      'Points, badges et certificats obtenus grâce aux signalements utiles.';

  @override
  String get rewardsBalanceLabel => 'Solde de points';

  @override
  String get rewardsNoBadge => 'Pas encore de badge';

  @override
  String rewardsCurrentBadge(String badge) {
    return 'Badge actuel : $badge';
  }

  @override
  String rewardsNextBadge(String badge, int points) {
    return 'Prochain badge, $badge : encore $points points';
  }

  @override
  String get rewardsTopBadge =>
      'Vous avez le badge le plus élevé. Merci pour votre vigilance.';

  @override
  String get rewardsConfirmNote =>
      'Les badges argent, or et ambassadeur apparaissent après confirmation par un agent de la protection civile.';

  @override
  String get badgeBronze => 'Bronze';

  @override
  String get badgeSilver => 'Argent';

  @override
  String get badgeGold => 'Or';

  @override
  String get badgeAmbassador => 'Ambassadeur';

  @override
  String get rewardsPausedTitle => 'Points suspendus';

  @override
  String get rewardsPausedBody =>
      'Un niveau de catastrophe est en vigueur. Les nouveaux points sont conservés et seront ajoutés quand le niveau baissera.';

  @override
  String rewardsPendingPoints(int points) {
    return 'Points en attente : $points';
  }

  @override
  String get rewardsHistoryTitle => 'Historique';

  @override
  String get rewardsHistoryEmpty =>
      'Pas encore de points. Ils sont ajoutés quand un de vos signalements est vérifié puis clôturé.';

  @override
  String get rewardsShowMore => 'Afficher plus';

  @override
  String get pointsReasonReportVerified => 'Signalement vérifié';

  @override
  String get pointsReasonHelpedRescue => 'Signalement ayant aidé un sauvetage';

  @override
  String get pointsReasonAccurateCategory => 'Bonne catégorie choisie';

  @override
  String get pointsReasonVolunteerMission => 'Mission bénévole accomplie';

  @override
  String get pointsReasonManual => 'Ajustement par la protection civile';

  @override
  String get pointsReasonRevocation => 'Points retirés';

  @override
  String get pointsReasonOther => 'Autre';

  @override
  String get rewardsCapped => 'plafond journalier atteint';

  @override
  String rewardsDailyCap(int points) {
    return 'Au plus $points points peuvent être gagnés par jour.';
  }

  @override
  String get rewardsCertificatesTitle => 'Certificats';

  @override
  String get rewardsCertificatesEmpty => 'Pas encore de certificat.';

  @override
  String rewardsCertificateYear(String year) {
    return 'Année $year';
  }

  @override
  String get distinctionVigilantCitizen => 'Citoyen vigilant';

  @override
  String get distinctionBraveVolunteer => 'Bénévole courageux';

  @override
  String get distinctionLeadingInstitution => 'Institution exemplaire';

  @override
  String distinctionBadge(String badge) {
    return 'Badge $badge';
  }

  @override
  String get distinctionOther => 'Distinction';

  @override
  String get rewardsOpenPdf => 'Ouvrir le certificat PDF';

  @override
  String get rewardsPdfNoViewer =>
      'Aucune application de ce téléphone ne peut ouvrir le PDF.';

  @override
  String get rewardsAnonymousTitle =>
      'Les signalements anonymes ne rapportent pas de points';

  @override
  String get rewardsAnonymousBody =>
      'Un signalement envoyé sans compte ne peut être rattaché à personne : il ne rapporte ni points, ni badges, ni certificats. Créez un compte pour participer ; les signalements déjà envoyés anonymement restent anonymes.';

  @override
  String get rewardsSafetyNotice =>
      'Ne vous mettez jamais en danger pour signaler. Votre sécurité passe avant tout : en cas d’urgence, appelez le 198.';

  @override
  String get rewardsPrizesNotice =>
      'Les points, badges et certificats sont une reconnaissance publique, pas de l’argent. Tout prix annuel est soumis à une décision de l’autorité compétente.';

  @override
  String rewardsOfflineCopy(String date) {
    return 'Hors ligne : copie enregistrée le $date.';
  }

  @override
  String get rewardsHowTitle => 'Comment gagner des points';

  @override
  String get rewardsHowBody =>
      'Des points sont ajoutés quand un de vos signalements est vérifié puis clôturé, davantage s’il a aidé un sauvetage ou si vous avez choisi la bonne catégorie, et pour chaque mission bénévole accomplie. Aucun point pour un signalement faux ou rejeté.';

  @override
  String trackPointsEarned(int points) {
    return 'Points obtenus grâce à ce signalement : $points';
  }

  @override
  String get trackPointsOpenRewards => 'Voir mes récompenses';

  @override
  String get anonQuotaCardTitle => 'Signalements sans compte';

  @override
  String anonQuotaRemaining(int remaining, int limit) {
    return 'Encore $remaining sur $limit';
  }

  @override
  String anonQuotaRemainingShort(int remaining) {
    return 'Encore $remaining';
  }

  @override
  String get anonQuotaExhaustedHint =>
      'Limite atteinte : créez un compte pour continuer à signaler. Le SOS et le 198 fonctionnent toujours.';

  @override
  String get anonQuotaTitle => 'Signaler sans compte';

  @override
  String get anonQuotaExplanation =>
      'Pour éviter les abus, chaque installation de l’application peut envoyer un nombre limité de signalements sans compte. Avec un compte gratuit, vous continuez à signaler, vous suivez vos signalements sur tout appareil et ils ont plus de poids.';

  @override
  String get anonQuotaEmergencyNote =>
      'En cas d’urgence, le bouton SOS et l’appel au 198 fonctionnent toujours, avec ou sans compte.';

  @override
  String anonQuotaDraftKept(String code) {
    return 'Votre signalement $code est conservé sur ce téléphone. Il sera envoyé dès que vous créerez un compte ou vous connecterez.';
  }

  @override
  String get anonQuotaReportKeptBody =>
      'La limite de signalements sans compte est atteinte. Ce signalement est conservé sur ce téléphone et sera envoyé dès que vous créerez un compte ou vous connecterez.';

  @override
  String get anonQuotaOpen => 'Pourquoi une limite ?';

  @override
  String get errorAnonQuotaExhausted =>
      'La limite de signalements sans compte est atteinte sur cet appareil. Veuillez créer un compte.';

  @override
  String get intro1Title => 'Bienvenue sur e-Himaya';

  @override
  String get intro1Body =>
      'e-Himaya détermine votre position grâce à votre téléphone. En cas d\'urgence, il l\'envoie avec votre signalement directement à la salle des opérations compétente de la Protection civile, pour que les secours arrivent plus vite et avec les moyens adaptés.';

  @override
  String get intro2Title =>
      'Sous l\'égide de l\'Office National de la Protection Civile';

  @override
  String get intro2Body =>
      'Cette application est fournie par l\'Office National de la Protection Civile, établissement public chargé du secours, du sauvetage, de la lutte contre les incendies et de la gestion des catastrophes sur tout le territoire tunisien, qui reçoit les appels du 198.';

  @override
  String get intro3Title => 'Quand l\'utiliser ?';

  @override
  String get intro3Body =>
      'Incendie, accident de la circulation, personne en danger ou blessée, noyade, effondrement, fuite de gaz, inondation, ou toute situation menaçant des vies ou des biens et nécessitant l\'intervention de la Protection civile.';

  @override
  String get intro4Title => 'Comment ça marche ?';

  @override
  String get intro4Body =>
      'Choisissez le type d\'incident, prenez si possible une photo, une vidéo ou un message vocal sans vous mettre en danger, puis envoyez. Votre signalement et votre position parviennent immédiatement à l\'opérateur ; vous suivez son traitement étape par étape et l\'opérateur peut vous rappeler. Sans Internet, le signalement part par SMS, et l\'appel au 198 reste disponible à tout moment.';

  @override
  String get intro5Title => 'Où fonctionne-t-elle ?';

  @override
  String get intro5Body =>
      'Sur tout le territoire de la République tunisienne, dans les 24 gouvernorats ; votre signalement est orienté automatiquement vers la direction régionale compétente. Hors de Tunisie, appelez le numéro d\'urgence local (le 112 dans la plupart des pays).';

  @override
  String get terms1Title => '1. Objet';

  @override
  String get terms1Body =>
      'e-Himaya est une plateforme numérique de l\'Office National de la Protection Civile (« l\'Office ») pour signaler les situations d\'urgence et en suivre le traitement. Les présentes conditions régissent la relation entre l\'Office et les utilisateurs de l\'application mobile et du portail des établissements.';

  @override
  String get terms2Title => '2. Notre mission';

  @override
  String get terms2Body =>
      'Protéger les vies et les biens, et rétablir la confiance entre les citoyens et la Protection civile par une communication directe et transparente. Décrire l\'incident avec précision et montrer la scène telle qu\'elle est réduit le délai d\'intervention et en améliore l\'efficacité.';

  @override
  String get terms3Title => '3. Nature et limites du service';

  @override
  String get terms3Body =>
      '3.1 L\'application complète le 198 et ne le remplace pas. En cas de danger immédiat, appelez directement le 198.\n3.2 L\'application ne fournit aucun avis médical ; ses conseils sont donnés à titre de sensibilisation et ne remplacent pas les consignes des agents de la Protection civile.\n3.3 Son fonctionnement dépend de facteurs hors du contrôle de l\'Office : couverture du réseau mobile et d\'Internet, signal de localisation, batterie et état du téléphone. L\'Office s\'efforce d\'assurer la meilleure disponibilité et de corriger les dysfonctionnements dans les meilleurs délais.';

  @override
  String get terms4Title => '4. Obligations de l\'utilisateur';

  @override
  String get terms4Body =>
      '4.1 Utiliser l\'application de bonne foi et uniquement pour de vraies urgences ; fournir des informations exactes et à jour, notamment le numéro de téléphone.\n4.2 Laisser la localisation activée et utiliser la dernière version de l\'application.\n4.3 Ne pas se mettre en danger pour filmer et respecter les consignes des intervenants.\n4.4 Ne pas porter atteinte à l\'application, la perturber, contourner ses protections ni en faire de l\'ingénierie inverse.';

  @override
  String get terms5Title => '5. Fausses alertes et usage abusif';

  @override
  String get terms5Body =>
      'Chaque signalement mobilise des équipes de secours dont d\'autres vies peuvent avoir besoin au même moment. Toute fausse alerte volontaire ou tout usage abusif expose son auteur à des poursuites conformément à la législation tunisienne en vigueur, et peut entraîner la suspension temporaire ou définitive du compte ou du signalement depuis l\'appareil concerné.';

  @override
  String get terms6Title => '6. Obligations des établissements';

  @override
  String get terms6Body =>
      'L\'établissement inscrit fournit des informations exactes et à jour sur son identité, son activité, ses bâtiments et ses responsables, et en répond. Le dépôt et la mise à jour du plan d\'évacuation et des plans du bâtiment facilitent l\'intervention et réduisent le temps de recherche et de sauvetage. Le compte n\'est activé qu\'après validation par l\'Office.';

  @override
  String get terms7Title => '7. Volontaires';

  @override
  String get terms7Body =>
      'Le statut de volontaire n\'est accordé qu\'après validation par l\'Office. Le volontaire suit les instructions de la salle des opérations et n\'intervient que dans la limite de la mission confiée.';

  @override
  String get terms8Title => '8. Protection des données personnelles';

  @override
  String get terms8Body =>
      '8.1 Les données personnelles sont traitées conformément à la loi organique n° 2004-63 du 27 juillet 2004 portant sur la protection des données à caractère personnel, sous le contrôle de l\'Instance Nationale de Protection des Données Personnelles (INPDP), dans le seul but de traiter les urgences et de vous informer du suivi de vos signalements.\n8.2 Lors d\'un signalement sont transmis à l\'Office : votre position, le type d\'incident, la description et les médias joints, et les données de votre compte le cas échéant.\n8.3 Les contacts d\'urgence et le texte du message de détresse sont conservés chiffrés sur votre téléphone uniquement et ne sont pas transmis à l\'Office.\n8.4 Le signalement sans compte est possible sous pseudonyme, sans enregistrement de l\'adresse IP.\n8.5 Seuls les agents habilités accèdent aux données, conservées pendant la durée nécessaire au traitement et aux obligations légales. Vous disposez d\'un droit d\'accès, de rectification et d\'opposition.';

  @override
  String get terms9Title => '9. Évolution de l\'application et des conditions';

  @override
  String get terms9Body =>
      'L\'Office peut faire évoluer l\'application ou modifier ces conditions. L\'utilisateur est informé de chaque nouvelle version et de son contenu, et son accord est de nouveau demandé lorsque les conditions changent.';

  @override
  String get terms10Title => '10. Droit applicable';

  @override
  String get terms10Body =>
      'Les présentes conditions sont régies par le droit tunisien ; les tribunaux tunisiens sont compétents pour tout litige.';

  @override
  String get languageTitle => 'Choisissez votre langue';

  @override
  String get languageSubtitle =>
      'Vous pouvez la changer à tout moment avec la barre de langue en haut de chaque écran.';

  @override
  String get languageMenuTooltip => 'Langue';

  @override
  String get introSkip => 'Passer';

  @override
  String introPage(int current, int total) {
    return 'Page $current sur $total';
  }

  @override
  String get call198 => 'Appeler le 198';

  @override
  String get termsScrollHint =>
      'Faites défiler jusqu\'à la fin des conditions pour les accepter.';

  @override
  String get termsAccept => 'J\'accepte';

  @override
  String get termsDecline => 'Je refuse';

  @override
  String get termsDeclinedTitle => 'Conditions non acceptées';

  @override
  String get termsDeclinedBody =>
      'Sans accepter les conditions vous ne pouvez pas utiliser l\'application, mais l\'appel au 198 reste toujours disponible.';

  @override
  String get termsReadAgain => 'Lire les conditions';

  @override
  String get permissionsTitle => 'Autorisations';

  @override
  String get permissionsIntro =>
      'e-Himaya ne demande que ce qui est nécessaire pour vous aider. Vous pourrez changer ces choix dans les réglages du téléphone.';

  @override
  String get permLocationTitle => 'Localisation';

  @override
  String get permLocationBody =>
      'Envoyée avec votre signalement pour que les secours vous trouvent. Sans elle, il faudra décrire le lieu et les secours risquent d\'arriver plus tard.';

  @override
  String get permNotificationsTitle => 'Notifications';

  @override
  String get permNotificationsBody =>
      'Suivi de vos signalements et alertes publiques près de vous. Sans elles, vous ne serez pas prévenu d\'un danger dans votre zone.';

  @override
  String get permSmsTitle => 'SMS';

  @override
  String get permSmsBody =>
      'Sans Internet, votre signalement part par SMS. Aucune autorisation n\'est nécessaire : l\'application ouvre un message prêt que vous envoyez vous-même.';

  @override
  String get permContactsTitle => 'Contacts';

  @override
  String get permContactsBody =>
      'Demandés seulement quand vous choisirez un contact d\'urgence, plus tard.';

  @override
  String get permAllow => 'Autoriser';

  @override
  String get permAllowed => 'Autorisé';

  @override
  String get permRefused =>
      'Refusé : vous pouvez l\'autoriser dans les réglages';

  @override
  String get permNoneNeeded => 'Aucune autorisation nécessaire';

  @override
  String get permLater => 'Plus tard';

  @override
  String get signInTitle => 'Connexion';

  @override
  String get signInIntro =>
      'Connectez-vous avec votre numéro de mobile : nous vous envoyons un code par SMS. Pas de mot de passe.';

  @override
  String get signInPhoneLabel => 'Numéro de mobile';

  @override
  String get signInPhoneHint => '8 chiffres';

  @override
  String get signInPhoneInvalid =>
      'Saisissez un numéro mobile tunisien : 8 chiffres commençant par 2, 3, 4, 5 ou 9.';

  @override
  String get signInSendCode => 'Envoyer le code';

  @override
  String get signInCodeLabel => 'Code reçu par SMS';

  @override
  String signInCodeSentTo(String phone) {
    return 'Un code à 6 chiffres a été envoyé au $phone.';
  }

  @override
  String get signInVerify => 'Se connecter';

  @override
  String signInResendIn(int seconds) {
    return 'Renvoyer le code dans $seconds s';
  }

  @override
  String get signInResend => 'Renvoyer le code';

  @override
  String get signInChangeNumber => 'Changer de numéro';

  @override
  String signInWrongCode(int tries) {
    return 'Code erroné. Essais restants : $tries.';
  }

  @override
  String get signInCodeExpired =>
      'Le code a expiré ou est épuisé. Demandez-en un nouveau.';

  @override
  String get signInTooSoon =>
      'Patientez une minute avant de demander un nouveau code.';

  @override
  String get signInLimit =>
      'Trop de codes pour ce numéro. Réessayez dans une heure.';

  @override
  String get signInSmsUnavailable =>
      'Le SMS n\'a pas pu être envoyé. Réessayez ou continuez en invité.';

  @override
  String get signInNetworkError =>
      'Pas de connexion. Vérifiez Internet et réessayez.';

  @override
  String get signInGuest => 'Continuer en invité';

  @override
  String get signInGuestDesc =>
      'Signaler sans compte (nombre de signalements limité).';

  @override
  String get signInInstitution => 'Compte établissement';

  @override
  String get signInInstitutionDesc =>
      'Pour les entreprises, écoles, hôtels et administrations.';

  @override
  String get signInEmail => 'Se connecter avec e-mail et mot de passe';

  @override
  String get signInPrivacyNote =>
      'Votre numéro sert uniquement à vous joindre au sujet de vos signalements.';

  @override
  String get simBanner =>
      '[SIM] Simulation : le SMS part vers la passerelle de test (notify-sim), pas vers un vrai téléphone.';

  @override
  String get homeSubtitle => 'Protection civile tunisienne';

  @override
  String get homeReportCardTitle => 'Signaler un incident';

  @override
  String get homeReportCardDesc =>
      'Photo, voix ou texte, avec votre position automatiquement';

  @override
  String get homeNumbersOffline => 'Fonctionnent sans Internet';

  @override
  String get homeShortcuts => 'Raccourcis';

  @override
  String get homeMyReports => 'Mes signalements';

  @override
  String get homeSosMessage => 'Message de détresse';

  @override
  String get homeCall198 => 'Appel d\'urgence 198';

  @override
  String get locationOn => 'Localisation activée';

  @override
  String get locationOff =>
      'Localisation désactivée : les secours risquent de mettre plus de temps à vous trouver.';

  @override
  String get locationTurnOn => 'Activer';

  @override
  String get locationChecking => 'Vérification de la localisation…';

  @override
  String get themeToggleTooltip => 'Clair ou sombre';

  @override
  String get settingsColors => 'Couleurs';

  @override
  String get colorOffice => 'Protection civile (logo)';

  @override
  String get colorRed => 'Rouge royal';

  @override
  String get colorBlue => 'Bleu royal';

  @override
  String get colorGreen => 'Vert';

  @override
  String get updateTitle => 'Une nouvelle version est disponible';

  @override
  String get updateMandatoryTitle => 'Mise à jour obligatoire';

  @override
  String get updateMandatoryBody =>
      'Cette version n\'est plus prise en charge. Mettez à jour pour continuer à utiliser e-Himaya. Les numéros d\'urgence restent disponibles.';

  @override
  String updateWhatsNew(String version) {
    return 'Nouveautés de la version $version';
  }

  @override
  String get updateDataKept => 'Vos signalements et réglages sont conservés.';

  @override
  String get updateNow => 'Mettre à jour';

  @override
  String get updateLater => 'Plus tard';

  @override
  String get updateOpenFailed =>
      'La page de téléchargement n\'a pas pu être ouverte.';

  @override
  String get requiredNote => 'Les champs marqués * sont obligatoires.';

  @override
  String get requiredSemantics => 'obligatoire';

  @override
  String get errorOffensiveText =>
      'Ce texte contient des mots interdits. Merci de le reformuler.';

  @override
  String get guideTitle => 'Guide des urgences';

  @override
  String get guideHubHint =>
      'Incendies, fractures, premiers secours, problèmes respiratoires… Disponible sans connexion.';

  @override
  String get guideIntro =>
      'Choisissez un thème, puis la situation. En attendant les secours, suivez les étapes dans l’ordre.';

  @override
  String guideItemsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count éléments',
      one: '1 élément',
      zero: 'Aucun élément',
    );
    return '$_temp0';
  }

  @override
  String get guideEmpty => 'Rien n’est publié ici pour le moment.';

  @override
  String get guideCallNow => 'Appelez tout de suite le 198 si';

  @override
  String get guideSteps => 'Que faire';

  @override
  String get guideDont => 'À ne pas faire';

  @override
  String get guideCall198 => 'Appeler la Protection civile, 198';

  @override
  String get guideSimBanner =>
      '[SIM] Contenu en attente de validation par le service médical de la Protection civile. Appelez d’abord le 198.';

  @override
  String get guideSimTag => '[SIM] en attente de validation médicale';

  @override
  String get nearestTitle => 'Le plus proche de moi';

  @override
  String get nearestHint =>
      'Centres de la Protection civile, hôpitaux, pharmacies… et vos coordonnées. Fonctionne sans connexion une fois téléchargé.';

  @override
  String get nearestMyPosition => 'Ma position';

  @override
  String get nearestNoLocation =>
      'La localisation est coupée ou refusée. Activez-la pour voir les lieux les plus proches.';

  @override
  String get nearestCopy => 'Copier';

  @override
  String get nearestCopied =>
      'Coordonnées copiées. Vous pouvez les lire à l’opérateur.';

  @override
  String get nearestOffline =>
      'Pas de connexion : copie enregistrée sur ce téléphone.';

  @override
  String get nearestEmpty =>
      'Rien n’est encore enregistré sur ce téléphone. Connectez-vous une fois pour télécharger les lieux.';

  @override
  String get nearestLoading =>
      'Téléchargement des lieux pour l’usage hors connexion…';

  @override
  String nearestUpdated(String date) {
    return 'Lieux mis à jour le $date';
  }

  @override
  String get nearestToVerify => 'À vérifier';

  @override
  String get nearestSimBanner =>
      '[SIM] Certains de ces lieux sont fictifs et approximatifs, pour un essai : ce ne sont pas des lieux réels. En cas d’urgence, appelez le 198.';

  @override
  String get nearestSimChip => '[SIM] Essai';

  @override
  String get nearestNeedPosition => 'En attente de votre position.';

  @override
  String get nearestNone => 'Aucun lieu de ce type n’est encore répertorié.';

  @override
  String nearestSource(String source) {
    return 'Source : $source';
  }

  @override
  String nearestCall(String phone) {
    return 'Appeler le $phone';
  }

  @override
  String get nearestRoute => 'Itinéraire';

  @override
  String get contactTitle => 'Nous contacter';

  @override
  String get contactMineTitle => 'Mes demandes';

  @override
  String get contactEmergencyBanner =>
      'Pas pour les urgences. En cas d’urgence, appelez le 198.';

  @override
  String get contactIntro =>
      'Posez une question, demandez une information détenue par la Protection civile, signalez un danger non urgent, proposez une idée ou signalez un problème de l’application. Vous recevez un numéro pour suivre votre demande.';

  @override
  String get contactKind => 'Type de demande';

  @override
  String get contactKindAccessInfo => 'Accès à l’information (loi 2016-22)';

  @override
  String get contactKindHazard => 'Danger non urgent';

  @override
  String get contactKindQuestion => 'Question';

  @override
  String get contactKindSuggestion => 'Suggestion';

  @override
  String get contactKindAppProblem => 'Problème de l’application';

  @override
  String get contactKindPartnership => 'Partenariat';

  @override
  String get contactAccessInfoHint =>
      'La loi demande votre nom. L’Office répond dans le délai légal (20 jours).';

  @override
  String get contactNoGouvernorat => 'Pas lié à un gouvernorat';

  @override
  String get contactSubject => 'Objet';

  @override
  String get contactMessage => 'Votre message';

  @override
  String get contactDetailsHint =>
      'Les coordonnées sont facultatives : sans elles, la réponse s’affiche seulement ici, dans « Mes demandes ».';

  @override
  String get contactName => 'Nom et prénom';

  @override
  String get contactEmail => 'E-mail';

  @override
  String get contactEmailInvalid => 'Saisissez une adresse e-mail valide.';

  @override
  String contactLength(int min, int max) {
    return 'Entre $min et $max caractères.';
  }

  @override
  String get contactSend => 'Envoyer';

  @override
  String get contactSentTitle => 'Demande envoyée';

  @override
  String get contactSentBody => 'Gardez ce numéro pour suivre votre demande :';

  @override
  String get contactSeeMine => 'Voir mes demandes';

  @override
  String get contactMineEmpty => 'Vous n’avez encore envoyé aucune demande.';

  @override
  String get contactStatusReceived => 'Reçue';

  @override
  String get contactStatusInProgress => 'En cours';

  @override
  String get contactStatusAnswered => 'Répondue';

  @override
  String get contactStatusClosed => 'Clôturée';

  @override
  String get contactStatusRejected => 'Rejetée';

  @override
  String contactDue(String date) {
    return 'Réponse attendue avant le $date';
  }

  @override
  String get contactAnswer => 'Réponse de l’Office';

  @override
  String get contactRejectReason => 'Motif communiqué par l’Office';

  @override
  String get errorFeatureOff => 'Cette fonction n\'est pas encore disponible.';

  @override
  String get errorAlreadyLinked => 'Vous êtes déjà lié(e) à cette personne.';

  @override
  String get errorOwnInvitation =>
      'C\'est votre propre code : donnez-le à l\'autre personne.';

  @override
  String get errorTooManyLinks =>
      'Vous avez atteint le nombre maximal de contacts liés.';

  @override
  String get errorTooManyInvitations =>
      'Trop d\'invitations en cours. Utilisez-en une ou attendez qu\'elle expire.';

  @override
  String get errorNoLinkedContact =>
      'Aucun contact lié à alerter dans l\'application.';

  @override
  String get errorCheckActive =>
      'Une vérification de sécurité est déjà en cours.';

  @override
  String get errorHistoryOff => 'L\'historique des positions est désactivé.';

  @override
  String get errorDurationTooLong => 'Cette durée dépasse le maximum autorisé.';

  @override
  String get safetyTitle => 'Sécurité personnelle';

  @override
  String get safetySettingsHint =>
      'Contacts d’urgence, message SOS, fiche médicale';

  @override
  String get safetyIntro =>
      'Préparez qui prévenir et quoi envoyer s’il vous arrive quelque chose. Vos contacts, votre message et votre fiche médicale restent sur ce téléphone.';

  @override
  String get safetySendSos => 'Envoyer mon message SOS';

  @override
  String get safetySomeone => 'Un proche';

  @override
  String get safetyDelete => 'Supprimer';

  @override
  String get safetyEdit => 'Modifier';

  @override
  String get safetyCopy => 'Copier';

  @override
  String get safetyCopied => 'Copié.';

  @override
  String get safetyDone => 'Terminé';

  @override
  String get safetySaved => 'Enregistré.';

  @override
  String get safetyBySms => 'SMS';

  @override
  String safetyAccuracy(int meters) {
    return '± $meters m';
  }

  @override
  String safetyMinutes(int minutes) {
    return '$minutes min';
  }

  @override
  String safetyHours(int hours) {
    return '$hours h';
  }

  @override
  String safetyHoursMinutes(int hours, int minutes) {
    return '$hours h $minutes min';
  }

  @override
  String get safetyContactsTitle => 'Contacts d’urgence';

  @override
  String safetyContactsCount(int count) {
    return 'Contacts : $count';
  }

  @override
  String get safetyContactsIntro =>
      'Jusqu’à 10 personnes qui reçoivent votre message SOS par SMS ou WhatsApp.';

  @override
  String get safetyContactsPrivacy =>
      'Gardés sur ce téléphone uniquement. L’application ne lit ni n’envoie jamais votre répertoire : vous choisissez chaque numéro.';

  @override
  String safetyContactsFull(int max) {
    return 'Vous avez atteint $max contacts.';
  }

  @override
  String get safetyContactsEmpty => 'Aucun contact d’urgence pour l’instant.';

  @override
  String get safetyContactAdd => 'Ajouter un contact';

  @override
  String get safetyContactPick => 'Choisir dans mes contacts';

  @override
  String get safetyContactPickHint =>
      'Seul le numéro choisi arrive dans l’application.';

  @override
  String get safetyContactType => 'Saisir un numéro';

  @override
  String get safetyContactTitle => 'Contact d’urgence';

  @override
  String get safetyContactName => 'Nom';

  @override
  String get safetyContactNameRequired => 'Saisissez un nom.';

  @override
  String get safetyContactPhone => 'Numéro de téléphone';

  @override
  String get safetyContactExists => 'Ce numéro est déjà dans votre liste.';

  @override
  String get safetyContactLinked => 'Lié : reçoit l’alerte dans l’application';

  @override
  String get safetyContactGroups => 'Groupes';

  @override
  String safetyContactDeleteTitle(String name) {
    return 'Supprimer $name ?';
  }

  @override
  String get safetyGroupsTitle => 'Groupes';

  @override
  String get safetyGroupsEmpty =>
      'Les groupes permettent de prévenir seulement certaines personnes (famille, voisins…).';

  @override
  String get safetyGroupAdd => 'Nouveau groupe';

  @override
  String get safetyGroupName => 'Nom du groupe';

  @override
  String get safetyGroupNameHint => 'Famille, voisins, travail…';

  @override
  String safetyGroupDeleteTitle(String name) {
    return 'Supprimer le groupe $name ?';
  }

  @override
  String get safetyGroupDeleteBody => 'Les contacts restent dans votre liste.';

  @override
  String get safetyMessageTitle => 'Message SOS';

  @override
  String get safetyMessageHint => 'Votre texte, et les 5 secondes pour annuler';

  @override
  String get safetyMessageText => 'Votre message';

  @override
  String get safetyMessageAdded =>
      'L’application ajoute le lien de votre position, sa précision, l’heure et le niveau de batterie.';

  @override
  String get safetyCancelWindow => '5 secondes pour annuler';

  @override
  String get safetyCancelWindowHint =>
      'Évite un envoi par erreur. Désactivez-le pour envoyer tout de suite.';

  @override
  String get safetyPreview => 'Aperçu';

  @override
  String get sosDefaultTemplate => 'J’ai besoin d’aide. Voici ma position.';

  @override
  String get sosLabelPosition => 'Position';

  @override
  String get sosLabelAccuracy => 'Précision';

  @override
  String get sosLabelTime => 'Heure';

  @override
  String get sosLabelBattery => 'Batterie';

  @override
  String get sosLabelNoPosition => 'Position indisponible.';

  @override
  String get safetySendIntro =>
      'Vos contacts reçoivent votre message avec votre position. Les contacts liés sont alertés dans l’application ; l’application SMS s’ouvre avec tous les numéros et vous appuyez sur Envoyer.';

  @override
  String get safetyNoContacts =>
      'Ajoutez d’abord au moins un contact d’urgence.';

  @override
  String get safetySendTo => 'Envoyer à';

  @override
  String safetySendToAll(int count) {
    return 'Tout le monde ($count)';
  }

  @override
  String safetySendChannels(int count) {
    return 'Contacts liés alertés dans l’application : $count. Puis SMS, puis WhatsApp.';
  }

  @override
  String get safetySendSmsOnly =>
      'Sans compte, le message part uniquement par SMS et WhatsApp.';

  @override
  String get safetySendNow => 'Envoyer maintenant';

  @override
  String safetySendingIn(int seconds) {
    return 'Envoi dans $seconds s…';
  }

  @override
  String get safetySending => 'Récupération de la position et envoi…';

  @override
  String safetySentApp(int count) {
    return 'Alerte reçue dans l’application par $count contact(s) lié(s).';
  }

  @override
  String get safetySentAppFailed =>
      'L’alerte dans l’application n’a pas pu partir (pas de réseau ?). Le SMS s’est quand même ouvert.';

  @override
  String safetySentSms(int count) {
    return 'SMS prêt pour $count numéro(s) : appuyez sur Envoyer dans l’application SMS.';
  }

  @override
  String get safetyWhatsApp => 'Aussi par WhatsApp';

  @override
  String get safetyWhatsAppChoose =>
      'Choisir une discussion ou un groupe WhatsApp';

  @override
  String get safetyLinkedTitle => 'Contacts liés';

  @override
  String safetyLinkedCount(int count) {
    return 'Liés : $count';
  }

  @override
  String get safetyLinkedIntro =>
      'Un proche qui utilise aussi e-Himaya peut être lié à vous. Votre message SOS sonne alors sur son téléphone, même en mode silencieux.';

  @override
  String get safetyLinkedNeedsAccount =>
      'Les liens nécessitent un compte e-Himaya sur les deux téléphones.';

  @override
  String get safetyLinkedEmpty => 'Personne n’est encore lié.';

  @override
  String get safetyLinkedPrivacy =>
      'Une personne liée voit votre prénom, votre numéro et vos alertes. Chacun peut supprimer le lien à tout moment.';

  @override
  String get safetyLinkedDone => 'Vous êtes maintenant liés.';

  @override
  String safetyLinkedPush(String name) {
    return 'Vous êtes maintenant lié(e) à $name.';
  }

  @override
  String get safetyInvite => 'Inviter';

  @override
  String get safetyInviteTitle => 'Votre code d’invitation';

  @override
  String get safetyInviteBody =>
      'Donnez ce code à la personne. Elle le saisit dans e-Himaya, Sécurité personnelle, Contacts liés.';

  @override
  String safetyInviteExpires(String time) {
    return 'Valable jusqu’à $time, une seule fois.';
  }

  @override
  String safetyInviteText(String code) {
    return 'Liez-vous à moi dans e-Himaya pour qu’on puisse s’alerter en cas d’urgence. Mon code : $code';
  }

  @override
  String get safetyEnterCode => 'Saisir un code';

  @override
  String get safetyCodeInvalid => 'Ce code est faux, déjà utilisé ou expiré.';

  @override
  String get safetyLinkConfirmTitle => 'Se lier à cette personne ?';

  @override
  String safetyLinkConfirmBody(String who) {
    return '$who recevra vos alertes et vous recevrez les siennes.';
  }

  @override
  String get safetyLinkAccept => 'Lier';

  @override
  String get safetyUnlink => 'Supprimer le lien';

  @override
  String safetyUnlinkTitle(String name) {
    return 'Supprimer le lien avec $name ?';
  }

  @override
  String get safetyUnlinkBody =>
      'Aucun de vous ne recevra plus les alertes de l’autre.';

  @override
  String get safetyAlertTitle => 'Alerte de détresse';

  @override
  String safetyAlertFrom(String name) {
    return '$name a besoin d’aide';
  }

  @override
  String safetyAlertCheckFrom(String name) {
    return '$name n’a pas confirmé être en sécurité';
  }

  @override
  String get safetyAlertMine => 'Votre alerte';

  @override
  String safetyAlertAt(String time) {
    return 'Envoyée à $time';
  }

  @override
  String safetyAlertBattery(int level) {
    return 'batterie $level %';
  }

  @override
  String safetyAlertSeenBy(int seen, int total) {
    return 'Ouverte par $seen sur $total';
  }

  @override
  String get safetyAlertNoPosition => 'Aucune position n’a été envoyée.';

  @override
  String safetyAlertLive(String time) {
    return 'Position en direct, mise à jour à $time';
  }

  @override
  String safetyAlertPositionAt(String time) {
    return 'Position à $time';
  }

  @override
  String safetyAlertCall(String name) {
    return 'Appeler $name';
  }

  @override
  String get safetyAlertRoute => 'Itinéraire';

  @override
  String get safetyAlertReportHint =>
      'S’il ou elle est en danger, appelez la Protection civile et donnez la position ci-dessus.';

  @override
  String get safetyAlertCall198 => 'Appeler le 198 pour lui ou elle';

  @override
  String get safetyAlertReport => 'Le signaler dans l’application';

  @override
  String get safetyLiveTitle => 'Position en direct';

  @override
  String get safetyLiveHint =>
      'Un lien qui montre où vous êtes, pour une durée limitée';

  @override
  String get safetyLiveRunning => 'Votre position est partagée';

  @override
  String get safetyLiveIntro =>
      'Créez un lien qui montre votre position pendant vos déplacements. Il s’arrête tout seul à la fin, ou quand vous appuyez sur Arrêter. Qui a le lien voit le point sur une carte, pas votre nom.';

  @override
  String get safetyLiveNeedsAccount =>
      'La position en direct nécessite un compte e-Himaya.';

  @override
  String get safetyLiveFor => 'Partager pendant';

  @override
  String get safetyLiveStart => 'Commencer le partage';

  @override
  String get safetyLiveStop => 'Arrêter le partage';

  @override
  String get safetyLivePrivacy =>
      'Les positions sont effacées 24 heures après la fin du partage. Une notification reste visible pendant le partage.';

  @override
  String safetyLiveLeft(String duration) {
    return 'Encore $duration';
  }

  @override
  String safetyLiveLastSent(String time) {
    return 'dernier envoi à $time';
  }

  @override
  String safetyLiveShareText(String link) {
    return 'Suivez ma position en direct : $link';
  }

  @override
  String get safetyLiveSmsContacts => 'SMS à mes contacts';

  @override
  String get safetyLiveNoticeTitle => 'e-Himaya : position partagée';

  @override
  String get safetyLiveNoticeText =>
      'Votre position est envoyée pendant le partage ou la vérification.';

  @override
  String get safetyCheckTitle => 'Vérification de sécurité';

  @override
  String get safetyCheckHint =>
      'Contacts liés alertés si vous ne confirmez pas à temps';

  @override
  String get safetyCheckRunning => 'Une vérification est en cours';

  @override
  String get safetyCheckIntro =>
      'Sortie seul(e), marche de nuit, trajet ? Fixez une heure. Si vous n’avez pas appuyé sur « Je vais bien » à temps, vos contacts liés reçoivent une alerte avec votre dernière position, même si votre téléphone est éteint. La Protection civile n’est pas alertée.';

  @override
  String get safetyCheckNeedsAccount =>
      'La vérification nécessite un compte e-Himaya et des contacts liés.';

  @override
  String get safetyCheckNoLinks =>
      'Liez d’abord au moins un contact : l’alerte part vers les contacts liés.';

  @override
  String get safetyCheckIn => 'Confirmer dans';

  @override
  String get safetyCheckMessage => 'Message pour vos contacts';

  @override
  String get safetyCheckMessageHint =>
      'Je n’ai pas confirmé être bien arrivé(e).';

  @override
  String get safetyCheckStart => 'Lancer la vérification';

  @override
  String get safetyCheckPrivacy =>
      'Rappels 10 minutes et 1 minute avant. La vérification et sa position sont effacées 7 jours après la fin.';

  @override
  String safetyCheckDue(String time) {
    return 'À confirmer avant $time';
  }

  @override
  String safetyCheckContacts(int count) {
    return 'contacts liés : $count';
  }

  @override
  String get safetyCheckOk => 'Je vais bien';

  @override
  String safetyCheckExtend(int minutes) {
    return 'Ajouter $minutes minutes';
  }

  @override
  String get safetyCheckFired => 'Vos contacts ont été alertés';

  @override
  String get safetyCheckFiredHint =>
      'Vous n’avez pas confirmé à temps. Si tout va bien, dites-le-leur ; sinon envoyez votre message SOS.';

  @override
  String get safetyCheckReminder10 =>
      'Votre vérification se termine dans 10 minutes. Ouvrez e-Himaya pour confirmer.';

  @override
  String get safetyCheckReminder1 =>
      'Plus qu’une minute : confirmez maintenant ou vos contacts seront alertés.';

  @override
  String get safetyTestTitle => 'Autotest';

  @override
  String get safetyTestHint =>
      'Vérifier que tout fonctionne, sans rien envoyer';

  @override
  String get safetyTestIntro =>
      'Vérifie ce téléphone : son d’alarme, position, réseau, notifications et batterie.';

  @override
  String get safetyTestAlarm => 'Faire sonner l’alarme';

  @override
  String get safetyTestAlarmTitle => 'Test : alerte de détresse';

  @override
  String get safetyTestAlarmBody =>
      'Voici le son d’une alerte d’un contact lié. Rien n’a été envoyé.';

  @override
  String get safetyTestAlarmSent => 'Alarme de test affichée.';

  @override
  String get safetyTestRunning => 'Vérification…';

  @override
  String get safetyTestNotificationsOn => 'Notifications autorisées';

  @override
  String get safetyTestNotificationsOff =>
      'Notifications bloquées : les alertes ne vous parviennent pas';

  @override
  String get safetyTestCriticalOn =>
      'Les alertes sonnent même en mode silencieux';

  @override
  String get safetyTestCriticalOff =>
      'Les alertes ne sonnent pas en mode silencieux';

  @override
  String get safetyTestCriticalFix => 'Activer';

  @override
  String get safetyTestDnd => 'Ne pas déranger est activé en ce moment';

  @override
  String get safetyTestOnline => 'Réseau disponible';

  @override
  String get safetyTestOffline =>
      'Pas de réseau : seuls les SMS et appels fonctionnent';

  @override
  String get safetyTestPosition => 'Position trouvée';

  @override
  String get safetyTestNoPosition =>
      'Pas de position : activez la localisation';

  @override
  String safetyTestBattery(int level) {
    return 'Batterie $level %';
  }

  @override
  String get safetyTestBatteryUnknown => 'Niveau de batterie inconnu';

  @override
  String get safetyTestPowerSave =>
      'Économiseur de batterie activé : les alertes peuvent arriver en retard';

  @override
  String safetyTestContacts(int contacts, int links) {
    return 'Contacts d’urgence : $contacts · liés : $links';
  }

  @override
  String get safetyTestAgain => 'Refaire le test';

  @override
  String get safetyTestNothingSent =>
      'Rien n’est envoyé à personne pendant l’autotest.';

  @override
  String get safetyRecentTitle => 'Alertes récentes';

  @override
  String get safetyRecentReceived => 'Reçues (dernières 24 heures)';

  @override
  String get safetyRecentSentTitle => 'Envoyées depuis ce téléphone';

  @override
  String get safetyRecentClear => 'Effacer';

  @override
  String get safetyRecentEmpty => 'Rien pour l’instant.';

  @override
  String get safetyRecentSos => 'Message SOS';

  @override
  String get safetyRecentSent => 'envoyé';

  @override
  String get safetyRecentCancelled => 'annulé';

  @override
  String get safetyRecentOk => 'terminé';

  @override
  String get safetyRecentFailed => 'non envoyé';

  @override
  String safetyRecentRecipients(int count) {
    return '$count destinataire(s)';
  }

  @override
  String get safetyChannelApp => 'Alerte dans l\'application';

  @override
  String get safetyRecentPrivacy => 'Cette liste reste sur ce téléphone.';

  @override
  String get safetyMedicalTitle => 'Fiche médicale';

  @override
  String get safetyMedicalHint =>
      'Informations utiles aux secours, sur ce téléphone uniquement';

  @override
  String get safetyMedicalSaved => 'Enregistrée sur ce téléphone';

  @override
  String get medicalConsentTitle => 'Avant de commencer';

  @override
  String get medicalConsentBody =>
      'Votre fiche médicale contient des données de santé. Elle reste chiffrée sur ce téléphone. Elle n’est envoyée à la Protection civile qu’avec un signalement pour lequel vous cochez « Joindre ma fiche médicale », puis effacée 30 jours après la clôture du signalement. Vous pouvez la modifier ou la supprimer à tout moment. Tous les champs sont facultatifs.';

  @override
  String get medicalConsentCheck =>
      'J’accepte de garder ma fiche médicale sur ce téléphone dans ces conditions';

  @override
  String get medicalCreate => 'Créer ma fiche médicale';

  @override
  String get medicalIntro =>
      'Remplissez seulement ce que vous voulez. Gardée chiffrée sur ce téléphone.';

  @override
  String get medicalSex => 'Sexe';

  @override
  String get medicalSexFemale => 'Femme';

  @override
  String get medicalSexMale => 'Homme';

  @override
  String get medicalNotSaid => 'Non renseigné';

  @override
  String get medicalBirthDate => 'Date de naissance';

  @override
  String get medicalBloodGroup => 'Groupe sanguin';

  @override
  String get medicalAllergies => 'Allergies';

  @override
  String get medicalConditions => 'Maladies chroniques';

  @override
  String get medicalMedications => 'Médicaments habituels';

  @override
  String get medicalOther => 'Autre (grossesse, appareil, handicap…)';

  @override
  String get medicalTreatmentCard => 'Numéro de carte de soins';

  @override
  String get medicalContactName => 'Personne à prévenir';

  @override
  String get medicalContactPhone => 'Son numéro de téléphone';

  @override
  String get medicalContact => 'À prévenir';

  @override
  String get medicalLock => 'Demander le verrouillage du téléphone';

  @override
  String get medicalLockHint =>
      'Votre code, schéma ou empreinte avant d’ouvrir la fiche.';

  @override
  String get medicalLocked => 'Votre fiche médicale est verrouillée.';

  @override
  String get medicalUnlock => 'Déverrouiller';

  @override
  String get medicalUnlockHint =>
      'Confirmez que c’est vous pour ouvrir la fiche médicale.';

  @override
  String get medicalNoPhoneLock =>
      'Ce téléphone n’a pas de verrouillage d’écran : la fiche ne peut pas être verrouillée.';

  @override
  String get medicalForRescuer => 'Montrer aux secours';

  @override
  String get medicalCopy => 'Copier en texte';

  @override
  String get medicalEmpty => 'La fiche médicale est vide.';

  @override
  String get medicalAttachHint =>
      'Dans un signalement, cochez « Joindre ma fiche médicale » pour l’envoyer avec ce signalement seulement.';

  @override
  String get medicalDelete => 'Supprimer ma fiche médicale';

  @override
  String get medicalDeleteTitle => 'Supprimer la fiche médicale ?';

  @override
  String get medicalDeleteBody =>
      'Elle est effacée de ce téléphone. Les copies déjà jointes à des signalements sont effacées 30 jours après leur clôture.';

  @override
  String get medicalDeleted => 'Fiche médicale supprimée.';

  @override
  String get reportAttachMedical =>
      'Joindre ma fiche médicale à ce signalement';

  @override
  String get reportAttachMedicalHint =>
      'La salle des opérations ne lit que votre carte d’urgence. Le reste est verrouillé sur votre téléphone pour les médecins de la Protection civile de la région et le comité médical ; chaque ouverture est enregistrée et visible dans votre application.';

  @override
  String get safetyHistoryTitle => 'Historique des positions (72 h)';

  @override
  String get safetyHistoryOn => 'Activé';

  @override
  String get safetyHistoryOff => 'Désactivé';

  @override
  String get safetyHistoryNotice =>
      'Si vous disparaissez, la Protection civile peut voir où était votre téléphone pendant les 72 dernières heures. Elle ne le consulte que pour un signalement qu’elle traite, avec un motif, et vous êtes prévenu(e). Chaque position est effacée après 72 heures, et toutes d’un coup quand vous désactivez.';

  @override
  String get safetyHistoryUnavailable => 'Pas encore disponible.';

  @override
  String get safetyHistoryConsent =>
      'J’accepte que mes positions soient gardées 72 heures dans ces conditions';

  @override
  String get safetyHistoryTurnOn => 'Activer';

  @override
  String get safetyHistoryTurnOff => 'Désactiver et effacer';

  @override
  String safetyHistoryUntil(String time) {
    return 'Jusqu’à $time';
  }

  @override
  String get safetyHistoryViewedTitle =>
      'Votre historique de positions a été consulté';

  @override
  String get safetyHistoryViewedBody =>
      'La Protection civile l’a consulté pour un signalement. Ouvrez e-Himaya pour en savoir plus.';

  @override
  String get doctorTitle => 'Espace médecins';

  @override
  String get doctorIntro =>
      'Vous êtes médecin ? Déclarez-vous pour recevoir les dossiers médicaux joints aux signalements, verrouillés et lisibles uniquement par les médecins vérifiés. La Protection civile vérifie votre numéro d\'inscription avant tout dossier.';

  @override
  String get doctorChoose => 'Choisissez votre statut';

  @override
  String get doctorKindVolunteer => 'Médecin volontaire';

  @override
  String get doctorKindVolunteerHelp =>
      'Médecin spécialiste qui accepte de recevoir des dossiers médicaux pour donner son avis, quand un confrère les lui adresse.';

  @override
  String get doctorKindCivilProtection => 'Médecin de la Protection civile';

  @override
  String get doctorKindCivilProtectionHelp =>
      'Médecin de la Protection civile : reçoit les dossiers médicaux des signalements de son gouvernorat et les adresse aux spécialistes.';

  @override
  String get doctorApply => 'S\'inscrire comme médecin';

  @override
  String get doctorKind => 'Statut';

  @override
  String get doctorSpecialties => 'Spécialités (1 à 4)';

  @override
  String get doctorSpecialtiesRequired => 'Choisissez de 1 à 4 spécialités.';

  @override
  String get doctorLicence => 'N° d\'inscription au Conseil de l\'Ordre';

  @override
  String get doctorNumberInvalid =>
      'De 3 à 30 caractères : chiffres, lettres latines, - et /.';

  @override
  String get doctorWorkplace => 'Lieu d\'exercice (établissement)';

  @override
  String get doctorGouvernorat => 'Gouvernorat du lieu d\'exercice';

  @override
  String get doctorGouvernoratHelp =>
      'Elle détermine votre groupe de médecins.';

  @override
  String get doctorCpUnit => 'Unité ou direction régionale';

  @override
  String get doctorCpStaffNo => 'Matricule';

  @override
  String get doctorTermsTitle => 'Conditions du statut de médecin';

  @override
  String get doctorTermsBody =>
      'Les dossiers médicaux sont confidentiels : ils ne s\'ouvrent que pour secourir la personne, ne se copient ni ne se partagent hors du système, et chaque ouverture est enregistrée. Un avis donné à distance est consultatif et ne remplace pas l\'examen. La Protection civile peut suspendre votre statut en cas de manquement.';

  @override
  String get doctorTermsAccept => 'J\'ai lu et j\'accepte ces conditions';

  @override
  String get doctorTermsRequired => 'Vous devez accepter les conditions.';

  @override
  String get doctorRecheckNote =>
      'Changer de statut, de spécialités, de numéros ou de gouvernorat renvoie votre demande en vérification.';

  @override
  String get doctorSubmit => 'Envoyer pour vérification';

  @override
  String get doctorSubmitted =>
      'Demande envoyée. La Protection civile va vérifier votre numéro d\'inscription.';

  @override
  String get doctorHelpPending =>
      'Votre demande est en cours de vérification. Aucun dossier médical avant la vérification.';

  @override
  String get doctorHelpApproved =>
      'Votre statut est vérifié : vous faites partie du groupe de médecins de votre gouvernorat.';

  @override
  String get doctorHelpRejected =>
      'Votre demande n\'a pas été retenue. Vous pouvez la corriger et la renvoyer.';

  @override
  String get doctorHelpSuspended =>
      'Votre statut est suspendu : vous ne recevez plus de dossiers médicaux.';

  @override
  String get doctorHelpWithdrawn =>
      'Vous avez renoncé au statut de médecin ; vos numéros sont supprimés.';

  @override
  String get doctorAvailable => 'Disponible pour les demandes';

  @override
  String doctorAvailableUntil(String time) {
    return 'Disponible jusqu\'à $time';
  }

  @override
  String doctorCommitteeMember(String date) {
    return 'Membre du comité médical jusqu\'au $date';
  }

  @override
  String get doctorCommitteeHelp =>
      'Nommé(e) par l\'administrateur système. Depuis ce compte, vous consulterez les dossiers médicaux et les avis des spécialistes de tous les gouvernorats. Chaque ouverture demande un motif et est journalisée ; le citoyen voit « Comité médical », pas votre nom.';

  @override
  String get doctorAvailableHelp =>
      'Les médecins disponibles apparaissent en premier dans la liste. La disponibilité s\'arrête seule après 8 heures.';

  @override
  String get doctorAvailableBadge => 'Disponible';

  @override
  String get medicalCardTitle => 'Carte d’urgence';

  @override
  String get medicalCardHint =>
      'Ce que vous cochez reste lisible par la salle des opérations et les secouristes. Les autres champs sont verrouillés pour les médecins seulement.';

  @override
  String get errorDoctorKeyMissing => 'Créez d’abord votre clé personnelle.';

  @override
  String get errorNotCommitteeMember =>
      'Vous n’êtes plus membre du comité médical.';

  @override
  String get errorReasonRequired => 'Indiquez un motif.';

  @override
  String get doctorKeyTitle => 'Ma clé personnelle';

  @override
  String get doctorKeyCreateHelp =>
      'Les dossiers médicaux sont verrouillés pour vous avec une clé protégée par un code que vous choisissez. Nous ne connaissons pas votre code et ne pouvons pas le récupérer.';

  @override
  String get doctorKeyReady => 'Votre clé est prête sur ce téléphone.';

  @override
  String get doctorKeyRestoreHelp =>
      'Votre clé n’est pas sur ce téléphone. Saisissez votre code pour la récupérer.';

  @override
  String get doctorKeyCreate => 'Créer ma clé';

  @override
  String get doctorKeyRestore => 'Récupérer ma clé';

  @override
  String get doctorKeyForgot => 'J’ai oublié mon code';

  @override
  String get doctorKeyResetWarning =>
      'Une nouvelle clé sera créée. Les dossiers reçus avec l’ancienne ne pourront plus être ouverts, sauf si un confrère vous les transmet à nouveau.';

  @override
  String get doctorKeyNew => 'Nouvelle clé';

  @override
  String get doctorKeyChooseCode => 'Choisissez votre code';

  @override
  String get doctorKeyEnterCode => 'Saisissez votre code';

  @override
  String get doctorKeyCodeHint =>
      'De 6 à 12 chiffres. Gardez-le bien : il ne peut pas être récupéré.';

  @override
  String get doctorKeyCode => 'Code';

  @override
  String get doctorKeyCodeAgain => 'Confirmez le code';

  @override
  String get doctorKeyCodeInvalid => 'Le code compte de 6 à 12 chiffres.';

  @override
  String get doctorKeyCodeMismatch => 'Les deux codes diffèrent.';

  @override
  String get doctorKeyWrongCode => 'Code incorrect.';

  @override
  String get doctorFiles => 'Dossiers médicaux';

  @override
  String get doctorFilesEmpty => 'Aucun dossier médical pour l’instant.';

  @override
  String get doctorFileViaGouvernorat => 'Votre gouvernorat';

  @override
  String get doctorFileViaCommittee => 'Comité médical';

  @override
  String get doctorFileViaReferral => 'Transmis par un confrère';

  @override
  String get doctorFileReasonTitle => 'Motif de l’ouverture';

  @override
  String get doctorFileReasonHint =>
      'Le motif est enregistré. Le citoyen voit « Comité médical », pas votre nom.';

  @override
  String get doctorFileOpen => 'Ouvrir';

  @override
  String get doctorFileConfidential =>
      'Dossier confidentiel : ne le copiez pas, ne le partagez pas. Ouvert sur ce téléphone seulement, et l’ouverture est enregistrée.';

  @override
  String get doctorFileCannotOpen =>
      'Impossible d’ouvrir le dossier avec votre clé.';

  @override
  String get doctorDirectory => 'Annuaire des médecins';

  @override
  String get doctorSpecialty => 'Spécialité';

  @override
  String get doctorRegion => 'Région';

  @override
  String get doctorAllSpecialties => 'Toutes les spécialités';

  @override
  String get doctorAllGouvernorats => 'Tous les gouvernorats';

  @override
  String get doctorDirectoryEmpty => 'Aucun médecin vérifié pour ces critères.';

  @override
  String get doctorEdit => 'Modifier mes informations';

  @override
  String get doctorWithdraw => 'Renoncer au statut de médecin';

  @override
  String get doctorWithdrawConfirm =>
      'Votre numéro d\'inscription sera supprimé et vous ne recevrez plus de dossiers. Vous pourrez vous réinscrire.';

  @override
  String get doctorJoinTitle => 'Vous êtes médecin ?';

  @override
  String get doctorJoinBody =>
      'Inscrivez-vous comme médecin volontaire ou de la Protection civile.';

  @override
  String get errorNotDoctor => 'Vous n\'êtes pas inscrit comme médecin.';

  @override
  String get errorDoctorNotApproved =>
      'Votre statut de médecin n\'est pas encore vérifié.';

  @override
  String get errorCpDetailsRequired =>
      'Indiquez l\'unité et le matricule du médecin de la Protection civile.';

  @override
  String get errorUnknownTermsVersion =>
      'Les conditions ont changé. Mettez l\'application à jour puis réessayez.';

  @override
  String get specialtyGeneralPractice => 'Médecine générale';

  @override
  String get specialtyEmergencyMedicine => 'Médecine d\'urgence';

  @override
  String get specialtyAnesthesiaIcu => 'Anesthésie-réanimation';

  @override
  String get specialtyCardiology => 'Cardiologie';

  @override
  String get specialtyPulmonology => 'Pneumologie';

  @override
  String get specialtyNeurology => 'Neurologie';

  @override
  String get specialtyPediatrics => 'Pédiatrie';

  @override
  String get specialtyObstetricsGynecology => 'Gynécologie-obstétrique';

  @override
  String get specialtyInternalMedicine => 'Médecine interne';

  @override
  String get specialtyEndocrinology => 'Endocrinologie-diabétologie';

  @override
  String get specialtyNephrology => 'Néphrologie';

  @override
  String get specialtyGastroenterology => 'Gastro-entérologie';

  @override
  String get specialtyAllergyImmunology => 'Allergologie-immunologie';

  @override
  String get specialtyInfectiousDiseases => 'Maladies infectieuses';

  @override
  String get specialtyDermatologyBurns => 'Dermatologie et brûlures';

  @override
  String get specialtyOrthopedics => 'Orthopédie-traumatologie';

  @override
  String get specialtyGeneralSurgery => 'Chirurgie générale';

  @override
  String get specialtyPsychiatry => 'Psychiatrie';

  @override
  String get specialtyToxicology => 'Toxicologie';

  @override
  String get specialtyOphthalmology => 'Ophtalmologie';

  @override
  String get specialtyEnt => 'ORL';

  @override
  String get doctorRefer => 'Adresser à un spécialiste';

  @override
  String get doctorReferTitle => 'Adresser le dossier';

  @override
  String get doctorReferHint =>
      'La clé du dossier est verrouillée sur votre téléphone pour chaque médecin choisi ; le serveur ne la voit pas. Cinq adressages au plus par dossier.';

  @override
  String get doctorReferPickSpecialty => 'Choisissez d’abord la spécialité.';

  @override
  String get doctorReferNoKey => 'N’a pas encore créé sa clé';

  @override
  String get doctorReferReason => 'Motif de l’adressage';

  @override
  String get doctorReferSend => 'Adresser';

  @override
  String get doctorReferDone =>
      'Dossier adressé. Le médecin reçoit une notification sans contenu.';

  @override
  String get doctorReferrals => 'Adressages';

  @override
  String get doctorReferralsMine => 'Adressé par vous';

  @override
  String get doctorOpinions => 'Avis médicaux';

  @override
  String get doctorOpinionsEmpty => 'Aucun avis pour l’instant.';

  @override
  String get doctorOpinionWrite => 'Rédiger un avis';

  @override
  String get doctorOpinionHint =>
      'Avis consultatif verrouillé sur votre téléphone pour les médecins du gouvernorat et du comité qui détiennent le dossier, et pour celui qui vous l’a adressé.';

  @override
  String get doctorOpinionSend => 'Envoyer l’avis';

  @override
  String get doctorOpinionSent => 'Avis envoyé, verrouillé.';

  @override
  String get doctorOpinionMine => 'Votre avis';

  @override
  String get doctorOpinionCannotOpen =>
      'Impossible d’ouvrir cet avis avec votre clé.';

  @override
  String get doctorPendingTitle => 'Dossiers en attente pour un nouveau membre';

  @override
  String get doctorPendingShare => 'Verrouiller pour lui';

  @override
  String get doctorPendingReasonHint =>
      'Votre téléphone ouvre chaque dossier pour en verrouiller la clé pour le nouveau membre. Chaque ouverture est enregistrée avec le motif.';

  @override
  String get doctorPendingDone =>
      'Les dossiers sont accessibles au nouveau membre.';

  @override
  String get medicalOpeningsTitle => 'Qui a consulté mon dossier médical';

  @override
  String get medicalOpeningsEmpty =>
      'Personne n’a consulté la partie verrouillée de votre dossier.';

  @override
  String get medicalOpeningsNote =>
      'Seule la qualité est affichée, sans le nom des médecins.';

  @override
  String get medicalOpeningCommittee => 'Le comité médical';

  @override
  String get medicalOpeningOpened => 'A consulté le dossier';

  @override
  String get pushMedicalReferralTitle => 'Un dossier médical vous est adressé';

  @override
  String get pushMedicalReferralBody => 'Ouvrez-le dans l’espace médecin.';

  @override
  String get pushMedicalOpinionTitle => 'Nouvel avis médical';

  @override
  String get pushMedicalOpinionBody =>
      'Avis d’un spécialiste sur un dossier que vous suivez. Ouvrez-le dans l’espace médecin.';

  @override
  String get errorTooManyReferrals =>
      'Le dossier a atteint le nombre maximal d’adressages (5).';

  @override
  String get errorAlreadyHoldsFile =>
      'Un des médecins choisis détient déjà le dossier.';

  @override
  String get errorReferralNotAllowed =>
      'Un spécialiste ne peut pas adresser le dossier à son tour.';

  @override
  String get errorRecipientsChanged =>
      'La liste des destinataires a changé. Réessayez.';

  @override
  String get errorInvalidRecipient =>
      'Le dossier ne peut pas être verrouillé pour ce médecin.';

  @override
  String doctorPendingBody(int count, String name) {
    return '$count élément(s) pour $name';
  }

  @override
  String doctorOpinionBy(String specialty) {
    return 'Médecin spécialiste : $specialty';
  }

  @override
  String medicalOpeningCp(String gouvernorat) {
    return 'Médecin de la Protection civile, gouvernorat de $gouvernorat';
  }

  @override
  String medicalOpeningSpecialist(String specialty, String workplace) {
    return 'Médecin spécialiste : $specialty, $workplace';
  }

  @override
  String medicalOpeningReferral(String specialty) {
    return 'Votre dossier a été adressé à un spécialiste en $specialty';
  }

  @override
  String medicalOpeningsCount(int count) {
    return 'Qui a consulté mon dossier médical ($count)';
  }

  @override
  String get envBannerDevelopment =>
      '[SIM] Environnement de développement : toutes les données sont fictives';

  @override
  String get envBannerPilot => '[SIM] Environnement pilote : données de test';

  @override
  String get envBannerTraining =>
      '[SIM] Exercice : données fictives, pas de vrais signalements';

  @override
  String get orgReadiness => 'Préparation';

  @override
  String orgReadinessMissing(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count exigences manquantes',
      one: '1 exigence manquante',
    );
    return '$_temp0';
  }

  @override
  String get orgReadinessDone => 'Toutes les exigences sont remplies';

  @override
  String get orgMissingTitle => 'Exigences manquantes';

  @override
  String get orgSectionsTitle => 'Rubriques';

  @override
  String get orgSectionCard => 'Fiche';

  @override
  String get orgSectionEquipment => 'Équipements et maintenance';

  @override
  String get orgSectionHazmat => 'Matières dangereuses';

  @override
  String get orgSectionEvacuation => 'Évacuation';

  @override
  String get orgSectionReports => 'Signalements';

  @override
  String get orgSectionCertificates => 'Certificats';

  @override
  String get orgSectionMembers => 'Membres et rôles';

  @override
  String get orgSectionPortal => 'Portail';

  @override
  String get orgReportAs => 'Signaler pour l’établissement';

  @override
  String get orgPendingNote =>
      'En cours d’examen : le signalement au nom de l’établissement sera possible après validation par l’Office.';

  @override
  String get orgRegister => 'Enregistrer un établissement';

  @override
  String orgRegisterStep(int current, int total) {
    return 'Étape $current sur $total';
  }

  @override
  String get orgRegisterKindTitle =>
      'Quel est le type de votre établissement ?';

  @override
  String get orgRegisterIdentityTitle => 'Identifiant et contact';

  @override
  String get orgRegisterLocationTitle => 'Emplacement et bâtiment';

  @override
  String get orgRegisterReviewTitle => 'Vérification';

  @override
  String get orgName => 'Nom de l’établissement';

  @override
  String get orgIdentifierType => 'Type d’identifiant';

  @override
  String get orgIdentifierMf => 'Matricule fiscal';

  @override
  String get orgIdentifierRne => 'Registre national des entreprises';

  @override
  String get orgIdentifier => 'Identifiant';

  @override
  String get orgManagerName => 'Responsable : nom complet';

  @override
  String get orgManagerPhone => 'Responsable : téléphone';

  @override
  String get orgContactEmail => 'E-mail de l’établissement';

  @override
  String get orgUseMyLocation => 'Utiliser ma position';

  @override
  String orgLocationSet(String lat, String lon) {
    return 'Position : $lat, $lon';
  }

  @override
  String get orgLocationUnavailable =>
      'Position indisponible. Activez la localisation puis réessayez.';

  @override
  String get orgLocationRequired =>
      'Indiquez l’emplacement de l’établissement.';

  @override
  String get orgReceivesPublic => 'Reçoit du public';

  @override
  String get orgFloors => 'Étages';

  @override
  String get orgHeight => 'Hauteur (m)';

  @override
  String get orgNext => 'Suivant';

  @override
  String get orgBack => 'Retour';

  @override
  String get orgSubmit => 'Envoyer l’enregistrement';

  @override
  String get orgRegisteredTitle => 'Enregistrement envoyé';

  @override
  String get orgRegisteredBody =>
      'L’établissement reste « en cours d’examen » jusqu’à sa validation par l’Office.';

  @override
  String get orgOpenInstitution => 'Ouvrir « Mon établissement »';

  @override
  String get orgInvalidIdentifier =>
      'Identifiant invalide : 7 chiffres et une lettre.';

  @override
  String get orgInvalidPhone =>
      'Téléphone : 8 chiffres, ou +216 suivi de 8 chiffres.';

  @override
  String get orgInvalidNumber => 'Saisissez un nombre entier dans les limites.';

  @override
  String get orgInvalidEmail => 'E-mail invalide.';

  @override
  String get orgEmailNotVerified =>
      'Confirmez votre e-mail avant d’enregistrer un établissement.';

  @override
  String get orgIdentifierTaken => 'Cet identifiant est déjà enregistré.';

  @override
  String get orgKindFieldsTitle => 'Propre au type';

  @override
  String get orgKindFieldsSim =>
      'Liste de travail [SIM] en attente de validation par l’Office';

  @override
  String get orgKindFieldsEmpty => 'Aucun champ propre à ce type.';

  @override
  String get orgCardTabIdentity => 'Identité';

  @override
  String get orgCardTabBuilding => 'Bâtiment';

  @override
  String get orgEdit => 'Modifier';

  @override
  String get orgSave => 'Enregistrer';

  @override
  String get orgCancel => 'Annuler';

  @override
  String get orgSaved => 'Enregistré.';

  @override
  String get orgVersionConflict =>
      'La fiche a été modifiée entre-temps. Rechargez puis réessayez.';

  @override
  String get orgYes => 'Oui';

  @override
  String get orgNo => 'Non';

  @override
  String get orgNotSet => 'Non renseigné';

  @override
  String get orgEquipmentEmpty => 'Aucun équipement enregistré.';

  @override
  String orgEquipmentCount(int count) {
    return 'Nombre : $count';
  }

  @override
  String get orgMaintenanceOk => 'Maintenance à jour';

  @override
  String get orgMaintenanceDueSoon => 'Maintenance bientôt due';

  @override
  String get orgMaintenanceOverdue => 'Maintenance en retard';

  @override
  String get orgMaintenanceUnknown => 'Pas de date de maintenance';

  @override
  String orgMaintenanceNext(String date) {
    return 'Prochaine maintenance : $date';
  }

  @override
  String get orgLogMaintenance => 'Noter une maintenance';

  @override
  String get orgMaintenanceLogged => 'Maintenance notée.';

  @override
  String get orgEvacuationEmpty =>
      'Aucun point sur la carte. Les points s’ajoutent sur le portail.';

  @override
  String get orgCertificatesEmpty => 'Aucun certificat pour l’instant.';

  @override
  String orgCertificateValidUntil(String date) {
    return 'Valable jusqu’au $date';
  }

  @override
  String get orgMembersEmpty => 'Aucun membre.';

  @override
  String get orgInvite => 'Inviter un membre';

  @override
  String get orgInviteEmail => 'E-mail';

  @override
  String get orgInviteRole => 'Rôle';

  @override
  String get orgInviteSend => 'Envoyer l’invitation';

  @override
  String orgInviteSent(String email) {
    return 'Invitation envoyée à $email.';
  }

  @override
  String get orgAdminOnly => 'Réservé à l’administrateur.';

  @override
  String get orgKindHealth => 'Santé';

  @override
  String get orgKindEnergy => 'Énergie et carburants';

  @override
  String get orgKindTourism => 'Tourisme';

  @override
  String get orgKindEducation => 'Éducation';

  @override
  String get orgKindSocialCare => 'Action sociale';

  @override
  String get orgKindPublicAdmin => 'Administration publique';

  @override
  String get orgKindCultureSport => 'Culture et sport';

  @override
  String get orgKindCommercial => 'Commerce';

  @override
  String get orgKindTransport => 'Transport';

  @override
  String get orgKindReligious => 'Culte';

  @override
  String get kindFieldReceptionPhone => 'Numéro d\'accueil';

  @override
  String get kindFieldBeds => 'Lits';

  @override
  String get kindFieldIcu => 'Réanimation';

  @override
  String get kindFieldOxygenHours => 'Réserve d\'oxygène (heures)';

  @override
  String get kindFieldGenerator => 'Groupe électrogène';

  @override
  String get kindFieldHelipad => 'Hélisurface';

  @override
  String get kindFieldNonAmbulatory => 'Personnes non mobiles';

  @override
  String get kindFieldWorkersPerShift => 'Ouvriers par poste';

  @override
  String get kindFieldSelfFireFighting => 'Moyens propres d\'extinction';

  @override
  String get kindFieldTanks => 'Réservoirs';

  @override
  String get kindFieldFuelTypes => 'Types de carburant';

  @override
  String get kindFieldStorageM3 => 'Stockage (m³)';

  @override
  String get kindFieldShutoffValves => 'Vannes de coupure';

  @override
  String get kindFieldRooms => 'Chambres';

  @override
  String get kindFieldGuestLanguages => 'Langues des clients';

  @override
  String get kindFieldPoolOrBeach => 'Piscine ou plage';

  @override
  String get kindFieldOccupancyPct => 'Taux d\'occupation (%)';

  @override
  String get kindFieldStudents => 'Élèves';

  @override
  String get kindFieldAgeRange => 'Tranche d\'âge';

  @override
  String get kindFieldBoarding => 'Internat';

  @override
  String get kindFieldStudentsSpecialNeeds => 'Élèves à besoins spécifiques';

  @override
  String get kindFieldResidents => 'Résidents';

  @override
  String get kindFieldNightWatch => 'Veille de nuit';

  @override
  String get kindFieldStaff => 'Agents';

  @override
  String get kindFieldArchive => 'Archives';

  @override
  String get kindFieldSeatedCapacity => 'Places assises';

  @override
  String get kindFieldStands => 'Tribunes';

  @override
  String get kindFieldShops => 'Boutiques';

  @override
  String get kindFieldUndergroundParking => 'Parking souterrain';

  @override
  String get kindFieldDailyPassengers => 'Voyageurs par jour';

  @override
  String get kindFieldEmergencyExits => 'Issues de secours';

  @override
  String get kindFieldPeakTimes => 'Heures d\'affluence';

  @override
  String get orgVisibilityPublic => 'Public';

  @override
  String get orgVisibilityOrgOffice => 'Établissement et Office';

  @override
  String get orgVisibilityIncident => 'Lors d\'un signalement proche';

  @override
  String get orgReqSafetyFile => 'Dossier de sécurité (enregistré)';

  @override
  String get orgReqSafetyPlan => 'Plan de sécurité (enregistré)';

  @override
  String get orgReqSafetyTeam =>
      'Équipe de sécurité : un représentant et au moins un membre';

  @override
  String get orgReqTraining =>
      'Chaque membre de l’équipe a une date de formation, aucune expirée';

  @override
  String get orgReqHazmatSds =>
      'Une fiche de données de sécurité pour chaque matière dangereuse';

  @override
  String get orgReqEquipment =>
      'Au moins un équipement, aucun en retard de maintenance';

  @override
  String get orgReqEvacuationPoints =>
      'Au moins un point d’évacuation sur la carte';

  @override
  String get orgEquipExtinguisher => 'Extincteur';

  @override
  String get orgEquipFireHoseReel => 'Robinet d’incendie armé';

  @override
  String get orgEquipSprinkler => 'Sprinkler';

  @override
  String get orgEquipSmokeDetector => 'Détecteur de fumée';

  @override
  String get orgEquipAlarmPanel => 'Centrale d’alarme';

  @override
  String get orgEquipEmergencyLighting => 'Éclairage de sécurité';

  @override
  String get orgEquipFireDoor => 'Porte coupe-feu';

  @override
  String get orgEquipOther => 'Autre';

  @override
  String get orgFeatureEvacuationPoint =>
      'Point d’évacuation et de rassemblement';

  @override
  String get orgFeatureWaterPoint => 'Point d’eau';

  @override
  String get orgFeatureAlarm => 'Alarme';

  @override
  String get orgRoleAdmin => 'Administrateur';

  @override
  String get orgRoleEditor => 'Éditeur';

  @override
  String get orgRoleMember => 'Membre';

  @override
  String get orgCertDraft => 'Brouillon';

  @override
  String get orgCertSubmitted => 'Soumis';

  @override
  String get orgCertApproved => 'Approuvé';

  @override
  String get orgCertRejected => 'Rejeté';

  @override
  String get orgCertRevoked => 'Révoqué';

  @override
  String get orgAlertTrainingExpired =>
      'Formation expirée dans l’équipe de sécurité';

  @override
  String get orgAlertTrainingExpiring =>
      'Formation bientôt expirée dans l’équipe de sécurité';

  @override
  String get orgAlertMaintenanceOverdue => 'Maintenance d’équipement en retard';

  @override
  String get orgAlertMaintenanceDueSoon =>
      'Maintenance d’équipement bientôt due';

  @override
  String get orgKindLabelTitle => 'Type';

  @override
  String get orgSectionMessages => 'Messages du bureau';

  @override
  String get orgSectionActivities => 'Exercices et événements';

  @override
  String get orgSectionAwareness => 'Sensibilisation';

  @override
  String orgMessagesPending(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count messages du bureau attendent votre accusé de lecture',
      one: '1 message du bureau attend votre accusé de lecture',
    );
    return '$_temp0';
  }

  @override
  String get orgMessagesPendingHint => 'Ouvrez-les et confirmez leur lecture.';

  @override
  String get orgMessagesEmpty => 'Aucun message du bureau pour l’instant.';

  @override
  String get orgMessageAck => 'J’en ai pris connaissance';

  @override
  String get orgMessageWaiting => 'Accusé de lecture demandé';

  @override
  String orgMessageAcked(String date) {
    return 'Lecture confirmée le $date';
  }

  @override
  String get orgMessageAckDone => 'Le bureau sait que vous l’avez lu.';

  @override
  String get orgMessageAckEditors =>
      'Un éditeur ou un administrateur de l’établissement confirme la lecture.';

  @override
  String get orgAwarenessEmpty =>
      'Pas encore de conseils de sensibilisation pour votre type d’établissement.';

  @override
  String get orgAwarenessIntro =>
      'Conseils préparés par le bureau pour les établissements de votre type.';

  @override
  String get orgActivitiesEmpty => 'Aucun exercice ni événement enregistré.';

  @override
  String get orgActivityDrill => 'Exercice';

  @override
  String get orgActivityEvent => 'Événement public';

  @override
  String get orgActivityAdd => 'Ajouter un exercice ou un événement';

  @override
  String get orgActivityHint =>
      'Un exercice s’enregistre une fois réalisé ; un événement public se déclare à l’avance pour que le bureau se prépare.';

  @override
  String get orgActivityTitle => 'Titre';

  @override
  String get orgActivityTitleRequired => 'Saisissez un titre.';

  @override
  String get orgActivityStarts => 'Date';

  @override
  String get orgActivityEnds => 'Date de fin (facultative)';

  @override
  String get orgActivityParticipants => 'Participants (facultatif)';

  @override
  String orgActivityParticipantsCount(int count) {
    return '$count participants';
  }

  @override
  String get orgActivityNotes => 'Notes (facultatives)';

  @override
  String get orgActivityDelete => 'Supprimer';

  @override
  String orgActivityDeleteConfirm(String title) {
    return 'Supprimer « $title » ?';
  }

  @override
  String get orgActivityDeleted => 'Supprimé.';

  @override
  String get orgMaintenanceSheetTitle => 'Noter une maintenance';

  @override
  String get orgMaintenanceDate => 'Réalisée le';

  @override
  String get orgMaintenanceNote => 'Note (facultative)';

  @override
  String get orgMaintenancePhoto => 'Prendre une photo';

  @override
  String get orgMaintenancePhotoRetake => 'Reprendre';

  @override
  String get orgMaintenancePhotoReady => 'Photo jointe';

  @override
  String get orgMaintenancePhotoUnsupported => 'Photos JPEG ou PNG uniquement.';

  @override
  String get orgMaintenancePhotoTooLarge => 'La photo dépasse 10 Mo.';

  @override
  String get orgMaintenancePhotoFailed =>
      'La photo n’a pas pu être envoyée ; la maintenance n’a pas été notée.';

  @override
  String get orgMaintenanceSave => 'Enregistrer';

  @override
  String get orgMaintenanceHistory => 'Journal de maintenance';

  @override
  String get orgMaintenanceHistoryEmpty => 'Aucune maintenance notée.';

  @override
  String get orgMaintenancePhotoStored => 'Photo conservée';

  @override
  String get orgMaintenancePhotoChecking => 'Photo en vérification';

  @override
  String get errorAckNotRequired =>
      'Ce message ne demande pas d’accusé de lecture.';

  @override
  String get errorDrillInFuture =>
      'Un exercice s’enregistre une fois réalisé : choisissez aujourd’hui ou une date passée.';

  @override
  String get errorInvalidDates =>
      'La date de fin doit suivre la date de début.';

  @override
  String get errorMaintenanceInFuture =>
      'Une maintenance ne peut pas être datée dans le futur.';

  @override
  String get errorInvalidDocument =>
      'La photo n’est pas valable pour cette maintenance.';

  @override
  String get orgAlertCertificateExpiring =>
      'Le certificat de sécurité arrive bientôt à échéance';

  @override
  String get orgAlertCertificateExpired => 'Le certificat de sécurité a expiré';

  @override
  String get orgAlertCertificateNeedsUpdate =>
      'Le certificat de sécurité est à mettre à jour';

  @override
  String get orgCertNeedsUpdate => 'À mettre à jour';

  @override
  String orgCertNeedsUpdateBody(String sections) {
    return 'Changé depuis l’approbation : $sections. Générez un nouveau certificat sur le portail.';
  }

  @override
  String get orgCertUpToDate => 'Conforme à l’établissement';

  @override
  String get orgCertStamped => 'Cacheté';

  @override
  String get orgCertSectionIdentity => 'Identité';

  @override
  String get orgCertSectionBuilding => 'Bâtiment';

  @override
  String get orgCertSectionClassification => 'Classement';

  @override
  String get orgCertSectionHazmat => 'Matières dangereuses';

  @override
  String get orgCertSectionDocuments => 'Documents';

  @override
  String get orgCertSectionSafetyTeam => 'Équipe de sécurité';

  @override
  String get orgCertSectionEvacuation => 'Évacuation';

  @override
  String get orgSectionRecords => 'Rapports et procès-verbaux';

  @override
  String get orgRecordsHint =>
      'Tout ce que l’Office a consigné sur l’établissement : procès-verbaux de visite, réserves et délais, certificats, exercices et rapport annuel. Les demandes et les réponses se font sur le portail.';

  @override
  String get orgRecordsVisits => 'Visites de prévention';

  @override
  String get orgRecordsVisitsEmpty =>
      'Aucune visite de prévention pour l’instant.';

  @override
  String get orgVisitOriginRequest => 'Demandée par l’établissement';

  @override
  String get orgVisitOriginOffice => 'Programmée par l’Office';

  @override
  String get orgVisitStatusRequested => 'Demandée';

  @override
  String get orgVisitStatusScheduled => 'Programmée';

  @override
  String get orgVisitStatusInspected => 'Inspectée, décision en attente';

  @override
  String get orgVisitStatusDecided => 'Décidée';

  @override
  String get orgVisitStatusCancelled => 'Annulée';

  @override
  String get orgVisitDecisionApproved => 'Avis favorable';

  @override
  String get orgVisitDecisionReservations => 'Avis favorable avec réserves';

  @override
  String get orgVisitDecisionRefused => 'Avis défavorable';

  @override
  String orgVisitOn(String date) {
    return 'Visite le $date';
  }

  @override
  String orgVisitInspector(String name) {
    return 'Inspecteur : $name';
  }

  @override
  String orgVisitComparison(int conform, int nonconform, int notChecked) {
    return 'Comparaison : $conform conformes · $nonconform non conformes · $notChecked non vérifiés';
  }

  @override
  String orgVisitReason(String reason) {
    return 'Motif : $reason';
  }

  @override
  String get orgVisitReport => 'Procès-verbal (PDF)';

  @override
  String get orgCertificatePdf => 'Certificat (PDF)';

  @override
  String get orgPdfUnavailable => 'Le document n’a pas pu être ouvert.';

  @override
  String get orgRecordsReservations => 'Réserves et délais';

  @override
  String get orgRecordsReservationsEmpty => 'Aucune réserve à lever.';

  @override
  String orgReservationDue(String date) {
    return 'À lever avant le $date';
  }

  @override
  String get orgReservationOpen => 'Ouverte';

  @override
  String get orgReservationResponded =>
      'Réponse envoyée, en attente de l’Office';

  @override
  String get orgReservationOverdue => 'En retard';

  @override
  String get orgReservationLifted => 'Levée';

  @override
  String get orgCertKindSafety => 'Certificat de sécurité';

  @override
  String get orgCertKindPrevention => 'Certificat de prévention';

  @override
  String get orgCertPreventionSim => '[SIM] Modèle en attente de l’Office';

  @override
  String get orgRecordsDrills => 'Comptes rendus d’exercices';

  @override
  String get orgRecordsDrillsEmpty => 'Aucun exercice enregistré cette année.';

  @override
  String get orgRecordsAnnual => 'Rapport annuel';

  @override
  String get orgRecordsYear => 'Année';

  @override
  String orgAnnualDrills(int count, int participants) {
    return '$count exercice(s), $participants participant(s)';
  }

  @override
  String orgAnnualEvents(int count) {
    return '$count événement(s) public(s)';
  }

  @override
  String orgAnnualMaintenance(int count) {
    return '$count opération(s) de maintenance';
  }

  @override
  String orgAnnualTraining(int valid, int expiring, int expired) {
    return 'Formations : $valid valides · $expiring à renouveler · $expired expirées';
  }

  @override
  String orgAnnualVisits(int count) {
    return '$count visite(s) de prévention';
  }

  @override
  String orgAnnualReservations(int opened, int lifted, int overdue) {
    return 'Réserves : $opened émises · $lifted levées · $overdue en retard';
  }

  @override
  String orgAnnualCertificates(int count, int stamps) {
    return '$count certificat(s), $stamps visa(s)';
  }

  @override
  String orgAnnualReports(int count) {
    return '$count signalement(s) envoyé(s) par l’établissement';
  }

  @override
  String get orgRecordsReminders => 'Rappels';

  @override
  String get orgRecordsRemindersEmpty => 'Rien à faire pour l’instant.';

  @override
  String get orgAlertVisitScheduled =>
      'Une visite de prévention est programmée';

  @override
  String get orgAlertReservationDueSoon => 'Une réserve arrive à échéance';

  @override
  String get orgAlertReservationOverdue => 'Une réserve est en retard';

  @override
  String get orgAlertPreventionExpiring =>
      'Le certificat de prévention expire bientôt';

  @override
  String get orgAlertPreventionExpired =>
      'Le certificat de prévention a expiré';

  @override
  String get listenAction => 'Écouter';

  @override
  String get listenStop => 'Arrêter la lecture';

  @override
  String get listenNoVoice =>
      'Aucune voix pour cette langue sur votre téléphone. Installez-la dans les réglages du téléphone : Accessibilité, puis « Synthèse vocale ».';

  @override
  String get listenFailed => 'Lecture vocale impossible.';

  @override
  String get a11yTitle => 'Accessibilité';

  @override
  String get a11ySubtitle =>
      'Lecture vocale et flashs pour les personnes sourdes';

  @override
  String get a11yUrgentSection =>
      'Quand une alerte urgente arrive, application ouverte';

  @override
  String get a11yScreenFlash => 'Flash de l’écran';

  @override
  String get a11yScreenFlashHelp => 'Trois flashs rouges, un par seconde';

  @override
  String get a11yTorchFlash => 'Flash de la lampe';

  @override
  String get a11yTorchFlashHelp => 'Trois flashs, un par seconde';

  @override
  String get a11yTorchUnavailable => 'Pas de lampe sur ce téléphone';

  @override
  String get a11yReadAlerts => 'Lire l’alerte à voix haute';

  @override
  String get a11yReadAlertsHelp =>
      'Le titre et le texte, dans la langue de l’application';

  @override
  String get a11yTry => 'Essayer';

  @override
  String get a11yTrySample =>
      'Alerte d’essai d’e-Himaya. Il n’y a aucun danger.';

  @override
  String get a11yTryNothing => 'Choisissez au moins un moyen.';

  @override
  String get a11yAlwaysNote =>
      'La notification urgente vibre toujours (long-court-long) et allume le voyant. Application fermée, activez « Notifications flash » dans les réglages d’accessibilité du téléphone s’ils existent.';

  @override
  String get a11yPhoneSection => 'Dans les réglages du téléphone';

  @override
  String get a11yPhoneNote =>
      'La taille du texte et le lecteur d’écran (TalkBack ou VoiceOver) se règlent dans le téléphone ; l’application les suit jusqu’à 200 %. Les guides, conseils et alertes ont un bouton « Écouter ».';

  @override
  String get a11ySimpleSection => 'Mode simplifié';

  @override
  String get a11ySimpleMode => 'Mode simplifié';

  @override
  String get a11ySimpleModeHelp =>
      'Un accueil à cinq grands boutons, en mots simples, à portée du pouce.';

  @override
  String get simpleCall198 => 'Appeler la Protection civile 198';

  @override
  String get simpleReport => 'Signaler un danger';

  @override
  String get simpleSosMessage => 'Prévenir mes proches';

  @override
  String get simpleWhatToDo => 'Que faire ?';

  @override
  String get simpleAlerts => 'Alertes';

  @override
  String get simpleSosHint =>
      'Urgence : appuyez longuement sur le bouton rouge.';

  @override
  String get simpleShowAll => 'Afficher toutes les options';

  @override
  String get rateTitle => 'Évaluer l\'application';

  @override
  String get rateSubtitle => 'Votre avis améliore l\'application';

  @override
  String get rateQuestion => 'Que pensez-vous de l\'application ?';

  @override
  String rateStar(int count) {
    return '$count sur 5';
  }

  @override
  String get rateRemark => 'Remarque (facultative)';

  @override
  String get rateSend => 'Envoyer';

  @override
  String get rateChooseStars => 'Choisissez un nombre d\'étoiles.';

  @override
  String get rateThanks => 'Merci, votre évaluation est envoyée.';

  @override
  String get rateContactNote =>
      'Besoin d\'une réponse ? Utilisez « Contactez-nous ».';

  @override
  String get introReplayTitle => 'Visite guidée';

  @override
  String get introReplaySubtitle => 'Les cinq cartes du premier lancement';

  @override
  String get institutionRegister => 'Inscrire mon établissement';

  @override
  String get emailConfirmTitle => 'E-mail professionnel';

  @override
  String get emailConfirmBody =>
      'Pour inscrire un établissement, il faut un e-mail confirmé. Nous y envoyons un code à 6 chiffres.';

  @override
  String get emailField => 'E-mail';

  @override
  String get emailSendCode => 'Envoyer le code';

  @override
  String emailCodeSent(String email) {
    return 'Code envoyé à $email. Valable 10 minutes.';
  }

  @override
  String get emailCodeField => 'Code';

  @override
  String get emailVerify => 'Confirmer';

  @override
  String emailConfirmed(String email) {
    return 'E-mail confirmé : $email';
  }

  @override
  String get emailChange => 'Changer d\'e-mail';

  @override
  String get emailCodeInvalid => 'Code incorrect.';

  @override
  String get emailCodeExpired => 'Le code a expiré. Demandez-en un nouveau.';

  @override
  String get staffAppTitle => 'e-Himaya Intervention terrain';

  @override
  String get staffSignInTitle => 'Connexion du chef d\'agrès';

  @override
  String get staffSignInBody =>
      'Vous vous connectez dans le navigateur du téléphone avec votre compte professionnel et votre second facteur. Aucun mot de passe n\'est saisi dans cette application.';

  @override
  String get staffSignIn => 'Se connecter';

  @override
  String get staffCodeIntro =>
      'Vérifiez que la page de connexion affiche ce code :';

  @override
  String staffCodeSemantics(String code) {
    return 'Code de connexion $code';
  }

  @override
  String get staffOpenSignInPage => 'Ouvrir la page de connexion';

  @override
  String get staffWaitingSignIn => 'En attente de la connexion…';

  @override
  String get staffSignInRefused =>
      'Connexion refusée. Vérifiez que votre compte a le rôle de chef d\'agrès.';

  @override
  String get staffSignInExpired => 'Le code a expiré. Reconnectez-vous.';

  @override
  String get staffWiped =>
      'Ce téléphone a été retiré des téléphones des chefs d\'agrès. Ses données ont été effacées.';

  @override
  String get staffPinWiped =>
      'Cinq codes erronés : les données du téléphone ont été effacées. Reconnectez-vous.';

  @override
  String get staffOffline =>
      'Pas de connexion avec la salle des opérations. Vous voyez la dernière copie.';

  @override
  String get staffPinCreate => 'Choisissez un code à 6 chiffres';

  @override
  String get staffPinConfirm => 'Saisissez à nouveau le code';

  @override
  String get staffPinEnter => 'Saisissez votre code';

  @override
  String get staffPinHelp =>
      'Il est demandé après 5 minutes hors de l\'application. Cinq codes erronés effacent le téléphone.';

  @override
  String get staffPinLabel => 'Code';

  @override
  String get staffPinMismatch => 'Les deux codes diffèrent. Recommencez.';

  @override
  String staffPinWrong(int left) {
    return 'Code erroné. $left essais restants.';
  }

  @override
  String get staffSignOut => 'Se déconnecter et effacer';

  @override
  String get staffShiftTitle => 'Prise de garde';

  @override
  String staffHello(String name) {
    return 'Bonjour $name';
  }

  @override
  String get staffChooseVehicle => 'Votre engin';

  @override
  String get staffNoVehicles =>
      'Aucun engin dans votre gouvernorat. Contactez la salle des opérations.';

  @override
  String get staffVehicleTaken => 'déjà en garde';

  @override
  String get staffCrewSize => 'Équipage à bord';

  @override
  String staffCrewCount(int count) {
    return '$count agents';
  }

  @override
  String get staffLess => 'Moins';

  @override
  String get staffMore => 'Plus';

  @override
  String get staffCrewNames => 'Noms de l\'équipage';

  @override
  String get staffOptional => 'Facultatif';

  @override
  String get staffStartShift => 'Commencer la garde';

  @override
  String get staffEndShift => 'Terminer la garde';

  @override
  String get staffEndShiftConfirm =>
      'L\'engin ne recevra plus de missions sur ce téléphone.';

  @override
  String get staffOnShift => 'En garde';

  @override
  String get staffActiveMissions => 'Missions';

  @override
  String get staffRecentMissions => 'Terminées ces dernières heures';

  @override
  String get staffNoMission =>
      'Aucune mission. Le téléphone sonne quand la salle engage l\'engin.';

  @override
  String get staffNewMission => 'Nouvelle mission';

  @override
  String get staffOrder => 'Ordre';

  @override
  String get staffAcknowledge => 'Reçu';

  @override
  String get staffMissionGone => 'Cette mission n\'est plus sur l\'engin.';

  @override
  String get staffStatusOrdered => 'Engagée';

  @override
  String get staffStatusEnRoute => 'En route';

  @override
  String get staffStatusOnScene => 'Sur place';

  @override
  String get staffStatusReleased => 'Libérée';

  @override
  String get staffStatusCancelled => 'Annulée';

  @override
  String staffNearScene(int meters) {
    return 'Vous êtes à $meters m de l\'intervention. Arrivés ?';
  }

  @override
  String get staffSeverity => 'Gravité';

  @override
  String get staffSeverity1 => '1 · Mineure';

  @override
  String get staffSeverity2 => '2 · Modérée';

  @override
  String get staffSeverity3 => '3 · Grave';

  @override
  String get staffSeverity4 => '4 · Critique';

  @override
  String get staffCrewDanger => 'Danger pour l\'équipage';

  @override
  String get staffSend => 'Envoyer';

  @override
  String get staffDeceased => 'Décédés';

  @override
  String get staffRescued => 'Rescapés';

  @override
  String get staffTrapped => 'Bloqués';

  @override
  String get staffAddTransport => 'Évacuer une victime';

  @override
  String get staffTriage => 'Triage';

  @override
  String get staffTriageRed => 'Rouge · immédiat';

  @override
  String get staffTriageYellow => 'Jaune · urgent';

  @override
  String get staffTriageGreen => 'Vert · léger';

  @override
  String get staffTriageBlack => 'Noir · décédé';

  @override
  String get staffAge => 'Âge';

  @override
  String get staffSex => 'Sexe';

  @override
  String get staffSexFemale => 'Femme';

  @override
  String get staffSexMale => 'Homme';

  @override
  String get staffUnknown => 'Inconnu';

  @override
  String get staffHospital => 'Hôpital';

  @override
  String get staffKindFireEngine => 'Fourgon incendie';

  @override
  String get staffKindWaterTanker => 'Camion-citerne';

  @override
  String get staffKindAmbulance => 'Ambulance';

  @override
  String get staffKindRescue => 'Véhicule de secours';

  @override
  String get staffKindHeavy => 'Engin lourd';

  @override
  String get staffKindDrone => 'Drone';

  @override
  String get staffKindExtinguisher => 'Grand extincteur';

  @override
  String get staffKindBoat => 'Embarcation';

  @override
  String get staffKindWaterBomber => 'Bombardier d\'eau';

  @override
  String get staffKindHelicopter => 'Hélicoptère';

  @override
  String get staffKindCommand => 'Poste de commandement';

  @override
  String get staffKindOther => 'Autre';

  @override
  String get staffErrVehicleTaken => 'Un autre chef tient déjà cet engin.';

  @override
  String get staffErrShiftOpen => 'Vous avez déjà une garde ouverte.';

  @override
  String get staffErrMissionActive =>
      'Une mission est en cours : terminez-la d\'abord.';

  @override
  String get staffErrNotOnScene => 'Signalez d\'abord l\'arrivée sur place.';

  @override
  String get staffErrNoShift => 'Aucune garde ouverte sur ce téléphone.';

  @override
  String get staffErrGeneric =>
      'La salle a refusé cette action. Réessayez ou appelez la salle.';

  @override
  String staffOnline(int seconds) {
    return 'Connecté · mis à jour il y a $seconds s';
  }

  @override
  String staffOnlineMinutes(int minutes) {
    return 'Connecté · mis à jour il y a $minutes min';
  }

  @override
  String get staffMission => 'Mission';

  @override
  String get staffHighPriority => 'Priorité haute';

  @override
  String get staffRoomNote => 'Note de la salle';

  @override
  String staffDistanceKm(String km) {
    return 'À $km km';
  }

  @override
  String get staffStepReceived => 'Mission reçue';

  @override
  String get staffStepLeft => 'Départ';

  @override
  String get staffStepOnTheWay => 'En route';

  @override
  String get staffStepArrived => 'Arrivés';

  @override
  String get staffStepOver => 'Intervention terminée';

  @override
  String get staffStepLeftScene => 'Départ des lieux';

  @override
  String get staffStepAtHospital => 'Arrivée à l\'hôpital';

  @override
  String get staffStepAvailable => 'Disponibles sur le retour';

  @override
  String get staffStepBackAtUnit => 'Retour à l\'unité';

  @override
  String get staffBackEndsMission =>
      'Le retour à l\'unité termine la mission et libère le véhicule.';

  @override
  String get staffRecordTitle => 'Équipage et ressources';

  @override
  String get staffRecordCrew => 'Agents engagés';

  @override
  String get staffRecordUsed => 'Ressources utilisées';

  @override
  String get staffRecordSend => 'Envoyer à la salle';

  @override
  String get staffUsedWater => 'Eau (m³)';

  @override
  String get staffUsedFoam => 'Émulseur (L)';

  @override
  String get staffUsedPowder => 'Poudre (kg)';

  @override
  String get staffUsedCo2 => 'CO₂ (kg)';

  @override
  String get staffUsedExtinguishers => 'Extincteurs utilisés';

  @override
  String get staffUsedOxygen => 'Oxygène (L)';

  @override
  String get staffUsedFuel => 'Carburant (L)';

  @override
  String get staffUsedSandbags => 'Sacs de sable';

  @override
  String get staffUsedAbsorbent => 'Absorbant (kg)';

  @override
  String get staffDamagesTitle =>
      'Dégâts : surfaces brûlées et pertes agricoles';

  @override
  String get staffDamagesHint =>
      'Forêts en hectares ; céréales en hectares, foin et paille en bottes.';

  @override
  String get staffDamageForest => 'Surface forestière brûlée';

  @override
  String get staffDamageAgri => 'Perte agricole';

  @override
  String get staffDamageAddForest => 'Ajouter une surface forestière';

  @override
  String get staffDamageAddAgri => 'Ajouter une perte agricole';

  @override
  String get staffDamagePlace => 'Lieu';

  @override
  String get staffDamageCrop => 'Culture ou fourrage';

  @override
  String get staffDamageValue => 'Quantité';

  @override
  String get staffDamageRemove => 'Retirer cette ligne';

  @override
  String get staffDamageHectare => 'hectares';

  @override
  String get staffDamageBale => 'bottes';

  @override
  String get staffDamageBag => 'sacs';

  @override
  String staffRecordAgents(int count) {
    return '$count agents';
  }

  @override
  String staffAwayFrom(int meters) {
    return 'Vous êtes à $meters m des lieux';
  }

  @override
  String get staffRoute => 'Itinéraire';

  @override
  String get staffRoom => 'Salle';

  @override
  String get staffReporter => 'Déclarant';

  @override
  String get staffAskBackup => 'Demander du renfort';

  @override
  String get staffAlertSent => 'Envoyé à la salle.';

  @override
  String staffAlertSeen(String time) {
    return 'Vu par la salle à $time';
  }

  @override
  String get staffAlertWaiting => 'En attente de la salle';

  @override
  String get staffAlertChoose => 'Touchez ce qui s\'applique, puis envoyez.';

  @override
  String get staffBackupFireEngine => 'Engin incendie';

  @override
  String get staffBackupAmbulance => 'Ambulance';

  @override
  String get staffBackupExtrication => 'Désincarcération';

  @override
  String get staffBackupLadder => 'Échelle';

  @override
  String get staffBackupWaterTanker => 'Citerne d\'eau';

  @override
  String get staffBackupHazmat => 'Matières dangereuses';

  @override
  String get staffBackupPolice => 'Sécurité';

  @override
  String get staffBackupHeavy => 'Engins lourds';

  @override
  String get staffBackupBoat => 'Embarcation de sauvetage';

  @override
  String get staffBackupDivers => 'Plongeurs';

  @override
  String get staffBackupWaterBomber => 'Bombardier d\'eau';

  @override
  String get staffBackupHelicopter => 'Hélicoptère';

  @override
  String get staffDangerFireSpread => 'Propagation du feu';

  @override
  String get staffDangerCollapse => 'Effondrement';

  @override
  String get staffDangerGas => 'Gaz ou matières dangereuses';

  @override
  String get staffDangerElectricity => 'Électricité';

  @override
  String get staffDangerViolence => 'Agression';

  @override
  String get staffDangerTraffic => 'Circulation';

  @override
  String get staffSituation => 'Rapport de situation';

  @override
  String get staffSituationDue => 'Premier rapport : moins de 30 secondes';

  @override
  String staffSituationLast(String time, String severity) {
    return 'Dernier rapport $time · $severity';
  }

  @override
  String get staffType => 'Type';

  @override
  String staffConfirmed(String type) {
    return 'Confirmé : $type';
  }

  @override
  String get staffDifferent => 'Différent';

  @override
  String get staffNeedBackup => 'Renfort nécessaire ?';

  @override
  String get staffNo => 'Non';

  @override
  String get staffYes => 'Oui';

  @override
  String get staffLiveCounts => 'Bilan en direct';

  @override
  String get staffInjuredLight => 'Blessé léger';

  @override
  String get staffInjuredSerious => 'Blessé grave';

  @override
  String get staffTransported => 'Évacués';

  @override
  String get staffAttachments => 'Pièces jointes';

  @override
  String get staffPhoto => 'Photo';

  @override
  String get staffVoice => 'Note vocale';

  @override
  String get staffText => 'Texte';

  @override
  String get staffSendReport => 'Envoyer le rapport';

  @override
  String get staffTransportTitle => 'Victimes évacuées (sans noms)';

  @override
  String staffTransportsCount(int count) {
    return 'Évacués ($count)';
  }

  @override
  String get staffHospitalOther => 'Autre';

  @override
  String get staffHospitalName => 'Nom de l\'hôpital';

  @override
  String get staffTimeAuto => 'L\'heure est enregistrée automatiquement.';

  @override
  String get staffSendNow => 'Envoyer maintenant';

  @override
  String get staffAgeUnder12 => 'Moins de 12';

  @override
  String get staffAge12 => '12–17';

  @override
  String get staffAge18 => '18–29';

  @override
  String get staffAge30 => '30–44';

  @override
  String get staffAge45 => '45–59';

  @override
  String get staffAge60 => '60 et plus';

  @override
  String get staffDetailedReport => 'Rapport détaillé';

  @override
  String get staffDetailedDue =>
      'Réponses par toucher, selon le modèle approuvé';

  @override
  String staffDetailedSent(String time, int version) {
    return 'Envoyé à $time · modèle v$version';
  }

  @override
  String staffTemplateVersion(int version) {
    return 'Modèle version $version';
  }

  @override
  String get staffNote => 'Note';

  @override
  String get staffNoteHint => '500 caractères au plus';

  @override
  String get staffRequired => 'Obligatoire';

  @override
  String get staffRecord => 'Enregistrer';

  @override
  String get staffRecordStop => 'Arrêter';

  @override
  String get staffRecordAgain => 'Réenregistrer';

  @override
  String get staffVoiceMax => '60 secondes au plus.';

  @override
  String get staffSent => 'Envoyé.';

  @override
  String get staffErrTooLarge => 'Le fichier est trop lourd.';

  @override
  String get staffErrTooMany => 'Cette mission a déjà 20 pièces jointes.';

  @override
  String get staffErrBadMedia => 'Ce type de fichier n\'est pas accepté.';

  @override
  String get staffErrTemplateChanged =>
      'Le modèle a changé : rouvrez le rapport.';

  @override
  String get staffSimTemplate =>
      '[SIM] Modèle d\'essai, jusqu\'à l\'approbation du Bureau';

  @override
  String get staffSimHospital => '[SIM]';

  @override
  String get staffHospitalBest => 'Le plus adapté';

  @override
  String get staffErNormal => 'Urgences normales';

  @override
  String get staffErSaturated => 'Urgences saturées';

  @override
  String get staffErClosed => 'Urgences fermées';

  @override
  String get staffErStale => 'non mis à jour';

  @override
  String get staffHospitalCrewDecides =>
      'Dans l\'axe de crise : état des urgences et le plus adapté. L\'équipe décide.';

  @override
  String get staffTriageGreenShort => 'Vert';

  @override
  String get staffTriageYellowShort => 'Jaune';

  @override
  String get staffTriageRedShort => 'Rouge';

  @override
  String get staffTriageBlackShort => 'Noir';

  @override
  String get staffTransportShort => 'Victimes évacuées';

  @override
  String get staffNoNames => 'sans noms';

  @override
  String get prevVisitsTitle => 'Visites de prévention';

  @override
  String get prevVisitsEmpty =>
      'Aucune visite programmée dans votre gouvernorat.';

  @override
  String get prevMine => 'À moi';

  @override
  String get prevTakenByOther => 'Prise par un autre inspecteur';

  @override
  String get prevOnPhone => 'Sur le téléphone';

  @override
  String prevScheduledOn(String date) {
    return 'Le $date';
  }

  @override
  String get prevNoDate => 'Sans date';

  @override
  String get prevTake => 'Je la prends';

  @override
  String get prevTakeHelp =>
      'La visite est gardée chiffrée sur votre téléphone : vous travaillez sur site même sans réseau.';

  @override
  String get prevStartGrid => 'Commencer l’inspection';

  @override
  String get prevContinueGrid => 'Continuer l’inspection';

  @override
  String get prevGridTitle => 'Grille d’inspection';

  @override
  String get prevSignTitle => 'Présents et signatures';

  @override
  String get prevDecisionTitle => 'Décision';

  @override
  String prevPending(int count) {
    return '$count en attente d’envoi';
  }

  @override
  String get prevSendNow => 'Envoyer maintenant';

  @override
  String get prevSavedOffline =>
      'Gardé sur le téléphone, envoyé au retour du réseau.';

  @override
  String prevDeclared(String value) {
    return 'Déclaré : $value';
  }

  @override
  String get prevAllConform => 'Tout conforme';

  @override
  String get prevObserved => 'Constaté';

  @override
  String get prevResultConform => 'Conforme';

  @override
  String get prevResultNonconform => 'Non conforme';

  @override
  String get prevResultNotChecked => 'Non vérifié';

  @override
  String get prevReasonMissing => 'Absent';

  @override
  String get prevReasonBroken => 'Hors service';

  @override
  String get prevReasonExpired => 'Périmé';

  @override
  String get prevReasonBlocked => 'Obstrué';

  @override
  String get prevReasonInsufficient => 'Insuffisant';

  @override
  String get prevReasonNotAsPlan => 'Non conforme au plan';

  @override
  String get prevNeedsDetail => 'Choisissez un motif ou corrigez le nombre';

  @override
  String get prevNoteOptional => 'Remarque (facultatif)';

  @override
  String get prevPhoto => 'Photo';

  @override
  String prevPhotos(int count) {
    return 'Photos : $count';
  }

  @override
  String get prevPhotoLimit => '20 photos au plus par visite.';

  @override
  String get prevGeneral => 'Photo générale';

  @override
  String prevSummary(int conform, int nonconform, int notChecked) {
    return '$conform conformes · $nonconform non conformes · $notChecked non vérifiés';
  }

  @override
  String prevSuggested(String decision) {
    return 'Décision suggérée : $decision';
  }

  @override
  String get prevNextSign => 'Suivant : signatures';

  @override
  String get prevAttendees => 'Présents';

  @override
  String get prevRepresentative => 'Représentant de l’établissement';

  @override
  String get prevRepresentativeName => 'Nom du représentant';

  @override
  String get prevRoleDirector => 'Directeur';

  @override
  String get prevRoleSafetyOfficer => 'Responsable sécurité';

  @override
  String get prevRoleManager => 'Gérant';

  @override
  String get prevRoleGuard => 'Agent de gardiennage';

  @override
  String get prevRoleTechnician => 'Technicien';

  @override
  String get prevSignInspector => 'Signature de l’inspecteur';

  @override
  String get prevSignRepresentative => 'Signature du représentant';

  @override
  String get prevSignHere => 'Signez ici avec le doigt';

  @override
  String get prevClear => 'Effacer';

  @override
  String get prevSigned => 'Signé';

  @override
  String get prevSignOff => 'Clore et envoyer l’inspection';

  @override
  String get prevSignMissing =>
      'Les deux signatures et le nom du représentant sont requis.';

  @override
  String prevDetailMissing(int count) {
    return 'Points non conformes sans motif : $count';
  }

  @override
  String get prevInspectionSent => 'Inspection envoyée, procès-verbal établi.';

  @override
  String get prevInspectionQueued =>
      'Inspection gardée, envoyée au retour du réseau.';

  @override
  String get prevValidFor => 'Valable';

  @override
  String prevYears(int years) {
    String _temp0 = intl.Intl.pluralLogic(
      years,
      locale: localeName,
      other: '$years ans',
      one: '1 an',
    );
    return '$_temp0';
  }

  @override
  String get prevReservations => 'Réserves';

  @override
  String get prevReservationsHelp =>
      'Proposées à partir des points non conformes ; retirez ce qui ne s’applique pas.';

  @override
  String get prevDueIn => 'Délai';

  @override
  String prevMonths(int months) {
    String _temp0 = intl.Intl.pluralLogic(
      months,
      locale: localeName,
      other: '$months mois',
      one: '1 mois',
    );
    return '$_temp0';
  }

  @override
  String get prevRefusalReason => 'Motif du refus';

  @override
  String get prevRefuseDanger => 'Danger grave pour les personnes';

  @override
  String get prevRefuseExits => 'Issues inutilisables';

  @override
  String get prevRefuseEquipment => 'Moyens de secours insuffisants';

  @override
  String get prevRefuseDocuments => 'Documents de sécurité absents';

  @override
  String get prevSendDecision => 'Envoyer la décision';

  @override
  String get prevDecisionSent => 'Décision envoyée.';

  @override
  String get prevDecisionQueued =>
      'Décision gardée, envoyée après l’inspection au retour du réseau.';

  @override
  String get prevDecisionAfterInspection =>
      'La décision vient après la clôture de l’inspection.';

  @override
  String prevCertificate(String code) {
    return 'Certificat $code';
  }

  @override
  String get prevErrTaken => 'Un autre inspecteur a pris cette visite.';

  @override
  String get prevErrTooManyPhotos => 'Cette visite a déjà 20 photos.';

  @override
  String get prevErrSignature => 'Signature invalide, signez à nouveau.';

  @override
  String get prevErrValidUntil => 'Durée de validité refusée.';

  @override
  String get prevErrState => 'L’état de la visite a changé au tableau de bord.';

  @override
  String get prevSectionEquipment => 'Équipements de sécurité';

  @override
  String get prevSectionSite => 'Constat sur site';

  @override
  String get prevSimGrid =>
      '[SIM] Points de constat : modèle en attente de la grille officielle de l’Office';

  @override
  String prevItemHazmat(int n) {
    return 'Matière dangereuse $n';
  }

  @override
  String get prevItemCapacity => 'Capacité d’accueil';

  @override
  String get prevItemFloors => 'Nombre d’étages';

  @override
  String get prevItemHeight => 'Hauteur (m)';

  @override
  String get prevItemAddress => 'Adresse';

  @override
  String get prevItemFamily => 'Famille';

  @override
  String get prevItemCategory => 'Catégorie';

  @override
  String get prevItemEvacuation => 'Points de rassemblement';

  @override
  String get prevItemRepresentative => 'Représentant de l’équipe';

  @override
  String get prevItemMembers => 'Membres de l’équipe';

  @override
  String get prevItemSafetyFile => 'Dossier de sécurité';

  @override
  String get prevItemSafetyPlan => 'Plan de sécurité';

  @override
  String get prevItemExits => 'Issues de secours dégagées';

  @override
  String get prevItemSignage => 'Signalisation';

  @override
  String get prevItemLighting => 'Éclairage de secours en état';

  @override
  String get prevItemAlarm => 'Essai de l’alarme';

  @override
  String get prevItemExtinguishers => 'Extincteurs accessibles';

  @override
  String get prevItemElectrical => 'Installations électriques';

  @override
  String get prevDeclaredNone => 'Rien';

  @override
  String get prevYes => 'Oui';

  @override
  String get prevNo => 'Non';

  @override
  String staffPending(int count) {
    return '$count en attente, envoyé dès le retour du réseau';
  }

  @override
  String get staffSendSms => 'Envoyer par SMS';

  @override
  String get staffSmsOpened =>
      'L\'application SMS est ouverte : appuyez sur Envoyer.';

  @override
  String get staffTrackingTitle => 'e-Himaya : mission en cours';

  @override
  String get staffTrackingText =>
      'La position du véhicule est transmise à la salle des opérations jusqu\'à la fin de la mission.';

  @override
  String get staffMissionChannel => 'Missions';

  @override
  String get staffWaitingBadge => 'En attente';

  @override
  String get teamEnRoute => 'L\'équipe est en route';

  @override
  String get teamOnScene => 'L\'équipe est arrivée';

  @override
  String get teamNoticesSetting => 'M\'informer de l\'arrivée de l\'équipe';

  @override
  String get teamNoticesHint =>
      'Une notification au départ de l\'équipe, puis à son arrivée.';

  @override
  String get staffKept =>
      'Gardé sur le téléphone : envoyé dès le retour du réseau.';

  @override
  String get beachesTitle => 'Plages aujourd\'hui';

  @override
  String get beachesHint =>
      'La couleur de chaque plage et pourquoi (risque de noyade)';

  @override
  String get beachesSimBanner =>
      '[SIM] Météo marine simulée : couleurs d\'essai, pas réelles. En urgence appelez le 198.';

  @override
  String get beachesWarnToggle => 'M\'avertir près d\'une plage jaune ou rouge';

  @override
  String get beachesWarnHint =>
      'Calculé sur ce téléphone ; votre position n\'est pas envoyée.';

  @override
  String beachesDanger(String name, String level, String distance) {
    return 'Vous êtes à $distance de $name : $level';
  }

  @override
  String get beachesEmpty => 'Pas encore de données sur les plages.';

  @override
  String get beachesNoPosition =>
      'Localisation désactivée : plages par ordre alphabétique.';

  @override
  String get beachesMapLabel =>
      'Carte des plages colorées selon le risque de noyade';

  @override
  String get beachLevelRed => 'Rouge : risque élevé';

  @override
  String get beachLevelYellow => 'Jaune : vigilance';

  @override
  String get beachLevelGreen => 'Vert : normal';

  @override
  String get beachLevelUnknown => 'Non calculé';

  @override
  String beachScore(int score) {
    return 'Score $score/100';
  }

  @override
  String beachFactorWaves(String value) {
    return 'Vagues $value m';
  }

  @override
  String beachFactorOnshore(String value) {
    return 'Vent de mer $value km/h';
  }

  @override
  String beachFactorCurrent(String value) {
    return 'Courant $value km/h';
  }

  @override
  String get beachFactorSeason => 'Saison balnéaire ou chaleur';

  @override
  String get beachFactorCrowd => 'Forte affluence';

  @override
  String get beachFactorUnguarded => 'Pas de surveillance';

  @override
  String beachFactorDrownings(String value) {
    return 'Noyades passées proches ($value)';
  }

  @override
  String get beachDecisionNote =>
      'Cette couleur vous aide à décider ; suivez toujours les surveillants et les drapeaux de la plage.';

  @override
  String get beachDays => 'Prochains jours';

  @override
  String beachWaves(String value) {
    return 'Vagues $value m';
  }

  @override
  String beachSeaTemp(String value) {
    return 'Mer $value °C';
  }

  @override
  String get beachCardTitle => 'Fiche de la plage';

  @override
  String get beachCardClassification => 'Classement';

  @override
  String get beachCardBlueFlag => 'Pavillon bleu';

  @override
  String get beachCardGuarded => 'Surveillance';

  @override
  String get beachCardGuardHours => 'Heures de surveillance';

  @override
  String get beachCardSand => 'Sable';

  @override
  String get beachCardSlope => 'Pente';

  @override
  String get beachCardDepth => 'Profondeur';

  @override
  String get beachCardCurrents => 'Courants connus';

  @override
  String get beachCardCrowd => 'Affluence';

  @override
  String get beachCardUsage => 'Usage';

  @override
  String get beachCardPeakSeason => 'Pic de saison';

  @override
  String get beachCardWaterQuality => 'Qualité de l\'eau';

  @override
  String get beachYes => 'Oui';

  @override
  String get beachNo => 'Non';

  @override
  String beachSource(String source) {
    return 'Source : $source';
  }

  @override
  String get beachPresenceToggle => 'Me compter quand je dis être à une plage';

  @override
  String get beachPresenceHint =>
      'Anonyme : un code aléatoire du jour, sans compte ni position. Cela aide les secours à s\'organiser.';

  @override
  String get beachPresenceButton => 'Je suis à cette plage';

  @override
  String get beachPresenceSent => 'Merci, vous êtes compté pendant 30 minutes.';

  @override
  String nearestByRoad(int minutes) {
    return '$minutes min par la route';
  }

  @override
  String nearestByRoadEstimate(int minutes) {
    return 'environ $minutes min par la route (estimation)';
  }

  @override
  String stepperIncrease(String label) {
    return 'Augmenter : $label';
  }

  @override
  String stepperDecrease(String label) {
    return 'Diminuer : $label';
  }

  @override
  String get availabilityTitle => 'Mon calendrier de disponibilité';

  @override
  String get availabilityDesc => 'Quand on peut vous appeler, et quand non';

  @override
  String get availabilityIntro =>
      'La salle lit ce calendrier. Tant qu’il indique indisponible, vous n’êtes pas proposé aux appels.';

  @override
  String get availabilityNowAvailable =>
      'Disponible maintenant selon votre calendrier';

  @override
  String get availabilityNowUnavailable =>
      'Indisponible maintenant selon votre calendrier';

  @override
  String get availabilityNowNone => 'Rien de prévu maintenant';

  @override
  String get availabilityEmpty =>
      'Aucune période. Ajoutez quand vous êtes disponible ou absent.';

  @override
  String get availabilityAdd => 'Ajouter une période';

  @override
  String get availabilitySave => 'Enregistrer le calendrier';

  @override
  String get availabilitySaved => 'Calendrier enregistré';

  @override
  String get availabilityKindAvailable => 'Disponible';

  @override
  String get availabilityKindUnavailable => 'Indisponible';

  @override
  String get availabilityEveryDay => 'Tous les jours';

  @override
  String get availabilityStartsOn => 'Du';

  @override
  String get availabilityEndsOn => 'Au';

  @override
  String get availabilityNoEnd => 'Sans date de fin';

  @override
  String get availabilityFromTime => 'De';

  @override
  String get availabilityToTime => 'À';

  @override
  String get availabilityOvernight => 'jusqu’au lendemain';

  @override
  String get availabilityRemove => 'Supprimer cette période';

  @override
  String get availabilityMax => '20 périodes au plus';

  @override
  String get availabilityEmptyHours =>
      'Les heures de début et de fin doivent différer';

  @override
  String get availabilityOk => 'Ajouter';

  @override
  String availabilityFromDate(String date) {
    return 'À partir du $date';
  }

  @override
  String availabilityBetween(String from, String to) {
    return 'Du $from au $to';
  }

  @override
  String get staffActivationTitle => 'Activer le téléphone';

  @override
  String get staffActivationHelp =>
      'Tapez votre matricule et le code d\'activation remis par le chef de salle. Le code ne sert qu\'une fois.';

  @override
  String get staffActivationMatricule => 'Matricule';

  @override
  String get staffActivationCode => 'Code d\'activation';

  @override
  String get staffActivationSubmit => 'Activer';

  @override
  String get staffActivationRefused => 'Matricule ou code incorrect.';

  @override
  String get staffActivationExpired =>
      'Le code a expiré. Demandez-en un nouveau au chef de salle.';

  @override
  String get staffActivationLater => 'Trop d\'essais. Réessayez plus tard.';

  @override
  String get staffSignInAccount =>
      'Chefs d\'équipe avec un compte de l\'institution :';

  @override
  String get staffAgentWaitShift =>
      'Le chef d\'équipe vous ajoutera à sa garde ; ses missions s\'afficheront ici en lecture.';

  @override
  String get staffCharterTitle => 'Charte de l\'agent';

  @override
  String get staffCharterIntro =>
      'Avant d\'utiliser l\'application, lisez cette charte tirée de la loi sur la protection civile :';

  @override
  String get staffCharter1 =>
      'J\'enregistre les étapes de la mission en temps réel et rien qui n\'ait eu lieu.';

  @override
  String get staffCharter2 =>
      'Je respecte le secret professionnel : je ne photographie ni ne diffuse les données des victimes hors de l\'application.';

  @override
  String get staffCharter3 =>
      'Le téléphone m\'est confié : je signale aussitôt sa perte à la salle pour qu\'il soit désactivé et effacé.';

  @override
  String get staffCharter4 =>
      'Je ne donne mon code à personne et ne laisse pas le téléphone déverrouillé.';

  @override
  String get staffCharter5 =>
      'La sécurité de l\'équipe d\'abord : je demande du renfort et signale le danger sans tarder.';

  @override
  String get staffCharterAccept => 'J\'ai lu la charte et je m\'y engage';

  @override
  String get staffCharterSms => 'J\'accepte de recevoir les SMS professionnels';

  @override
  String get staffCharterLocation =>
      'J\'accepte l\'envoi de la position du téléphone pendant les missions';

  @override
  String get staffCharterSubmit => 'J\'accepte';

  @override
  String get staffCrewAgents => 'Agents de la garde';

  @override
  String get staffReadOnly =>
      'Lecture seule : seul le téléphone du chef d\'équipe enregistre les étapes.';

  @override
  String get staffFlowLeftUnit => 'Partis de l\'unité';

  @override
  String get staffFlowArrived => 'Arrivés sur les lieux';

  @override
  String get staffFlowLeftScene => 'Quitté les lieux';

  @override
  String get staffFlowAtHospital => 'Arrivés à l\'hôpital';

  @override
  String get staffFlowAvailable => 'Disponibles au retour';

  @override
  String get staffFlowBackAtUnit => 'Retour à l\'unité';

  @override
  String get staffFlowHoldHint => 'Appui long pour enregistrer';

  @override
  String staffFlowRecorded(String step, String time) {
    return '« $step » enregistré à $time';
  }

  @override
  String staffFlowUndo(int seconds) {
    return 'Annuler ($seconds)';
  }

  @override
  String get staffFlowSkip => 'Sauter l\'étape';

  @override
  String staffFlowSkipWhy(String step) {
    return 'Pourquoi sauter « $step » ?';
  }

  @override
  String get staffFlowNoIntervention => 'Sans intervention';

  @override
  String get staffFlowNoInterventionWhy => 'Motif de fin sans intervention';

  @override
  String get staffFlowNoInterventionConfirm =>
      'Terminer la mission sans intervention ?';

  @override
  String get staffFlowNoInterventionYes => 'Oui, terminer';

  @override
  String get staffReasonOther => 'Autre raison';

  @override
  String get staffSkipNoTransport => 'Personne à transporter';

  @override
  String get staffSkipOtherTransport => 'Transport par un autre moyen';

  @override
  String get staffSkipRefused => 'Transport refusé';

  @override
  String get staffSkipNotNeeded => 'Inutile';

  @override
  String get staffNoIntFalseAlarm => 'Fausse alerte';

  @override
  String get staffNoIntPutOut => 'Éteint avant notre arrivée';

  @override
  String get staffNoIntOtherAgency => 'Pris en charge par un autre service';

  @override
  String get staffNoIntNotFound => 'Lieu introuvable';

  @override
  String get staffNoIntCancelled => 'Annulé par la salle';

  @override
  String get staffNature => 'Nature de l\'intervention';

  @override
  String get staffNatureFire => 'Incendie';

  @override
  String get staffNatureFlood => 'Inondation';

  @override
  String get staffNatureTraffic => 'Accident de la route';

  @override
  String get staffNatureRescue => 'Sauvetage';

  @override
  String get staffNatureMedical => 'Secours médical';

  @override
  String get staffNatureDrowning => 'Noyade';

  @override
  String get staffNatureLandslide => 'Glissement de terrain';

  @override
  String get staffNatureChemical => 'Fuite de matières dangereuses';

  @override
  String get staffNatureAnimal => 'Animal';

  @override
  String get staffNatureEarthquake => 'Séisme';

  @override
  String get staffNatureOther => 'Autre';

  @override
  String get staffPointFromRoom => 'Point de mission de la salle';

  @override
  String get staffPointIncident => 'Lieu de l\'incident';

  @override
  String get staffPointCopy => 'Copier les coordonnées';

  @override
  String get staffPointCopied => 'Coordonnées copiées';

  @override
  String get staffToll => 'Bilan';

  @override
  String get staffTollDue => 'Victimes, dégâts matériels et description';

  @override
  String get staffTollDescription => 'Description de l\'incident';

  @override
  String get staffDamage => 'Dégâts matériels';

  @override
  String get staffDamageNone => 'Aucun';

  @override
  String get staffDamageMinor => 'Légers';

  @override
  String get staffDamageModerate => 'Moyens';

  @override
  String get staffDamageMajor => 'Importants';

  @override
  String get staffDamageTotal => 'Totaux';

  @override
  String staffSentAt(String time) {
    return 'Envoyé à $time';
  }

  @override
  String get staffInterventionReport => 'Procès-verbal d\'intervention';

  @override
  String get staffInterventionReportDue => 'À écrire ou dicter';

  @override
  String get staffInterventionReportHelp =>
      'Dictez le procès-verbal puis corrigez le texte, ou écrivez-le. L\'enregistrement est supprimé après la transcription.';

  @override
  String get staffVoiceSpeak => 'Dicter';

  @override
  String get staffVoiceListening => 'Transcription…';

  @override
  String get staffVoiceDeleted =>
      'La voix est transcrite puis supprimée ; seul le texte corrigé est envoyé.';

  @override
  String get staffOpenMission => 'Ouvrir une mission sur le terrain';

  @override
  String get staffOpenMissionSub =>
      'Un incident rencontré en route ; la salle est avertie aussitôt';

  @override
  String get staffOpenMissionHelp =>
      'Choisissez la nature et ajoutez une note. La position du téléphone est envoyée et la salle avertie aussitôt.';

  @override
  String get staffOpenMissionNote => 'Note pour la salle';

  @override
  String get staffOpenMissionSend => 'Ouvrir et avertir la salle';

  @override
  String get staffOpenMissionLocating => 'Localisation…';

  @override
  String get staffOpenMissionNoFix =>
      'Position introuvable. Allez à découvert et réessayez.';

  @override
  String get safetyAlertWhatsAppReply =>
      'J\'ai reçu ton alerte e-Himaya. Je suis ta position et je t\'appelle.';

  @override
  String get safetyAlertShareWhatsApp => 'Envoyer la position par WhatsApp';

  @override
  String safetyAlertShareText(String name, String link, String coords) {
    return 'Alerte de détresse de $name via e-Himaya.\nPosition : $link\nCoordonnées : $coords';
  }

  @override
  String get safetyAlertCopyCoords => 'Copier les coordonnées';

  @override
  String safetyAlertCoordsCopied(String coords) {
    return 'Coordonnées $coords copiées : collez-les dans un message ou dictez-les au 198.';
  }

  @override
  String get prealertPushTitle =>
      'Pré-alerte d\'une caméra de votre établissement';

  @override
  String get prealertPushBody =>
      'Confirmez ou annulez avant la transmission à la Protection civile.';

  @override
  String get prealertTitle => 'Pré-alerte';

  @override
  String get prealertFire => 'Feu';

  @override
  String get prealertSmoke => 'Fumée';

  @override
  String prealertCountdown(int seconds) {
    return 'Transmis à la salle de la Protection civile dans $seconds s';
  }

  @override
  String get prealertConfirm => 'Confirmer le signalement (secours)';

  @override
  String get prealertFalseAlarm => 'Fausse alerte ou alerte non confirmée';

  @override
  String get prealertHint =>
      'L\'alarme sonne jusqu\'à votre réponse. Sans réponse du responsable sécurité puis du propriétaire, la salle est prévenue automatiquement. Une annulation est enregistrée avec son motif.';

  @override
  String get prealertWhyFalse =>
      'Pourquoi est-ce une fausse alerte ou non confirmée ?';

  @override
  String get prealertReasonTest => 'Essai ou maintenance';

  @override
  String get prealertReasonCooking => 'Cuisine ou barbecue';

  @override
  String get prealertReasonDrill => 'Exercice d\'évacuation';

  @override
  String get prealertReasonCamera => 'Erreur de la caméra';

  @override
  String get prealertReasonOther => 'Autre raison vérifiée sur place';

  @override
  String get prealertCancelled => 'Annulée : fausse alerte ou non confirmée';

  @override
  String get prealertConfirmed => 'Confirmée, la salle est prévenue';

  @override
  String get prealertEscalated =>
      'Personne n\'a répondu dans les deux délais : la salle est prévenue';

  @override
  String get prealertPending => 'En attente de votre réponse';

  @override
  String get prealertGone => 'Cette pré-alerte n\'est plus disponible.';

  @override
  String get prealertRecent => 'Pré-alertes des caméras';

  @override
  String get prealertSimulated =>
      '[SIM] Pré-alerte d\'essai d\'une caméra simulée';

  @override
  String get sosEmailSubject => 'e-Himaya : message de détresse';

  @override
  String safetySentEmail(int count) {
    return 'E-mail prêt pour $count adresse(s) : appuyez sur Envoyer dans l\'application de messagerie.';
  }

  @override
  String safetySendBySms(int count) {
    return 'Envoyer par SMS à $count numéro(s)';
  }

  @override
  String safetySendByEmail(int count) {
    return 'Envoyer par e-mail à $count adresse(s)';
  }

  @override
  String get safetyChannelsTitle => 'Canaux du message et leur ordre';

  @override
  String get safetyChannelsHint =>
      'L\'alerte dans l\'application part d\'abord. Le premier canal actif qui a des destinataires s\'ouvre ensuite, les autres apparaissent en boutons dans le même ordre.';

  @override
  String get safetyChannelAppHint =>
      'Aux contacts liés, sonne même en silencieux. Toujours en premier.';

  @override
  String get safetyChannelSms => 'SMS';

  @override
  String get safetyChannelEmail => 'E-mail';

  @override
  String get actionMoveUp => 'Monter';

  @override
  String get actionMoveDown => 'Descendre';

  @override
  String get safetyContactEmail => 'E-mail (facultatif)';

  @override
  String get safetyContactEmailInvalid => 'Adresse e-mail non valide';

  @override
  String get nearestMapTitle => 'Sur la carte';

  @override
  String nearestMapHint(int count) {
    return '$count lieux de la copie gardée sur le téléphone, sans connexion';
  }

  @override
  String get staffLive => 'Direct vers la salle';

  @override
  String get staffLiveSub => 'La salle voit les lieux comme vous';

  @override
  String get staffLiveHint =>
      'La salle voit le direct sur le mur d\'écrans et la page de l\'intervention';

  @override
  String get staffLiveEnded =>
      'Direct terminé. L\'enregistrement est gardé au dossier.';

  @override
  String get staffLiveAgain => 'Relancer le direct';

  @override
  String get staffLiveBack => 'Retour à la mission';

  @override
  String get staffNews => 'Info en direct du terrain';

  @override
  String get staffNewsSub => 'La salle voit ce que vous voyez, sans mission';

  @override
  String get staffNewsHint =>
      'La salle voit le direct sur le mur d\'écrans comme une info du terrain';

  @override
  String get staffNewsEnded =>
      'Direct terminé. L\'enregistrement est gardé par la salle.';

  @override
  String get staffNewsBack => 'Retour à l\'accueil';

  @override
  String get calloutBySms =>
      'Pas d\'internet : votre réponse est prête dans un SMS signé. Appuyez sur « Envoyer » dans l\'application Messages.';

  @override
  String get channelPrealert =>
      'Alertes incendie des caméras de votre établissement';

  @override
  String get channelPrealertDesc =>
      'Sonnent comme un réveil même en mode silencieux ou Ne pas déranger, en plein écran.';

  @override
  String get prealertReasonUnconfirmed =>
      'Non confirmée : ni feu ni fumée sur place';

  @override
  String get prealertRoom =>
      'Appareil suivi par la Protection civile : la salle est prévenue directement';

  @override
  String get prealertMedia => 'Image capturée';

  @override
  String get prealertNoMedia => 'Pas d\'image pour cette alerte';

  @override
  String prealertStageOfficer(int seconds) {
    return 'Tour du responsable sécurité : $seconds s, puis le propriétaire est alerté';
  }

  @override
  String prealertStageOwner(int seconds) {
    return 'Tour du propriétaire : $seconds s, puis la salle est prévenue automatiquement';
  }

  @override
  String get prealertMute => 'Couper l\'alarme';

  @override
  String get staffStageMessage => 'Point de situation vocal';

  @override
  String get staffStageMessageSub =>
      'Dites ce que vous voyez à cette étape : transcrit, corrigé, puis relu avant l\'envoi';

  @override
  String staffStageNow(String stage) {
    return 'Étape actuelle : $stage';
  }

  @override
  String get staffStageSpeak => 'Enregistrer un message vocal';

  @override
  String get staffStageHeard => 'Ce qui a été entendu';

  @override
  String get staffStageByModel =>
      'Texte corrigé automatiquement (orthographe, termes, ponctuation) sans changer aucun fait. Relisez puis envoyez.';

  @override
  String get staffStageByRules =>
      'Texte nettoyé par des règles simples (le modèle de correction est indisponible). Relisez puis envoyez.';

  @override
  String get staffStageText => 'Texte du message';

  @override
  String get staffStageSend => 'Envoyer à la salle';

  @override
  String get staffStageSentList => 'Messages envoyés pour cette mission';

  @override
  String get staffStageSpoken => 'Vocal corrigé';

  @override
  String get staffCallCard => 'Fiche d\'appel';

  @override
  String get staffCallCardHelp =>
      'Ce que l\'appelant a répondu à la salle. Complétez depuis les lieux ce qui est resté « ne sait pas » ou corrigez ce qui s\'avère faux ; la salle le voit aussitôt, et le niveau ne baisse pas.';

  @override
  String staffCardBand(String band) {
    return 'Niveau : $band';
  }

  @override
  String staffCardFieldBand(String band) {
    return 'Après l\'équipe : $band';
  }

  @override
  String get staffCardBandCritical => 'Critique';

  @override
  String get staffCardBandHigh => 'Élevé';

  @override
  String get staffCardBandNormal => 'Normal';

  @override
  String get staffCardBandLow => 'Faible';

  @override
  String get staffCardYes => 'Oui';

  @override
  String get staffCardNo => 'Non';

  @override
  String get staffCardUnknown => 'Ne sait pas';

  @override
  String get staffCardKey => 'Décisive';

  @override
  String staffCardCaller(String answer) {
    return 'Appelant : $answer';
  }

  @override
  String get staffCardCallerNone => 'Non posée à l\'appelant';

  @override
  String get staffCardRead => 'Consignes lues à l\'appelant';

  @override
  String get staffMissionSheet => 'Ordre de mission (PDF)';

  @override
  String get staffMissionSheetHelp =>
      'À imprimer ou garder sur le téléphone, s’ouvre sans réseau';

  @override
  String get staffMissionSheetSaved =>
      'Pas de réseau : la copie enregistrée sur le téléphone est ouverte';

  @override
  String get staffMissionSheetNoViewer =>
      'Ordre de mission enregistré, mais aucune application du téléphone n’ouvre les PDF';

  @override
  String get staffMissionSheetFailed =>
      'Impossible de télécharger l’ordre de mission, et aucune copie enregistrée';

  @override
  String get awCatGas => 'Dépôt de gaz';

  @override
  String get awCatChem => 'Matières dangereuses';

  @override
  String get awCatFuel => 'Réservoir de carburant';

  @override
  String get awCatBatt => 'Batteries et électricité';

  @override
  String get awCatColl => 'Bâtiment menaçant ruine';

  @override
  String get awCatAcc => 'Accès difficile';

  @override
  String get awCatDog => 'Animal dangereux';

  @override
  String get awCatOcc => 'Nombreuses personnes';

  @override
  String get awCatMob => 'Besoin d\'aide pour évacuer';

  @override
  String get awCatOxy => 'Oxygène à domicile';

  @override
  String get awCatDeaf => 'N\'entend pas l\'alarme';

  @override
  String get awTitle => 'Alertes d\'adresse';

  @override
  String get awNone => 'Aucune alerte à cette adresse';

  @override
  String awCardTitle(int n) {
    return 'Alertes d\'adresse : $n';
  }

  @override
  String get lifeTitle => 'Vie du signalement';

  @override
  String get lifeReadOnly => 'Clos · lecture seule';

  @override
  String get lifeReceived => 'Reçu';

  @override
  String get lifeDispatched => 'Moyens envoyés';

  @override
  String get lifeEnRoute => 'En route';

  @override
  String get lifeOnScene => 'Sur place';

  @override
  String get lifeControlled => 'Maîtrisé';

  @override
  String get lifeClosed => 'Clos';

  @override
  String get lifeStateDone => 'fait';

  @override
  String get lifeStateCurrent => 'attendu';

  @override
  String get lifeStateLate => 'en retard';

  @override
  String get lifeStateSkipped => 'sauté';

  @override
  String get lifeStateFailed => 'échoué';

  @override
  String get lifeStateTodo => 'à venir';

  @override
  String lifeWaiting(int minutes) {
    return '$minutes min';
  }

  @override
  String get awAllRead => 'Lues par l\'équipe';

  @override
  String get awProposeHint =>
      'Un danger sur place ? Proposez un repère, la salle le valide';

  @override
  String get awAcked => 'Enregistré : alertes lues';

  @override
  String get awFailed => 'Serveur injoignable, réessayez';

  @override
  String get awAck => 'J\'ai lu les alertes';

  @override
  String get awPropose => 'Proposer un repère';

  @override
  String get awNote =>
      'Un repère s\'affiche si l\'incident est dans son cercle. Les repères personnels sont donnés par leurs titulaires, sans nom.';

  @override
  String awCriticalWith(String kind) {
    return 'Critique avec $kind';
  }

  @override
  String awDistance(int m) {
    return 'à $m m';
  }

  @override
  String get awOffHours => 'Hors horaires';

  @override
  String get awConsent => 'Avec l\'accord du titulaire';

  @override
  String awReadAt(String time) {
    return 'Lue à $time';
  }

  @override
  String get awProposed => 'Envoyé ; la salle le validera';

  @override
  String get awProposeText => 'Qu\'avez-vous vu ?';

  @override
  String get awProposeSend => 'Envoyer la proposition';

  @override
  String get awConsentTitle => 'Prévenir les secours à mon adresse';

  @override
  String get awConsentCard =>
      'Si quelqu\'un chez vous a besoin d\'aide pour évacuer';

  @override
  String get awConsentRegistered =>
      'Réservé aux comptes enregistrés, pour que la salle sache qui appeler.';

  @override
  String get awConsentSaved => 'Votre accord est enregistré';

  @override
  String get awConsentIntro =>
      'Si un incident survient près de chez vous, la salle et l\'équipe voient qu\'une personne à cette adresse a besoin d\'aide, sans votre nom. Choisissez ce qui s\'applique.';

  @override
  String get awConsentNote => 'Ce qui aide l\'équipe (facultatif)';

  @override
  String get awConsentAddress => 'L\'adresse telle que l\'équipe la trouve';

  @override
  String get awConsentLocate => 'Placer le domicile à ma position';

  @override
  String get awConsentLocated => 'Position fixée (touchez pour mettre à jour)';

  @override
  String get awConsentPrivacy =>
      'Ni votre nom ni votre téléphone ne s\'affichent. Si la salle en a besoin pour un incident, c\'est enregistré avec le motif et visible ici. Renouvelé chaque année, retirable à tout moment.';

  @override
  String get awConsentReveals => 'Quand la salle a lu votre nom';

  @override
  String get awConsentWithdraw => 'Retirer tout mon accord';

  @override
  String get awViewedPushTitle => 'Les secours ont consulté votre nom';

  @override
  String get awViewedPushBody =>
      'Suite à un signalement près de chez vous. Ouvrez e-Himaya pour voir le motif.';

  @override
  String get awDispute => 'Je n’ai connaissance d’aucun incident chez moi';

  @override
  String get awDisputed =>
      'Votre contestation a été transmise à la salle centrale, qui l’examinera.';

  @override
  String get inspOpen => 'Espace inspecteur';

  @override
  String get inspOpenHelp =>
      'Inspections périodiques : entrez avec le code reçu.';

  @override
  String get inspTitle => 'Inspections périodiques';

  @override
  String get inspEntryIntro =>
      'Saisissez votre matricule et le code reçu par SMS ou courriel après l\'activation de votre compte par l\'inspection générale.';

  @override
  String get inspWiped =>
      'Ce téléphone a été déconnecté et ses rapports effacés (compte clôturé ou téléphone déclaré perdu).';

  @override
  String inspRegistered(String destination) {
    return 'Demande envoyée. Après acceptation par l\'inspection générale, votre code sera envoyé à $destination.';
  }

  @override
  String get inspMatricule => 'Matricule';

  @override
  String get inspCode => 'Code d\'activation';

  @override
  String get inspCodeHelp =>
      'Valable un temps limité ; demandez-en un nouveau s\'il a expiré.';

  @override
  String get inspActivate => 'Activer ce téléphone';

  @override
  String get inspNoAccount => 'Pas encore de compte ? Demandez-en un';

  @override
  String get inspHaveCode => 'J\'ai déjà un code';

  @override
  String get inspRegisterTitle => 'Demander un compte';

  @override
  String get inspInternal => 'Protection civile';

  @override
  String get inspExternal => 'Externe';

  @override
  String get inspName => 'Nom complet';

  @override
  String get inspOrganisation => 'Organisme';

  @override
  String get inspVia => 'Recevoir mon code par';

  @override
  String get inspViaSms => 'SMS';

  @override
  String get inspViaEmail => 'Courriel';

  @override
  String get inspPhone => 'Téléphone';

  @override
  String get inspEmail => 'Courriel';

  @override
  String get inspRegister => 'Envoyer la demande';

  @override
  String get inspMissionsTitle => 'Mes missions';

  @override
  String get inspSignOut => 'Quitter l\'espace inspecteur';

  @override
  String inspAccountUntil(String date) {
    return 'Compte jusqu\'au $date';
  }

  @override
  String get inspNoMissions =>
      'Le panier des inspections est vide : pas d\'inspection sans ordre de mission. Vos inspections passées sont dans « Mes inspections ».';

  @override
  String get inspKindPeriodic => 'Périodique';

  @override
  String get inspKindSurprise => 'Inopinée';

  @override
  String get inspRoomCentral => 'Salle centrale';

  @override
  String get inspRoomRegional => 'Salle régionale';

  @override
  String get inspUnitRegionalDirectorate => 'Direction régionale';

  @override
  String get inspUnitBrigade => 'Brigade';

  @override
  String get inspUnitCentre => 'Centre';

  @override
  String get inspUnitAdvancedCentre => 'Centre avancé';

  @override
  String get inspUnitGuardPost => 'Poste de garde';

  @override
  String get inspUnitBeach => 'Plage';

  @override
  String get inspUnitOther => 'Autre unité';

  @override
  String get inspStateNew => 'À inspecter';

  @override
  String inspStateProgress(int answered, int total) {
    return '$answered/$total';
  }

  @override
  String get inspStateQueued => 'En attente d\'envoi';

  @override
  String get inspStateSent => 'Envoyé';

  @override
  String get inspArrive => 'Je suis arrivé';

  @override
  String get inspLeave => 'Je suis parti';

  @override
  String inspArrivedAt(String time) {
    return 'Arrivée $time';
  }

  @override
  String inspLeftAt(String time) {
    return 'Départ $time';
  }

  @override
  String get inspMarkedOffline => 'enregistré hors réseau';

  @override
  String inspMarksWaiting(int count) {
    return 'Arrivées et départs en attente : $count';
  }

  @override
  String get inspHistory => 'Mes inspections';

  @override
  String get inspHistoryEmpty => 'Vous n\'avez encore fait aucune inspection.';

  @override
  String get inspHistoryProgress => 'En cours';

  @override
  String inspHistoryLine(String ref, String day) {
    return '$ref · $day';
  }

  @override
  String inspHistoryScore(String verdict, int score, String receipt) {
    return '$verdict · $score % · reçu $receipt';
  }

  @override
  String get inspOffline => 'Pas de réseau';

  @override
  String inspWaiting(int count) {
    return 'Rapports en attente : $count';
  }

  @override
  String get inspRetry => 'Envoyer maintenant';

  @override
  String inspAnswered(int answered, int total) {
    return '$answered points sur $total renseignés';
  }

  @override
  String get inspAnswerOk => 'Conforme';

  @override
  String get inspAnswerNote => 'Remarque';

  @override
  String get inspAnswerKo => 'Non conforme';

  @override
  String get inspPresenceTitle => 'Présence';

  @override
  String get inspPresent => 'Présents';

  @override
  String get inspExpected => 'Prévus';

  @override
  String get inspExitTitle => 'Exercice de sortie';

  @override
  String get inspExitSeconds => 'Secondes jusqu\'à la sortie';

  @override
  String get inspExitStart => 'Démarrer';

  @override
  String inspExitStop(int seconds) {
    return 'Arrêter ($seconds s)';
  }

  @override
  String get inspToSign => 'Recommandations et signatures';

  @override
  String get inspSeeReport => 'Voir le rapport';

  @override
  String inspReceipt(String receipt, String verdict, String score) {
    return 'Reçu : $receipt. Appréciation $verdict, $score %.';
  }

  @override
  String get inspQueuedNote =>
      'Signé et scellé sur le téléphone ; il sera envoyé dès le retour du réseau.';

  @override
  String get inspSignTitle => 'Clôturer le rapport';

  @override
  String get inspSummary => 'Synthèse';

  @override
  String get inspSummaryHint => 'Le constat, en quelques lignes';

  @override
  String get inspRecommendations => 'Recommandations';

  @override
  String get inspRecDetailed => 'Sur un point';

  @override
  String get inspRecGeneral => 'Générale';

  @override
  String get inspRemove => 'Retirer';

  @override
  String get inspAddRec => 'Ajouter une recommandation';

  @override
  String get inspRecItem => 'Point';

  @override
  String get inspRecText => 'Recommandation';

  @override
  String get inspRecSave => 'Ajouter';

  @override
  String get inspPriorityHigh => 'Haute';

  @override
  String get inspPriorityMedium => 'Moyenne';

  @override
  String get inspPriorityLow => 'Basse';

  @override
  String get inspHeadTitle => 'Responsable du lieu';

  @override
  String get inspHeadName => 'Nom du responsable';

  @override
  String get inspSignInspector => 'Signature de l\'inspecteur';

  @override
  String get inspSignHead => 'Signature du responsable';

  @override
  String get inspSignSend => 'Signer et envoyer';

  @override
  String get inspSignNeeds =>
      'Il faut le nom du responsable, les deux signatures et une priorité pour chaque recommandation détaillée.';

  @override
  String get inspErrActivationRefused => 'Matricule ou code incorrect.';

  @override
  String get inspErrActivationExpired =>
      'Ce code a expiré ; demandez-en un nouveau à l\'inspection générale.';

  @override
  String get inspErrAlreadyRegistered =>
      'Une demande existe déjà pour ce matricule.';

  @override
  String get inspErrNotToday =>
      'Cette mission n\'est pas encore pour aujourd\'hui.';

  @override
  String get inspErrCancelled => 'Cette mission a été annulée.';

  @override
  String get inspErrSealed => 'Ce rapport est déjà scellé.';

  @override
  String get inspErrDeleted =>
      'Ce rapport a été supprimé par l\'administration.';

  @override
  String get inspErrPriority =>
      'Donnez une priorité à chaque recommandation détaillée.';

  @override
  String get inspErrRateLimited => 'Trop de tentatives ; réessayez plus tard.';

  @override
  String inspErrGeneric(String code) {
    return 'Le serveur a refusé ($code).';
  }

  @override
  String get parTitle => 'Appel nominal en zone de danger';

  @override
  String get parEnterHint =>
      'Avant d\'entrer dans la zone de danger, lancez le compteur : la salle voit l\'équipe et vous confirmez qu\'elle est au complet à chaque contrôle.';

  @override
  String get parEnterHot => 'Entrée en zone chaude';

  @override
  String get parEnterWarm => 'Entrée en zone tiède';

  @override
  String get parClosed => 'Contrôle clos et archivé avec l\'intervention';

  @override
  String get parPaused => 'Contrôle suspendu par le commandant ou la salle';

  @override
  String parLeft(String time) {
    return '$time avant le prochain contrôle';
  }

  @override
  String get parUntilCheck => 'avant le contrôle';

  @override
  String parZoneHot(int min) {
    return 'Zone chaude · toutes les $min min';
  }

  @override
  String parZoneWarm(int min) {
    return 'Zone tiède · toutes les $min min';
  }

  @override
  String parLastConfirmed(String time) {
    return 'Dernière confirmation $time';
  }

  @override
  String parSetTime(String time) {
    return 'Heure fixée $time';
  }

  @override
  String parOutAt(String time) {
    return 'Sortie de la zone à $time';
  }

  @override
  String parCrew(int n) {
    return 'Équipage dans la zone ($n)';
  }

  @override
  String get parLeader => 'Chef d\'équipe';

  @override
  String get parAway => 'Sortie temporaire';

  @override
  String get parBack => 'Revenu';

  @override
  String parAwayNow(String why) {
    return 'Sorti : $why';
  }

  @override
  String parAwayTitle(String name) {
    return 'Pourquoi $name sort-il ?';
  }

  @override
  String get parAwayNote =>
      'Non compté aux contrôles jusqu\'à son retour ; la salle le voit.';

  @override
  String get parAwayAir => 'Recharge d\'air';

  @override
  String get parAwayWater => 'Eau ou carburant';

  @override
  String get parAwayCare => 'Soins';

  @override
  String get parAwayRest => 'Repos';

  @override
  String get parAwayOther => 'Autre tâche';

  @override
  String get parAllHere => 'Tous présents';

  @override
  String get parSitrep => 'Compte rendu';

  @override
  String get parMissing => 'Ressource manquante';

  @override
  String get parWeAreOut => 'Nous sommes sortis';

  @override
  String parMissingLine(String resource, String name) {
    return 'Manquant : $resource · avec $name';
  }

  @override
  String get parMissingWhat => 'Qu\'est-ce qui manque ?';

  @override
  String get parMissingWho => 'Qui l\'avait ?';

  @override
  String get parMissingPlace => 'Dernier lieu connu (facultatif)';

  @override
  String get parAddResource => 'Ajouter une ressource ou un équipement';

  @override
  String get parMissingSend => 'Signaler';

  @override
  String get parSitrepTitle => 'L\'incident est-il maîtrisé ?';

  @override
  String get parSituationControlled => 'Maîtrisé';

  @override
  String get parSituationProgress => 'En voie de maîtrise';

  @override
  String get parSituationNot => 'Non maîtrisé';

  @override
  String get parReinforcement => 'Demander un renfort';

  @override
  String get parSpeak => 'Dicter : transcrit en texte';

  @override
  String get parSitrepText => 'Message (saisi)';

  @override
  String get parSitrepCorrect => 'Texte entendu : corrigez-le avant l\'envoi';

  @override
  String get parSitrepSend => 'Envoyer au commandant et à la salle';

  @override
  String parLastWord(String situation) {
    return 'Dernier compte rendu : $situation';
  }

  @override
  String parExitTitle(int out, int all) {
    return 'Comptage à la sortie : $out sur $all';
  }

  @override
  String get parExitHint =>
      'Cochez chaque membre sorti : le compteur ne s\'arrête que lorsque tous sont sortis.';

  @override
  String get parExitSend => 'Tous sont sortis';

  @override
  String get parHeadcountIncomplete => 'Un membre est encore dans la zone';

  @override
  String get parNote =>
      'Le contrôle est archivé avec l\'intervention à la fin.';

  @override
  String get parFailed => 'Non envoyé : vérifiez le réseau et réessayez';

  @override
  String get staffRepositionTitle => 'Ordre de repositionnement';

  @override
  String staffRepositionReinforce(String from, String to) {
    return 'En renfort : de $from à $to';
  }

  @override
  String staffRepositionReturn(String from, String to) {
    return 'Retour à l\'unité : de $from à $to';
  }

  @override
  String staffRepositionBy(String name, String time) {
    return 'De $name à $time';
  }

  @override
  String get staffRepositionSeen => 'Vu';

  @override
  String get staffRepositionDeparted => 'Partis';

  @override
  String get staffRepositionArrived => 'Arrivés';

  @override
  String staffRepositionStepDone(String step, String time) {
    return '$step à $time';
  }

  @override
  String get staffRepositionClosed => 'Ordre annulé';

  @override
  String get staffRepositionLeaderOnly =>
      'Le chef d\'équipe confirme les étapes.';

  @override
  String get ewTitle => 'Caméras d\'alerte précoce';

  @override
  String get ewOpenSub =>
      'Une caméra thermique vous alerte puis la Protection civile : essai et activation';

  @override
  String get ewIntro =>
      'La caméra thermique détecte fumée, chaleur et feu. Elle alerte le responsable sécurité, puis le propriétaire, puis la Protection civile automatiquement sans réponse. La première caméra est en essai gratuit ; ensuite une demande écrite et un code d\'activation sont nécessaires.';

  @override
  String get ewAdd => 'Ajouter une caméra';

  @override
  String get ewSerial => 'N° de série (sur la plaque)';

  @override
  String get ewLabel => 'Nom de la caméra (ex. : entrepôt)';

  @override
  String get ewAdded => 'Caméra ajoutée';

  @override
  String get ewBridgeOnce =>
      'Voici le fichier du pont, affiché une seule fois. Envoyez-le au technicien : il complète l\'adresse locale et le mot de passe de la caméra, puis le place dans C:\\ProgramData\\ehimaya-bridge\\bridge.json sur un PC Windows (ou /etc/ehimaya-bridge/bridge.json sous Linux). Si le pont tourne déjà, il ajoute seulement l\'entrée de cette caméra à la liste cameras et redémarre le service.';

  @override
  String get ewCopy => 'Copier';

  @override
  String get ewCopied => 'Copié';

  @override
  String get ewRedeem => 'Saisir un code';

  @override
  String get ewCodeField => 'Code reçu par e-mail';

  @override
  String get ewRequest => 'Demande écrite d\'activation';

  @override
  String get ewRequestHelp =>
      'Indiquez la référence et la date du courrier officiel, puis une ligne par groupe d\'appareils : leurs numéros de série et la durée. Après accord et paiement, un code par ligne arrive par e-mail.';

  @override
  String get ewReference => 'Référence du courrier';

  @override
  String get ewLetterDate => 'Date du courrier';

  @override
  String get ewLineSerials => 'Numéros de série';

  @override
  String get ewLineSerialsHint => 'Séparés par une virgule ou un espace';

  @override
  String get ewMonths => 'Durée (mois)';

  @override
  String get ewAddLine => 'Autre ligne, autre durée';

  @override
  String get ewSend => 'Envoyer la demande';

  @override
  String get ewRequestSent =>
      'Demande envoyée. Vous serez averti de la décision.';

  @override
  String get ewWithdraw => 'Retirer';

  @override
  String get ewCameras => 'Caméras';

  @override
  String get ewNoCamera => 'Aucune caméra pour l\'instant.';

  @override
  String get ewLicenses => 'Codes d\'activation';

  @override
  String get ewRequests => 'Demandes écrites';

  @override
  String get ewTrialOver =>
      'L\'essai est terminé. Envoyez une demande écrite pour activer les caméras.';

  @override
  String get ewStateActive => 'Activée';

  @override
  String get ewStateTrial => 'Essai';

  @override
  String get ewStateInactive => 'Non activée';

  @override
  String get ewStateCp => 'Appareil de la Protection civile';

  @override
  String get ewInactiveNote => 'Garde ce qu\'elle voit, n\'alerte personne';

  @override
  String get ewNeverConnected => 'Pont jamais connecté';

  @override
  String get ewLicenseActive => 'En cours';

  @override
  String get ewLicenseIssued => 'À saisir';

  @override
  String get ewLicenseRevoked => 'Retiré';

  @override
  String get ewLicenseLapsed => 'Code expiré';

  @override
  String get ewLicenseEnded => 'Terminé';

  @override
  String get ewRequestPending => 'En cours d\'examen';

  @override
  String get ewRequestApproved => 'Acceptée';

  @override
  String get ewRequestRejected => 'Refusée';

  @override
  String get ewRequestWithdrawn => 'Retirée';

  @override
  String get errorCameraNotLicensed =>
      'Cette caméra n\'est couverte par aucune activation. Envoyez une demande ou saisissez un code.';

  @override
  String get errorSerialInUse => 'Ce numéro de série est déjà enregistré.';

  @override
  String get errorCodeNotFound => 'Code incorrect.';

  @override
  String get errorCodeUsed => 'Ce code a déjà été utilisé.';

  @override
  String get errorDuplicateSerial => 'Numéro de série en double.';

  @override
  String get errorLetterInFuture => 'La date du courrier est dans le futur.';

  @override
  String ewTrialAvailable(int months) {
    return 'Une fois le pont payé, la première caméra ajoutée fonctionne gratuitement $months mois.';
  }

  @override
  String ewTrialRunning(int days, String date) {
    return 'Essai : encore $days jour(s) (jusqu\'au $date).';
  }

  @override
  String ewUntil(String date) {
    return 'Activée jusqu\'au $date';
  }

  @override
  String ewLastSeen(String date) {
    return 'Dernier signal $date';
  }

  @override
  String ewCodeUntil(String date) {
    return 'À saisir avant le $date';
  }

  @override
  String ewLine(int devices, int months) {
    return '$devices appareil(s), $months mois';
  }

  @override
  String ewRedeemed(int devices, int months) {
    return '$devices appareil(s) activé(s) pour $months mois.';
  }

  @override
  String ewLetter(String reference, String date) {
    return 'Courrier $reference du $date';
  }

  @override
  String get prealertReportedTitle => 'Protection civile avisée';

  @override
  String get prealertReportedBody =>
      'Sans réponse dans le délai, la Protection civile a été avisée automatiquement. Suivez la suite dans l\'application.';

  @override
  String get ewPushTitle => 'Caméras d\'alerte précoce';

  @override
  String get ewPushBody =>
      'Mise à jour de l\'activation de vos caméras. Ouvrez l\'application.';

  @override
  String get ewOrder => 'Commande en ligne et paiement';

  @override
  String get ewOrderHelp =>
      'Choisissez le nombre d\'appareils et la durée de chaque ligne. Les numéros de série sont facultatifs : un appareil non cité prend une place libre. Après le paiement, les codes d\'activation arrivent à l\'adresse de l\'établissement.';

  @override
  String get ewPriceList => 'Tarifs';

  @override
  String ewPriceTier(int devices, String price) {
    String _temp0 = intl.Intl.pluralLogic(
      devices,
      locale: localeName,
      other: '$devices appareils, un an : $price',
      one: '1 appareil, un an : $price',
    );
    return '$_temp0';
  }

  @override
  String ewPriceExtra(String price) {
    return 'Chaque appareil en plus, un an : $price';
  }

  @override
  String get ewPriceProRata => 'Une durée plus courte se paie au prorata.';

  @override
  String get ewTrialOnce =>
      'L\'essai gratuit est unique par établissement et par appareil : il ne se renouvelle ni en supprimant l\'application ni avec un nouveau compte.';

  @override
  String get ewDevices => 'Nombre d\'appareils';

  @override
  String get ewSerialsOptional => 'Numéros de série (facultatif)';

  @override
  String ewTotal(String amount) {
    return 'Total : $amount';
  }

  @override
  String ewPay(String amount) {
    return 'Payer $amount';
  }

  @override
  String get ewPayOpened =>
      'La page de paiement est ouverte. À votre retour l\'état se met à jour ; les codes arrivent par e-mail une fois le paiement confirmé.';

  @override
  String get ewPayCannotOpen =>
      'Impossible d\'ouvrir la page de paiement. Réessayez depuis la demande.';

  @override
  String ewOnlineRequest(String amount) {
    return 'Formulaire en ligne · $amount';
  }

  @override
  String get ewRequestAwaitingPayment => 'En attente de paiement';

  @override
  String get ewRequestCancelled => 'Annulée';

  @override
  String get ewPaymentFailed => 'Paiement non abouti : réessayez.';

  @override
  String get ewPayAgain => 'Payer';

  @override
  String get ewCancel => 'Annuler la demande';

  @override
  String get ewTnd => 'DT';

  @override
  String get errorCameraTrialUsed =>
      'Cet appareil a déjà eu son essai. Envoyez une demande ou saisissez un code.';

  @override
  String get errorCountBelowSerials =>
      'Le nombre d\'appareils est inférieur aux numéros de série cités.';

  @override
  String get errorOnlinePaymentOff =>
      'Le paiement en ligne n\'est pas disponible : envoyez une demande écrite.';

  @override
  String get errorOrgWithoutEmail =>
      'Ajoutez une adresse e-mail à l\'établissement pour recevoir les codes.';

  @override
  String get errorPaymentProviderRefused =>
      'Le prestataire de paiement a refusé la demande. Réessayez plus tard.';

  @override
  String ewTrialNeedsBridge(String price, int months) {
    return 'Achetez d\'abord le pont ($price, une fois) : votre première caméra thermique fonctionne ensuite gratuitement $months mois.';
  }

  @override
  String ewBridgeLine(String price) {
    return 'Pont (une fois, avec le premier achat) : $price';
  }

  @override
  String ewBridgeFree(int months) {
    return 'Une fois le pont payé, votre première caméra thermique fonctionne gratuitement $months mois ; ensuite la grille de prix s\'applique.';
  }

  @override
  String ewAcceptTerms(int months) {
    return 'J\'ai lu et j\'accepte les conditions d\'achat : le pont est payé une fois avec le premier achat, la première caméra thermique est gratuite $months mois après son paiement, puis la grille de prix s\'applique. Je sais que le pont et les caméras sont dans mon établissement et sous sa responsabilité, que leurs coupures ne sont signalées qu\'à moi, et que la Protection civile est partenaire de l\'alerte, non un assureur.';
  }

  @override
  String get ewRequestBridge =>
      'Cette demande comprend le pont (premier achat), payé avec elle.';

  @override
  String get ewRemoveLine => 'Retirer cette ligne';

  @override
  String get ewBridgeIncluded => 'Pont inclus';

  @override
  String get errorBridgeNotPaid =>
      'Le pont n\'est pas encore payé : les mois gratuits de la première caméra commencent après son paiement.';

  @override
  String get errorTermsNotAccepted =>
      'Acceptez d\'abord les conditions d\'achat.';

  @override
  String get errorLinesRequired => 'Ajoutez au moins une ligne.';

  @override
  String get ewBridgeSilent =>
      'Le pont ne répond plus : la caméra n\'alerte pas. Le pont est dans votre établissement et sous sa responsabilité ; vérifiez l\'ordinateur, le courant et l\'internet. La Protection civile n\'en est pas informée.';

  @override
  String get ewBridgeStopped =>
      'Le pont a été arrêté (ordinateur éteint ou service arrêté) : la caméra n\'alerte pas. Le pont relève de votre établissement ; la Protection civile n\'en est pas informée.';

  @override
  String get ewBridgeOfflinePill => 'Pont coupé';

  @override
  String get staffKitTitle => 'Contenu et péremption';

  @override
  String get staffKitComplete => 'complet';

  @override
  String get staffKitShort => 'manque';

  @override
  String get staffKitEssentialShort => 'manque essentiel';

  @override
  String get staffKitItemOk => 'OK';

  @override
  String get staffKitItemExpiring => 'Péremption proche';

  @override
  String get staffKitItemShort => 'Sous le minimum';

  @override
  String get staffKitCheckAsk =>
      'La dotation du véhicule correspond-elle à ce qui est enregistré ?';

  @override
  String get staffKitAsShown => 'Conforme';

  @override
  String get staffKitDifferent => 'Différent';

  @override
  String get staffKitNote => 'Qu\'avez-vous constaté ?';

  @override
  String get staffKitChecked => 'Dotation confirmée à la prise de garde';

  @override
  String get staffKitCheckedDifferent => 'Un écart de dotation a été signalé';

  @override
  String get staffKitFailed =>
      'Non enregistré : vérifiez le réseau et réessayez';

  @override
  String get staffKitNoStandard => 'Aucune dotation type pour ce véhicule.';

  @override
  String get staffKitCorrect => 'Corriger';

  @override
  String get staffKitRemove => 'Supprimer';

  @override
  String get staffKitReason => 'Motif (5 caractères au moins)';

  @override
  String get staffKitQty => 'Quantité';

  @override
  String get staffKitAdd => 'Enregistrer un lot';

  @override
  String get staffKitBatch => 'N° de lot';

  @override
  String get staffKitExpires => 'Date de péremption';

  @override
  String get staffKitSave => 'Enregistrer';

  @override
  String get staffKitCancel => 'Annuler';

  @override
  String get staffKitExpired => 'périmé';

  @override
  String staffKitInDays(int n) {
    return 'dans $n j';
  }

  @override
  String staffKitHave(int qty, int min, int full, String unit) {
    return '$qty $unit à bord · minimum $min · plein $full';
  }

  @override
  String get staffKitUsedTitle => 'Autres articles pris dans la dotation';

  @override
  String get staffOdoTitle => 'Compteur du véhicule';

  @override
  String get staffOdoStart => 'Compteur avant l\'intervention (km)';

  @override
  String get staffOdoEnd => 'Compteur après l\'intervention (km)';

  @override
  String get staffOdoMissing =>
      'La distance se calcule une fois les deux relevés saisis';

  @override
  String get staffOdoOrder =>
      'Le compteur après est inférieur au compteur avant';

  @override
  String staffOdoDistance(int n) {
    return 'Distance parcourue : $n km';
  }

  @override
  String get staffHoursTitle => 'Compteur horaire du moteur ou de la pompe';

  @override
  String get staffHoursStart => 'Compteur avant l\'intervention (h)';

  @override
  String get staffHoursEnd => 'Compteur après l\'intervention (h)';

  @override
  String get staffHoursMissing =>
      'Les heures se calculent avec les deux compteurs';

  @override
  String get staffHoursOrder =>
      'Le compteur après est inférieur au compteur avant';

  @override
  String staffHoursWorked(String n) {
    return 'Heures de marche : $n h';
  }

  @override
  String get staffRosterTitle => 'Mes gardes';

  @override
  String get staffRosterSub => 'Échanges, gardes ouvertes et présence';

  @override
  String get staffRosterNotInRegister =>
      'Votre compte n\'est pas lié au registre du personnel ; voyez la salle.';

  @override
  String get staffRosterDuties => 'Mes prochaines gardes';

  @override
  String get staffRosterNoDuty => 'Aucune garde à venir.';

  @override
  String get staffRosterAsk => 'Demander un échange';

  @override
  String get staffRosterIncoming => 'Demandes qui vous sont adressées';

  @override
  String get staffRosterMine => 'Mes demandes';

  @override
  String get staffRosterOpen => 'Gardes ouvertes';

  @override
  String get staffRosterNoOpen => 'Aucune garde ouverte.';

  @override
  String get staffRosterAccept => 'Accepter';

  @override
  String get staffRosterDecline => 'Décliner';

  @override
  String get staffRosterCancel => 'Annuler la demande';

  @override
  String get staffRosterSignup => 'S\'inscrire';

  @override
  String get staffRosterWithdraw => 'Se retirer';

  @override
  String get staffRosterSigned => 'Inscrit';

  @override
  String get staffRosterAnyAgent => 'Tout agent éligible';

  @override
  String get staffRosterPickAgent => 'Qui prend la garde ?';

  @override
  String get staffRosterReason => 'Motif (facultatif)';

  @override
  String get staffRosterSend => 'Envoyer la demande';

  @override
  String get staffRosterFailed => 'Envoi impossible. Réessayez.';

  @override
  String get staffRosterRule =>
      'Le planning ne change qu\'à l\'approbation du chef de salle.';

  @override
  String staffRosterFrom(String name) {
    return 'De $name';
  }

  @override
  String staffRosterTo(String name) {
    return 'À $name';
  }

  @override
  String get staffRosterStAsked => 'attend l\'agent';

  @override
  String get staffRosterStAccepted => 'attend l\'approbation';

  @override
  String get staffRosterStApproved => 'approuvé';

  @override
  String get staffRosterStRefused => 'refusé';

  @override
  String get staffRosterStDeclined => 'décliné';

  @override
  String get staffRosterStCancelled => 'annulé';

  @override
  String get staffRosterStExpired => 'expiré';

  @override
  String get staffRosterStOpen => 'ouverte';

  @override
  String get staffRosterStFilled => 'pourvue';

  @override
  String get staffRosterStWithdrawn => 'retirée';

  @override
  String get staffRosterWhySpeciality => 'spécialité manquante';

  @override
  String get staffRosterWhyCertificate => 'certificat expiré';

  @override
  String get staffRosterWhySameTime => 'déjà de garde';

  @override
  String get staffRosterWhyRest => 'repos insuffisant';

  @override
  String get staffRosterWhyLeave => 'en congé';

  @override
  String get staffRosterWhyVolunteers => 'bénévoles non admis';

  @override
  String get staffRosterWhyUnavailable => 'indisponible';

  @override
  String get staffRosterWhyNotice => 'préavis trop court';

  @override
  String get staffRosterWhyStarted => 'garde commencée';

  @override
  String get staffRosterWhyCap => 'plafond du mois atteint';

  @override
  String get staffRosterWhyLive => 'demande en cours';

  @override
  String get staffPostLeader => 'Chef d\'agrès';

  @override
  String get staffPostDriver => 'Conducteur';

  @override
  String get staffPostMedic => 'Secouriste';

  @override
  String get staffPostFirefighter => 'Sapeur';

  @override
  String get staffPostDiver => 'Plongeur';

  @override
  String get staffPostOperator => 'Opérateur';

  @override
  String get staffPostOther => 'Autre';

  @override
  String get staffCheckinTitle => 'Pointer';

  @override
  String get staffCheckinAsk =>
      'Votre garde commence : confirmez votre présence.';

  @override
  String get staffCheckinCode => 'Code du centre (sur l\'affiche)';

  @override
  String get staffCheckinByCode => 'Présent, par le code';

  @override
  String get staffCheckinByPlace => 'Présent, sur place';

  @override
  String get staffCheckinPrivacy =>
      'Votre position est lue une fois, au moment du toucher, pour vérifier que vous êtes au centre ; seule la distance est gardée. Aucun suivi.';

  @override
  String get staffCheckinWrongCode => 'Code erroné.';

  @override
  String get staffCheckinTooFar => 'Vous êtes trop loin du centre.';

  @override
  String get staffCheckinNoPlace => 'Position indisponible : utilisez le code.';

  @override
  String get staffCheckinPresent => 'présent';

  @override
  String get staffCheckinLateIn => 'présent en retard';

  @override
  String get staffCheckinPending => 'non pointé';

  @override
  String get staffCheckinLate => 'en retard';

  @override
  String get staffCheckinAbsent => 'absent';

  @override
  String get staffCheckinUpcoming => 'à venir';

  @override
  String get staffCrewTitle => 'L\'équipage de la garde';

  @override
  String get staffCrewConfirm => 'Confirmer';

  @override
  String get staffCrewMarkAbsent => 'Absent';

  @override
  String get staffCrewNoDuty => 'Aucune garde en cours.';

  @override
  String get bldTitle => 'Évaluation des bâtiments';

  @override
  String bldCardLine(String axis, int count, int waiting) {
    return 'Axe $axis · $count fiches, $waiting en attente';
  }

  @override
  String bldIntro(String axis) {
    return 'Cette intervention est rattachée à l\'axe $axis : une fiche par bâtiment inspecté. Vert utilisable, jaune usage limité, rouge accès interdit. La fiche est gardée sur le téléphone et envoyée au retour du réseau.';
  }

  @override
  String get bldNew => 'Nouvelle fiche';

  @override
  String bldAgain(String no) {
    return 'Réévaluer $no';
  }

  @override
  String get bldNearby => 'Bâtiments évalués près de vous';

  @override
  String bldNearbyLine(String colour, int metres) {
    return '$colour · à $metres m';
  }

  @override
  String bldMine(int count) {
    return 'Mes fiches ($count)';
  }

  @override
  String get bldWaiting => 'En attente du réseau';

  @override
  String get bldNone => 'Aucune fiche.';

  @override
  String get bldPlace => 'Position du bâtiment';

  @override
  String get bldPinHint =>
      'Position imprécise : déplacez la carte pour placer le bâtiment à la main.';

  @override
  String get bldAddress => 'Adresse ou description';

  @override
  String get bldSector => 'Quartier';

  @override
  String get bldUse => 'Usage';

  @override
  String get bldUseHome => 'Habitation';

  @override
  String get bldUseSchool => 'École';

  @override
  String get bldUseHealth => 'Santé';

  @override
  String get bldUsePublic => 'Public';

  @override
  String get bldUseShop => 'Commerce';

  @override
  String get bldUseWorship => 'Culte';

  @override
  String get bldUseIndustry => 'Industrie';

  @override
  String get bldUseFarm => 'Agricole';

  @override
  String get bldUseOther => 'Autre';

  @override
  String get bldStoreys => 'Étages';

  @override
  String get bldDwellings => 'Logements';

  @override
  String get bldSeen => 'Ce que l\'équipe a vu';

  @override
  String get bldNote => 'Note (écrite ou dictée)';

  @override
  String get bldRead => 'Lire la note en critères';

  @override
  String get bldReadDone => 'Critères ajoutés : vérifiez avant d\'enregistrer.';

  @override
  String get bldReadOffline =>
      'La lecture demande le réseau : cochez à la main.';

  @override
  String get bldColour => 'Couleur';

  @override
  String bldSuggested(String colour) {
    return 'La grille suggère : $colour';
  }

  @override
  String get bldRed => 'Rouge';

  @override
  String get bldYellow => 'Jaune';

  @override
  String get bldGreen => 'Vert';

  @override
  String get bldReason => 'Pourquoi plus léger que la grille ?';

  @override
  String get bldRestriction => 'Restriction (ex. : rez-de-chaussée seulement)';

  @override
  String get bldHabitable => 'On peut y dormir ce soir';

  @override
  String get bldTrapped => 'Personnes bloquées ou disparues';

  @override
  String bldPhotos(int count) {
    return 'Photos ($count)';
  }

  @override
  String get bldPhoto => 'Prendre une photo';

  @override
  String bldSave(String colour) {
    return 'Enregistrer la fiche ($colour)';
  }

  @override
  String get bldSaved => 'Fiche enregistrée : envoyée avec la mission.';

  @override
  String get bldErrNotInAxis =>
      'Cette intervention n\'est plus rattachée à un axe.';

  @override
  String get bldErrReason => 'Indiquez pourquoi la couleur est plus légère.';

  @override
  String get bldErrPhoto => 'Au moins une photo pour jaune et rouge.';

  @override
  String get bldErrPin => 'Placez le bâtiment sur la carte.';

  @override
  String get bldErrRestriction => 'Indiquez la restriction pour le jaune.';

  @override
  String get bldErrAddress => 'Indiquez l\'adresse ou une description.';

  @override
  String get bldErrBuilding => 'Ce bâtiment n\'est pas dans l\'axe.';

  @override
  String get bldErrFailed => 'La fiche n\'a pas pu être enregistrée.';

  @override
  String get staffSurveyTitle => 'Relevé de terrain';

  @override
  String staffSurveyLayers(int n) {
    return '$n couche(s) assignée(s)';
  }

  @override
  String get staffSurveyIntro =>
      'Tenez-vous sur place, appuyez sur « Ajouter ma position », remplissez la fiche puis confirmez. Le serveur fusionne, l\'administrateur tranche.';

  @override
  String staffSurveyWaiting(int n) {
    return '$n relevé(s) en attente d\'envoi';
  }

  @override
  String get staffSurveyNone => 'Aucune couche de relevé assignée.';

  @override
  String staffSurveyMine(int n) {
    return 'Mes relevés : $n';
  }

  @override
  String staffSurveyVia(String via) {
    return 'Via : $via';
  }

  @override
  String staffSurveyConfirmTitle(String one) {
    return 'Confirmer le relevé : $one';
  }

  @override
  String staffSurveyAccuracy(int m) {
    return 'Précision : $m m';
  }

  @override
  String get staffSurveyCancel => 'Annuler';

  @override
  String get staffSurveyConfirm => 'Confirmer';

  @override
  String get staffSurveyDelete => 'Supprimer';

  @override
  String get staffSurveyDeleteAsk => 'Supprimer ce relevé du téléphone ?';

  @override
  String get staffSurveyWithdrawAsk => 'Retirer ce relevé du serveur ?';

  @override
  String get staffSurveyRetry => 'Connexion impossible, réessayez.';

  @override
  String get staffSurveyHere => 'Ma position';

  @override
  String get staffSurveyNoLocation =>
      'Position indisponible : activez la localisation.';

  @override
  String get staffSurveyLocating => 'Localisation…';

  @override
  String get staffSurveyAddHere => 'Ajouter ma position';

  @override
  String get staffSurveyMineTitle => 'Mes relevés';

  @override
  String get staffSurveyNoCapture => 'Aucun relevé.';

  @override
  String get staffSurveyApprovedTitle => 'Validés et à jour';

  @override
  String get staffSurveyApprovedHere =>
      'Ce point est validé et à jour : inutile de le relever à nouveau.';

  @override
  String get staffSurveyPending => 'Sur le téléphone';

  @override
  String get staffSurveyReceived => 'Reçu';

  @override
  String get staffSurveyWeak => 'Précision faible';

  @override
  String get staffSurveyWithdrawn => 'Retiré';

  @override
  String get staffSurveyRefused => 'Non assigné à cette couche';

  @override
  String get staffSurveyClosed => 'Campagne close';

  @override
  String get staffSurveyYes => 'Oui';

  @override
  String get staffSurveyNo => 'Non';

  @override
  String get staffSurveyPhotoLater =>
      'La photo s\'ajoute depuis le tableau de bord.';

  @override
  String get staffSurveyNext => 'Suivant';

  @override
  String get unitLogTitle => 'Journal d\'activité de l\'unité';

  @override
  String get unitLogDraft => 'Se remplit seul pendant la mission';

  @override
  String get unitLogReview => 'Relisez-le, puis confirmez et signez';

  @override
  String unitLogConfirmedAt(String time) {
    return 'Confirmé et signé à $time';
  }

  @override
  String get unitLogStateDraft => 'Brouillon automatique';

  @override
  String get unitLogStateReview => 'En attente de vous';

  @override
  String get unitLogStateConfirmed => 'Confirmée et signée';

  @override
  String get unitLogLeader => 'Chef d\'unité';

  @override
  String get unitLogPeople => 'Personnel';

  @override
  String get unitLogVehicles => 'Engins et matériel';

  @override
  String get unitLogLines => 'Journal d\'activité';

  @override
  String get unitLogAddenda => 'Addenda après signature';

  @override
  String get unitLogAdd => 'Ajouter une ligne';

  @override
  String get unitLogAddendum => 'Ajouter un addendum';

  @override
  String get unitLogCorrect => 'Corriger cette ligne';

  @override
  String get unitLogCorrection => 'Correction';

  @override
  String get unitLogTime => 'Heure';

  @override
  String get unitLogKind => 'Ce qui s\'est passé';

  @override
  String get unitLogAbout => 'Concerne qui ou quoi';

  @override
  String get unitLogText => 'En mots';

  @override
  String get unitLogTextRequired => 'Écrivez-le en mots';

  @override
  String get unitLogSend => 'Enregistrer la ligne';

  @override
  String get unitLogConfirm => 'Confirmer et signer';

  @override
  String get unitLogStatement =>
      'Je confirme que cette fiche est exacte et complète.';

  @override
  String get unitLogPrint => 'La fiche en PDF';

  @override
  String get unitLogFailed => 'Non enregistré, réessayez';

  @override
  String get unitLogOutOfPeriod => 'Cette heure est hors de la mission';

  @override
  String get unitLogMissionOpen =>
      'Vous la confirmez une fois l\'engin libéré.';

  @override
  String get unitLogConfirmedNote =>
      'La fiche est confirmée : les nouvelles lignes sont des addenda datés.';

  @override
  String unitLogDigest(String digest) {
    return 'Empreinte $digest';
  }

  @override
  String get unitLogSourceVehicle => 'État de l\'engin';

  @override
  String get unitLogSourceMission => 'Journal de mission';

  @override
  String get unitLogSourceSitrep => 'Point de situation';

  @override
  String get unitLogSourcePar => 'Appel nominal';

  @override
  String get unitLogSourceLeader => 'Ajouté par le chef';

  @override
  String get unitLogKindWaterFuel => 'Eau ou carburant';

  @override
  String get unitLogKindCrewChange => 'Relève d\'équipage';

  @override
  String get unitLogKindInjury => 'Agent blessé';

  @override
  String get unitLogKindEquipment => 'Matériel en panne';

  @override
  String get unitLogKindCoordination => 'Coordination';

  @override
  String get unitLogKindRest => 'Repos de l\'équipe';

  @override
  String get unitLogKindOther => 'Autre';

  @override
  String get mapZoomIn => 'Zoom avant';

  @override
  String get mapZoomOut => 'Zoom arrière';

  @override
  String get mapHome => 'Revenir à la zone affichée';

  @override
  String get mapToStreet => 'Plan';

  @override
  String get mapToSatellite => 'Satellite';

  @override
  String get mapSatelliteOffline =>
      'L\'imagerie satellite demande une connexion à Internet';

  @override
  String get mapNoInternet => 'Hors ligne';

  @override
  String get mapPlaceNames => 'Noms des lieux';

  @override
  String get securingsTitle => 'Sécurisations';

  @override
  String get securingsMine => 'Mes sécurisations';

  @override
  String get securingPlanned => 'Programmée';

  @override
  String get securingRunning => 'En cours';

  @override
  String get securingMajor => 'Grand événement';

  @override
  String get securingResources => 'Moyens et postes';

  @override
  String get securingOnPost => 'Au poste';

  @override
  String get securingDocuments => 'Documents';

  @override
  String get securingCases => 'Cas';

  @override
  String get securingNoCase => 'Aucun cas';

  @override
  String get securingTimeline => 'Journal du chef';

  @override
  String get securingAddCase => 'Noter un cas';

  @override
  String get securingAddLine => 'Ajouter au journal';

  @override
  String get securingLogArrival => 'Arrivée';

  @override
  String get securingLogAway => 'Poste quitté';

  @override
  String get securingLogBack => 'Retour au poste';

  @override
  String get securingLogAttendance => 'Affluence réelle';

  @override
  String get securingLogIncident => 'Incident';

  @override
  String get securingLogSupport => 'Demande de renfort';

  @override
  String get securingLogPar => 'Appel du personnel';

  @override
  String get securingLogNote => 'Note';

  @override
  String get securingLogAlert => 'Alerte';

  @override
  String get securingLogLevel => 'Niveau';

  @override
  String get securingLogStatus => 'Statut';

  @override
  String get securingCaseMalaise => 'Malaise';

  @override
  String get securingCaseInjury => 'Blessure';

  @override
  String get securingCaseFall => 'Chute';

  @override
  String get securingCaseBurn => 'Brûlure';

  @override
  String get securingCaseCrush => 'Bousculade';

  @override
  String get securingCaseLostChild => 'Enfant perdu';

  @override
  String get securingCaseOther => 'Autre cas';

  @override
  String get securingCount => 'Nombre';

  @override
  String get securingSeverity => 'Gravité';

  @override
  String get securingPost => 'Poste';

  @override
  String get securingOutcome => 'Issue';

  @override
  String get securingOutcomeTreated => 'Traité sur place';

  @override
  String get securingOutcomeEvacuated => 'Évacué';

  @override
  String get securingOutcomeRefused => 'Refus de soins';

  @override
  String get securingConverted => 'Intervention';

  @override
  String get securingNote => 'Détails';

  @override
  String get securingSend => 'Envoyer';

  @override
  String get securingSendNow => 'Toucher pour envoyer';

  @override
  String get securingReport => 'Rapport de mission';

  @override
  String get securingReportDraft => 'Brouillon';

  @override
  String get securingReportSigned => 'Signé, en attente de la salle';

  @override
  String get securingReportReturned => 'Renvoyé par la salle';

  @override
  String get securingReportApproved => 'Validé par la salle';

  @override
  String get securingNarrative => 'Déroulement de la mission';

  @override
  String get securingDifficulties => 'Difficultés';

  @override
  String get securingRecommendations => 'Recommandations';

  @override
  String get securingPhoto => 'Ajouter une photo';

  @override
  String get securingSave => 'Enregistrer';

  @override
  String get securingSaved => 'Brouillon enregistré';

  @override
  String get securingSign => 'Signer le rapport';

  @override
  String get securingStatement =>
      'Je certifie ce rapport exact et complet à ma connaissance';

  @override
  String get securingFrozen => 'Le rapport signé ne se modifie plus.';

  @override
  String get securingNarrativeRequired =>
      'Écrivez au moins 10 caractères sur le déroulement';

  @override
  String get securingGone => 'Cette sécurisation est close';

  @override
  String get securingFailed => 'Envoi impossible, réessayez';

  @override
  String securingWaiting(int n) {
    return '$n en attente du réseau';
  }

  @override
  String securingPhotos(int n) {
    return '$n photos';
  }

  @override
  String securingReturnedNote(String note) {
    return 'Renvoyé par la salle : $note';
  }

  @override
  String get staffTrainingTitle => 'Ma formation';

  @override
  String get staffTrainingSub => 'Leçons et quiz hors ligne';

  @override
  String staffTrainingOpen(int count) {
    return '$count leçons à faire';
  }

  @override
  String get staffTrainingOfflineCopy => 'Copie conservée sur le téléphone';

  @override
  String staffTrainingWaiting(int count) {
    return '$count tentatives en attente du réseau';
  }

  @override
  String get staffTrainingAssigned => 'Mes leçons assignées';

  @override
  String get staffTrainingNoAssigned =>
      'Aucune leçon assignée pour l\'instant.';

  @override
  String get staffTrainingCertificates => 'Mes certificats';

  @override
  String staffTrainingLevel(int level) {
    return 'Niveau $level';
  }

  @override
  String staffTrainingCertUntil(String date) {
    return 'Valable jusqu\'au $date';
  }

  @override
  String get staffTrainingLibrary => 'Bibliothèque par axe';

  @override
  String staffTrainingMinutes(int minutes) {
    return '$minutes min';
  }

  @override
  String staffTrainingDue(String date) {
    return 'Échéance $date';
  }

  @override
  String staffTrainingBest(int pct) {
    return 'Meilleur score $pct %';
  }

  @override
  String get staffTrainingMedia => 'Vidéos et documents';

  @override
  String get staffTrainingVideo => 'Vidéo (réseau requis)';

  @override
  String get staffTrainingPdf => 'Document PDF (réseau requis)';

  @override
  String staffTrainingStartQuiz(int pct) {
    return 'Commencer le quiz (réussite $pct %)';
  }

  @override
  String get staffTrainingQuizPaused =>
      'Quiz suspendu : certaines questions sont en mise à jour. La leçon reste lisible.';

  @override
  String get staffTrainingQuiz => 'Quiz';

  @override
  String staffTrainingQuestion(int n, int total) {
    return 'Question $n sur $total';
  }

  @override
  String get staffTrainingSubmit => 'Valider les réponses';

  @override
  String staffTrainingPassed(int pct) {
    return 'Réussi : $pct %';
  }

  @override
  String staffTrainingFailed(int pct, int pass) {
    return '$pct %, réussite à $pass %. Relisez les paragraphes et réessayez.';
  }

  @override
  String staffTrainingWhy(String text) {
    return 'Explication : $text';
  }

  @override
  String get fieldMapTitle => 'Carte d\'intervention';

  @override
  String get fieldMapHint =>
      'Les symboles dessinés sur l\'intervention par le commandant et la salle.';

  @override
  String fieldMapCount(int count) {
    return '$count éléments sur la carte';
  }

  @override
  String get fieldMapAlert =>
      'Vous êtes dans une zone chaude et votre équipe n\'est pas inscrite à l\'appel de présence.';

  @override
  String fieldMapAlertOther(String team) {
    return '$team est dans une zone chaude sans appel de présence.';
  }

  @override
  String get fieldMapAlertAct => 'Inscrire mon équipe à l\'appel de présence';

  @override
  String get fieldMapFrozen =>
      'L\'intervention est close : sa carte est figée.';

  @override
  String get fieldMapDraw => 'Dessiner un symbole';

  @override
  String get fieldMapHintPoint => 'Touchez la carte pour le placer.';

  @override
  String get fieldMapHintLine => 'Touchez deux points ou plus.';

  @override
  String get fieldMapHintArea => 'Touchez trois points ou plus.';

  @override
  String get fieldMapText => 'Texte';

  @override
  String get fieldMapNumber => 'Nombre';

  @override
  String get fieldMapSave => 'Enregistrer sur la carte';

  @override
  String get fieldMapUndo => 'Annuler le dernier point';

  @override
  String get fieldMapCancel => 'Annuler';

  @override
  String get fieldMapWaiting => 'En attente du réseau';

  @override
  String get fieldMapSaved =>
      'Dessiné. Il parvient à la salle dès que le réseau le permet.';

  @override
  String get fieldMapFailed => 'La carte n\'a pas pu être mise à jour.';

  @override
  String get fieldMapElements => 'Éléments de la carte';

  @override
  String get fieldMapEmpty => 'Rien n\'est encore dessiné.';

  @override
  String get fieldMapDelete => 'Supprimer';

  @override
  String get fieldMapByRoom => 'Salle';

  @override
  String get fieldMapByField => 'Terrain';

  @override
  String get fieldMapLate => 'Reçu après la clôture';

  @override
  String fieldMapWarnings(int count) {
    return '$count adresses dangereuses à proximité';
  }

  @override
  String get fieldMapInsideZone => 'dans une zone dessinée';

  @override
  String get listSearch => 'Rechercher';

  @override
  String get listNoMatch => 'Aucun résultat pour cette recherche.';

  @override
  String get bodyAppTitle => 'Organisme partenaire';

  @override
  String get bodyAppIntro =>
      'Les directives du comité de crise et des autorités pour votre organisme. Accusez ici leur réception et leur exécution.';

  @override
  String get bodyAppInactive =>
      'Ce compte n\'est pas actif : l\'administrateur l\'a suspendu ou l\'organisme travaille de nouveau par téléphone.';

  @override
  String get bodyAppEmpty => 'Aucune directive pour votre organisme.';

  @override
  String get bodyAppDecision => 'Décision';

  @override
  String get bodyAppRecommendation => 'Recommandation';

  @override
  String get bodyAppIssued => 'Émise';

  @override
  String get bodyAppReceived => 'Reçue';

  @override
  String get bodyAppInProgress => 'En cours';

  @override
  String get bodyAppDone => 'Exécutée';

  @override
  String get bodyAppFailed => 'Impossible';

  @override
  String bodyAppSubUnit(String name) {
    return 'Sous-unité : $name';
  }

  @override
  String bodyAppRefused(String code) {
    return 'Non enregistré ($code).';
  }

  @override
  String get bodyMembersOpen => 'Membres de l\'organisme';

  @override
  String get bodyMembersTitle => 'Membres de l\'organisme';

  @override
  String get bodyMembersIntro =>
      'En tant que gestionnaire des comptes, vous soumettez et tenez la liste des membres. L\'administrateur système accepte ou refuse chaque compte.';

  @override
  String get bodyMembersEmpty => 'Aucun membre dans la liste.';

  @override
  String get bodyMembersAdd => 'Ajouter';

  @override
  String get bodyMembersEdit => 'Modifier';

  @override
  String get bodyMembersArchive => 'Archiver';

  @override
  String get bodyMembersArchiveReason => 'Motif de l\'archivage';

  @override
  String get bodyMembersSave => 'Enregistrer';

  @override
  String get bodyMembersCancel => 'Annuler';

  @override
  String get bodyMembersName => 'Nom complet';

  @override
  String get bodyMembersUsername => 'Nom d\'utilisateur';

  @override
  String get bodyMembersPhone => 'Téléphone';

  @override
  String get bodyMembersEmail => 'E-mail';

  @override
  String get bodyMembersJobTitle => 'Fonction';

  @override
  String get bodyMembersSubUnit => 'Sous-unité';

  @override
  String get bodyMembersManager => 'Gestionnaire des comptes';

  @override
  String get bodyMembersPending => 'En attente de l\'administrateur';

  @override
  String get bodyMembersActive => 'Actif';

  @override
  String get bodyMembersSuspended => 'Suspendu';

  @override
  String get bodyMembersRefused => 'Refusé ou retiré';

  @override
  String get bodyMembersFull =>
      'L\'organisme a atteint son plafond de comptes : l\'administrateur système le relève.';

  @override
  String bodyMembersCap(int used, int cap) {
    return 'Comptes $used sur $cap';
  }

  @override
  String bodyMembersRefusedCode(String code) {
    return 'Non enregistré ($code).';
  }

  @override
  String get bodySeatsOpen => 'Ma représentation au comité de crise';

  @override
  String get bodySeatsTitle => 'Représentation au comité de crise';

  @override
  String get bodySeatsIntro =>
      'La représentation de votre organisme dans la crise ouverte : les signalements orientés vers votre champ, et vos points sur ce seul champ.';

  @override
  String get bodySeatsEmpty => 'Aucune représentation ouverte pour vous.';

  @override
  String get bodySeatsRouted => 'Signalements orientés';

  @override
  String get bodySeatsNoRouted => 'Aucun signalement orienté.';

  @override
  String get bodySeatsInfo => 'Pour information';

  @override
  String get bodySeatsRequest => 'Demande d\'intervention';

  @override
  String get bodySeatsReceive => 'Reçu';

  @override
  String get bodySeatsReceived => 'Réception enregistrée';

  @override
  String get bodySeatsUpdates => 'Points';

  @override
  String get bodySeatsNoUpdates => 'Aucun point.';

  @override
  String get bodySeatsPost => 'Envoyer un point';

  @override
  String get bodySeatsDone => 'Réalisé';

  @override
  String get bodySeatsNeeds => 'Besoins';

  @override
  String get bodySeatsDifficulties => 'Difficultés';

  @override
  String get bodySeatsTally => 'Bilan du champ';

  @override
  String get bodySeatsMeans => 'Moyens engagés';

  @override
  String get bodySeatsMeansPersonnel => 'Personnels';

  @override
  String get bodySeatsMeansVehicles => 'Véhicules';

  @override
  String get bodySeatsMeansAircraft => 'Aéronefs';

  @override
  String get bodySeatsMeansBoats => 'Embarcations';

  @override
  String get bodySeatsMeansMachines => 'Engins';

  @override
  String get bodySeatsShared => 'Partagé avec les organismes';

  @override
  String get bodySeatsCommittee => 'Pour le comité seulement';

  @override
  String get bodySeatsSend => 'Envoyer';

  @override
  String get bodySeatsEmptyUpdate =>
      'Remplissez au moins une partie ou un moyen.';

  @override
  String get bodyMemoryOpen => 'Mémoire des axes clos';

  @override
  String get bodyMemoryIntro =>
      'Les axes de crise que le commandant a clos puis ouverts à votre organisme à sa demande, en lecture seule : une mémoire nationale à consulter.';

  @override
  String get bodyMemoryEmpty => 'Aucun axe clos ouvert à votre organisme.';

  @override
  String bodyMemoryFigures(
    int incidents,
    int deceased,
    int injured,
    int rescued,
    int evacuated,
  ) {
    return 'Interventions $incidents · Décès $deceased · Blessés $injured · Secourus $rescued · Évacués $evacuated';
  }

  @override
  String bodyMemoryHours(String hours) {
    return 'Durée $hours h';
  }

  @override
  String get bodyMemoryPartial => 'Clos partiellement';

  @override
  String get bookletsTitle => 'Livrets de sensibilisation';

  @override
  String get bookletsIntro =>
      'Livrets à imprimer et à distribuer : la participation communautaire à la prévention et à la sécurité, et le guide de l’animateur des séances.';

  @override
  String bookletsMeta(int pages, String size) {
    return '$pages pages · $size Mo · PDF';
  }

  @override
  String get bookletsOpenFailed => 'Impossible d’ouvrir le livret.';

  @override
  String get bookletsWord => 'Word';

  @override
  String get partnerAppTitle => 'e-Himaya Partenaire';

  @override
  String get partnerTabRequests => 'Demandes';

  @override
  String get partnerTabMap => 'Carte';

  @override
  String get partnerTabDirectives => 'Directives';

  @override
  String get partnerTabAccount => 'Mon compte';

  @override
  String get partnerMapIntro =>
      'Seules les interventions adressées à votre organisme. Les positions des équipes ne s\'affichent que sur une demande adressée à votre organisme.';

  @override
  String get partnerMapEmpty =>
      'Aucune intervention adressée à votre organisme.';

  @override
  String get partnerOnlyTitle =>
      'Cette application est réservée aux organismes partenaires';

  @override
  String get partnerOnlyBody =>
      'Votre compte n\'est pas celui d\'un membre d\'organisme partenaire. Utilisez l\'application e-Himaya Intervention.';

  @override
  String get partnerNoTabs =>
      'L\'administrateur a masqué tous les onglets pour votre compte.';

  @override
  String get partnerAccountBody => 'Organisme';

  @override
  String get partnerAccountMember => 'Membre';

  @override
  String get bodyRequestsOpen => 'Demandes de l\'organisme';

  @override
  String get bodyRequestsTitle => 'Demandes';

  @override
  String get bodyRequestsIntro =>
      'Les interventions que la salle a partagées avec votre organisme, les demandes d\'un autre organisme et les vôtres. Répondez par étapes ; la salle suit chaque demande.';

  @override
  String get bodyRequestsEmpty => 'Aucune demande pour l\'instant.';

  @override
  String get bodyRequestsAdd => 'Nouvelle demande';

  @override
  String get bodyRequestIn => 'Reçue';

  @override
  String get bodyRequestOut => 'Envoyée';

  @override
  String get bodyRequestPending => 'Non reçue';

  @override
  String get bodyRequestReceived => 'Reçue';

  @override
  String get bodyRequestAccepted => 'Acceptée';

  @override
  String get bodyRequestEnRoute => 'En route';

  @override
  String get bodyRequestOnScene => 'Sur place';

  @override
  String get bodyRequestDeclined => 'Refusée';

  @override
  String get bodyRequestRoomNew => 'En attente de la salle';

  @override
  String get bodyRequestRoomCreated => 'La salle a ouvert une intervention';

  @override
  String get bodyRequestRoomLinked => 'Rattachée par la salle';

  @override
  String get bodyRequestClosed => 'Clos';

  @override
  String get bodyRequestTeams => 'Nos équipes sur l\'intervention';

  @override
  String get bodyRequestMessageHint => 'Message court';

  @override
  String get bodyRequestSend => 'Envoyer';

  @override
  String get bodyRequestTo => 'À';

  @override
  String get bodyRequestToRoom => 'La salle';

  @override
  String get bodyRequestNature => 'Type';

  @override
  String get bodyRequestSupport => 'Demande de renfort';

  @override
  String get bodyRequestIncident => 'Signalement';

  @override
  String get bodyRequestTitleField => 'Objet';

  @override
  String get bodyRequestDescription => 'Détails';

  @override
  String get bodyRequestAddress => 'Adresse';

  @override
  String get bodyRequestHere => 'Joindre ma position';

  @override
  String get bodyRequestMeansField => 'Moyens';

  @override
  String get bodyRequestEtaField => 'Arrivée dans (minutes)';

  @override
  String get bodyRequestReasonField => 'Motif du refus';

  @override
  String bodyRequestFromTo(String from, String to) {
    return '$from → $to';
  }

  @override
  String bodyRequestMeans(String means) {
    return 'Moyens : $means';
  }

  @override
  String bodyRequestEta(String time) {
    return 'Arrivée prévue : $time';
  }

  @override
  String bodyRequestReason(String reason) {
    return 'Motif : $reason';
  }

  @override
  String get bodySmsTitle => 'Répondre par SMS court';

  @override
  String bodySmsOffer(String code, String step) {
    return 'Pas de connexion internet. Votre réponse « $step » part en code court ($code) dans un message signé vers le numéro de la plateforme ; appuyez sur Envoyer dans l\'app Messages.';
  }

  @override
  String get bodySmsSend => 'Envoyer par SMS';

  @override
  String get bodyHandoverOpen => 'Passer la mission';

  @override
  String get bodyHandoverWhat => 'Ce qui est passé';

  @override
  String get bodyHandoverSend => 'Passer';

  @override
  String get bodyHandoverInjured => 'Blessé passé';

  @override
  String get bodyHandoverFire => 'Feu passé';

  @override
  String get bodyHandoverScene => 'Site passé';

  @override
  String get bodyHandoverOther => 'Mission passée';

  @override
  String bodyHandedTo(String to, String step) {
    return 'Passée à $to : $step';
  }
}
