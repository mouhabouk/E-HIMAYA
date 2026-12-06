// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'e-Himaya';

  @override
  String get actionContinue => 'Continue';

  @override
  String get actionCancel => 'Cancel';

  @override
  String get actionSave => 'Save';

  @override
  String get actionLater => 'Later';

  @override
  String get actionRetry => 'Retry';

  @override
  String get copied => 'Tracking code copied.';

  @override
  String get copyTrackingCode => 'Copy tracking code';

  @override
  String callNumber(String number) {
    return 'Call $number';
  }

  @override
  String get charterTitle => 'Terms of use';

  @override
  String charterVersionLabel(String version) {
    return 'Version $version';
  }

  @override
  String get charterIntro =>
      'e-Himaya is the national platform for reporting emergencies to the Civil Protection. Before using it, please read how your data is handled and what your obligations are.';

  @override
  String get charterCheckbox =>
      'I have read and accept the terms of use, and I understand that a deliberate false report makes me legally liable.';

  @override
  String charterAcceptedOn(String date) {
    return 'Accepted on $date';
  }

  @override
  String get roleTitle => 'Who are you?';

  @override
  String get roleCitizen => 'Citizen';

  @override
  String get roleCitizenDesc =>
      'Report an emergency, send an SOS and follow your reports.';

  @override
  String get roleInstitution => 'Institution';

  @override
  String get roleInstitutionDesc =>
      'Public or private institution with a registered account.';

  @override
  String get institutionTitle => 'Institutions';

  @override
  String get institutionBody =>
      'Register your institution from the phone: your number and an SMS code, then your work e-mail and a code sent to it, then the card with the tax ID or the RNE number. The account stays “under review” until the administration confirms it.';

  @override
  String get institutionLogin => 'My institution has an account: sign in';

  @override
  String get citizenModeTitle => 'How do you want to report?';

  @override
  String get citizenAnonymous => 'Continue without an account';

  @override
  String get citizenAnonymousDesc =>
      'Fastest. No personal information is asked.';

  @override
  String get citizenRegister => 'Create an account';

  @override
  String get citizenRegisterDesc =>
      'Follow your reports on any device; your reports carry more weight.';

  @override
  String get citizenLogin => 'I already have an account';

  @override
  String get citizenLoginDesc => 'Sign in with your e-Himaya account.';

  @override
  String get changeRole => 'Change role';

  @override
  String get loginCancelled => 'Sign-in cancelled.';

  @override
  String get loginFailed =>
      'Sign-in failed. Check your connection and try again.';

  @override
  String get profileTitle => 'Complete your profile';

  @override
  String get profileIntro =>
      'This information will be used to verify your reports. You can complete it later from the settings.';

  @override
  String get profileFirstName => 'First name';

  @override
  String get profileLastName => 'Last name';

  @override
  String get profileCin => 'National ID card (CIN) number';

  @override
  String get profileCinHint => '8 digits';

  @override
  String profileCinStored(String last4) {
    return 'Saved CIN ends with $last4; enter it again to save changes.';
  }

  @override
  String get profilePhone => 'Phone number';

  @override
  String get profileGouvernorat => 'Gouvernorat';

  @override
  String get profileDelegation => 'Délégation';

  @override
  String get profileAddress => 'Address (optional)';

  @override
  String get profileSaved => 'Profile saved.';

  @override
  String get validationRequired => 'Required.';

  @override
  String get validationCin => 'The CIN has exactly 8 digits.';

  @override
  String get validationPhone => 'Enter the 8 digits after +216.';

  @override
  String get geoLoadFailed => 'Could not load the list.';

  @override
  String get navHome => 'Home';

  @override
  String get navReports => 'My reports';

  @override
  String get navSettings => 'Settings';

  @override
  String get homeTagline => 'In an emergency, every second counts.';

  @override
  String get homeNewReport => 'New report';

  @override
  String get homeNewReportDesc =>
      'Fire, flood, accident… with photos, video or voice.';

  @override
  String get homeEmergencyDesc =>
      'Call 198, 190, 197 or 193 directly, even offline.';

  @override
  String get homeTrackDesc => 'Follow a report with its tracking code.';

  @override
  String pendingSyncBanner(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count reports waiting to be sent',
      one: '1 report waiting to be sent',
    );
    return '$_temp0';
  }

  @override
  String get sosButtonLabel => 'SOS';

  @override
  String get sosHint => 'Tap twice or hold to send your position.';

  @override
  String get sosArmed => 'Tap again to send the SOS.';

  @override
  String get sosSending => 'Sending SOS…';

  @override
  String get sosConfirmTitle => 'Send an SOS?';

  @override
  String get sosConfirmBody =>
      'Your current position will be sent to the Civil Protection.';

  @override
  String get sosConfirmAction => 'Send SOS';

  @override
  String get sosNoLocation =>
      'Your position is not available. Enable location, or call the Civil Protection.';

  @override
  String get sosQueuedTitle => 'SOS saved';

  @override
  String get anonBlockedBody =>
      'Reporting without an account is suspended on this device. Create an account to keep reporting.';

  @override
  String get emergencyTitle => 'Emergency numbers';

  @override
  String get emergencyIntro =>
      'Calls go directly through your SIM card, even without internet.';

  @override
  String get emergencyCivilProtection => 'Civil Protection';

  @override
  String get emergencySamu => 'Emergency medical service (SAMU)';

  @override
  String get emergencyPolice => 'Police emergency';

  @override
  String get emergencyNationalGuard => 'National Guard';

  @override
  String emergencyCallSemantics(String name, String number) {
    return 'Call $name, $number';
  }

  @override
  String get dialFailed => 'This device cannot place calls.';

  @override
  String get categorySos => 'SOS';

  @override
  String get categoryFire => 'Fire';

  @override
  String get categoryFlood => 'Flood';

  @override
  String get categoryTrafficAccident => 'Traffic accident';

  @override
  String get categoryDrowning => 'Drowning';

  @override
  String get categoryLandslide => 'Landslide';

  @override
  String get categoryEarthquake => 'Earthquake';

  @override
  String get categoryChemicalLeak => 'Chemical leak';

  @override
  String get categoryMedical => 'Medical emergency';

  @override
  String get categoryOther => 'Other';

  @override
  String get statusReceived => 'Received';

  @override
  String get statusInProgress => 'Being processed';

  @override
  String get statusIntervened => 'Intervened';

  @override
  String get statusOngoing => 'Intervention ongoing';

  @override
  String get statusClosed => 'Closed';

  @override
  String get statusRejected => 'Rejected';

  @override
  String get statusUnknown => 'Unknown status';

  @override
  String get newReportTitle => 'New report';

  @override
  String get chooseCategory => 'What is happening?';

  @override
  String get reportLocation => 'Location';

  @override
  String get locationLocating => 'Locating…';

  @override
  String locationAccuracy(int meters) {
    return 'Position found, accuracy ±$meters m';
  }

  @override
  String get locationManual => 'Position set on the map';

  @override
  String get locationAdjustHint =>
      'Move the map to place the pin exactly on the incident.';

  @override
  String get locationUnavailable =>
      'No GPS position yet. Place the pin on the map or try again.';

  @override
  String get locationPermissionDenied =>
      'Location is off or not allowed. Place the pin on the map.';

  @override
  String get locationOutsideTunisia => 'The location must be in Tunisia.';

  @override
  String get locationRefresh => 'Use my position';

  @override
  String get mapPinSemantics => 'Report location pin';

  @override
  String get reportDescription => 'Description (optional)';

  @override
  String get reportDescriptionHint =>
      'What do you see? Are there injured people?';

  @override
  String get reportAttachments => 'Photos, videos and voice message';

  @override
  String get attachTakePhoto => 'Take a photo';

  @override
  String get attachPickPhoto => 'Photo gallery';

  @override
  String get attachRecordVideo => 'Record a video';

  @override
  String get attachPickVideo => 'Choose a video';

  @override
  String attachmentPhoto(int n) {
    return 'Photo $n';
  }

  @override
  String attachmentVideo(int n) {
    return 'Video $n';
  }

  @override
  String attachmentTooLarge(int maxMb) {
    return 'This file is too large (maximum $maxMb MB).';
  }

  @override
  String get attachmentUnsupported => 'This file format is not accepted.';

  @override
  String attachmentLimit(int max) {
    return 'At most $max files per report.';
  }

  @override
  String get removeAttachment => 'Remove attachment';

  @override
  String get pickerFailed => 'Could not open the camera or the gallery.';

  @override
  String get audioTitle => 'Voice message';

  @override
  String get audioMaxDuration => '5 minutes max.';

  @override
  String get audioRecord => 'Record';

  @override
  String get audioStop => 'Stop';

  @override
  String get audioPlay => 'Play the recording';

  @override
  String get audioPause => 'Pause';

  @override
  String get audioReRecord => 'Record again';

  @override
  String get audioDelete => 'Delete the recording';

  @override
  String audioRecording(String duration) {
    return 'Recording… $duration';
  }

  @override
  String get audioPermissionDenied => 'Microphone access was refused.';

  @override
  String get audioFailed => 'The recording could not start.';

  @override
  String get reportSubmit => 'Send report';

  @override
  String get reportNeedsLocation =>
      'Wait for your position or place the pin on the map.';

  @override
  String get reportOfflineNote =>
      'Without network, the report is saved encrypted on the phone and sent automatically later.';

  @override
  String get reportSaveFailed => 'The report could not be saved. Try again.';

  @override
  String get reportQueuedTitle => 'Report saved';

  @override
  String get reportTempCodeLabel => 'Temporary code';

  @override
  String get reportQueuedBody =>
      'Keep this code. It will be replaced by the final tracking code as soon as the Civil Protection receives your report.';

  @override
  String get reportReceivedBody =>
      'Your report was received by the Civil Protection. Use this code to follow it.';

  @override
  String get reportBackHome => 'Back to home';

  @override
  String get temporaryCodeNote => 'Temporary code, waiting to be sent';

  @override
  String get myReportsTitle => 'My reports';

  @override
  String get myReportsEmpty => 'No reports yet.';

  @override
  String get myReportsOffline => 'Could not refresh from the server.';

  @override
  String get reportPendingSync => 'Waiting to be sent';

  @override
  String get reportConflict => 'Server version kept';

  @override
  String get reportFailed => 'Not accepted';

  @override
  String get reportBlocked => 'Account required';

  @override
  String reportUploadingMedia(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count attachments being sent',
      one: '1 attachment being sent',
    );
    return '$_temp0';
  }

  @override
  String reportMediaRejected(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count attachments refused',
      one: '1 attachment refused',
    );
    return '$_temp0';
  }

  @override
  String get trackTitle => 'Track a report';

  @override
  String get trackingCodeLabel => 'Tracking code';

  @override
  String get trackHint => 'EH-26-61-0004821';

  @override
  String get trackAction => 'Track';

  @override
  String get trackInvalid => 'Enter a code like EH-26-61-0004821.';

  @override
  String get trackHistory => 'History';

  @override
  String receivedAt(String date) {
    return 'Received on $date';
  }

  @override
  String get settingsTitle => 'Settings';

  @override
  String get settingsLanguage => 'Language';

  @override
  String get languageArabic => 'العربية';

  @override
  String get languageFrench => 'Français';

  @override
  String get languageEnglish => 'English';

  @override
  String get settingsTheme => 'Appearance';

  @override
  String get themeSystem => 'Same as the phone';

  @override
  String get themeLight => 'Light';

  @override
  String get themeDark => 'Dark';

  @override
  String get settingsIdentity => 'Identity';

  @override
  String get identityAnonymous => 'Without account (this device)';

  @override
  String get identityRegistered => 'Signed in';

  @override
  String identityRegisteredAs(String name) {
    return 'Signed in as $name';
  }

  @override
  String get identityNone => 'Not signed in';

  @override
  String get settingsRegister => 'Create an account';

  @override
  String get settingsProfile => 'My profile';

  @override
  String get settingsLogout => 'Sign out';

  @override
  String get logoutConfirmTitle => 'Sign out?';

  @override
  String get logoutConfirmBody =>
      'Reports waiting to be sent stay on this phone and will be sent after you sign in again or choose to continue without an account.';

  @override
  String get settingsCharter => 'Terms of use';

  @override
  String get errorAuthenticationRequired =>
      'Your session has expired. Please sign in again.';

  @override
  String get errorInvalidDeviceKey =>
      'This device could not be identified. Restart the app.';

  @override
  String get errorAnonBlocked =>
      'Reporting without an account is suspended on this device. Please create an account.';

  @override
  String get errorAccountSuspended => 'Your account is suspended.';

  @override
  String get errorConsentRequired =>
      'Please accept the terms of use before reporting.';

  @override
  String get errorRateLimited => 'Too many requests. Please wait a moment.';

  @override
  String get errorUnknownCharterVersion =>
      'The terms of use have changed. Please read them again.';

  @override
  String get errorClientUuidConflict =>
      'This report conflicts with another one on the server.';

  @override
  String get errorNotFound => 'Not found. Check the code.';

  @override
  String get errorValidation => 'Some information is invalid.';

  @override
  String get errorNetwork =>
      'No connection to the server. It will be retried automatically.';

  @override
  String get errorServer => 'The service is temporarily unavailable.';

  @override
  String get errorUnknown => 'Something went wrong.';

  @override
  String get errorMediaRefused => 'The attachment was refused.';

  @override
  String get errorMediaTooLarge => 'The attachment is too large.';

  @override
  String get errorUnsupportedMediaType =>
      'This attachment format is not accepted.';

  @override
  String get errorTooManyMedia =>
      'This report already has the maximum number of attachments.';

  @override
  String get errorUploadWindowClosed =>
      'Attachments can only be added within 24 hours of the report.';

  @override
  String get errorMediaRejected =>
      'The attachment was damaged in transfer and was refused.';

  @override
  String get errorOrgNotFound =>
      'This institution was not found or you are no longer one of its members.';

  @override
  String get errorOrgNotActive =>
      'This institution is not active (under review, rejected or suspended): it cannot report.';

  @override
  String get errorOrgRoleRequired =>
      'Your role in this institution does not allow this action.';

  @override
  String get reportAsTitle => 'Report as';

  @override
  String get reportAsSelf => 'Myself';

  @override
  String get reportAsInstitutionUnnamed => 'Institution';

  @override
  String get reportOrgRefused => 'Refused for the institution';

  @override
  String get reportOrgNotFoundBody =>
      'This report could not be sent on behalf of the institution: it was not found or you are no longer one of its members. It is kept on this phone. You can send it as yourself.';

  @override
  String get reportOrgNotActiveBody =>
      'This report could not be sent on behalf of the institution because it is not active. It is kept on this phone. You can send it as yourself.';

  @override
  String get reportResendAsSelf => 'Send as myself';

  @override
  String get reportResentAsSelf => 'The report will be sent as yourself.';

  @override
  String get settingsSosReportAs => 'SOS';

  @override
  String get settingsSosReportAsHint => 'The SOS button sends the alert as:';

  @override
  String get myInstitutionTitle => 'My institution';

  @override
  String get myInstitutionsTitle => 'My institutions';

  @override
  String get myInstitutionsEmpty => 'You do not belong to any institution.';

  @override
  String get homeInstitutionDesc =>
      'Safety card, team and reports of your institution';

  @override
  String get orgKindIndustrial => 'Industrial';

  @override
  String get orgKindOther => 'Other';

  @override
  String get orgStatusPendingReview => 'Under review';

  @override
  String get orgStatusActive => 'Active';

  @override
  String get orgStatusRejected => 'Rejected';

  @override
  String get orgStatusSuspended => 'Suspended';

  @override
  String get orgFamilyHighRise => 'High-rise building';

  @override
  String get orgFamilyIndustrial => 'Industrial establishment';

  @override
  String get orgFamilyErp => 'Building open to the public';

  @override
  String get orgFamilyWorkplace => 'Workplace';

  @override
  String orgErpCategory(int category) {
    return 'category $category';
  }

  @override
  String get orgTeamRepresentative => 'Representative';

  @override
  String get orgTeamMember => 'Member';

  @override
  String get trainingValid => 'valid';

  @override
  String get trainingExpiring => 'expiring soon';

  @override
  String get trainingExpired => 'expired';

  @override
  String get trainingUnknown => 'unknown';

  @override
  String orgTraining(String status) {
    return 'Training: $status';
  }

  @override
  String get orgCapacity => 'Capacity (maximum number of people)';

  @override
  String get orgAddress => 'Address';

  @override
  String get orgClassification => 'Classification';

  @override
  String get orgClassificationProvisional =>
      'Provisional: computed with thresholds still to be validated by the Civil Protection.';

  @override
  String get orgAlerts => 'Alerts';

  @override
  String orgAlertsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count alerts',
      one: '1 alert',
    );
    return '$_temp0';
  }

  @override
  String get orgNoAlerts => 'No alert';

  @override
  String get orgSafetyTeam => 'Safety team';

  @override
  String get orgTeamEmpty => 'No safety team registered.';

  @override
  String orgCallMember(String name) {
    return 'Call $name';
  }

  @override
  String orgHazmatTitle(int count) {
    return 'Hazardous materials ($count)';
  }

  @override
  String get orgHazmatEmpty => 'No hazardous material registered.';

  @override
  String orgUnNumber(String number) {
    return 'UN $number';
  }

  @override
  String orgOfflineCopy(String date) {
    return 'Offline: copy saved on $date.';
  }

  @override
  String get orgPortalNote =>
      'Detailed editing of the institution (card, team, hazardous materials, documents, certificate) is done on the institutions portal.';

  @override
  String get orgOpenPortal => 'Open the portal';

  @override
  String get orgPortalUnavailable =>
      'The portal could not be opened on this phone.';

  @override
  String get orgRecentReports => 'Recent reports of the institution';

  @override
  String get orgReportsEmpty => 'No report yet.';

  @override
  String orgReportBy(String name) {
    return 'By $name';
  }

  @override
  String get notificationsTitle => 'Notifications';

  @override
  String get activeAlertsTitle => 'Alerts in force';

  @override
  String get activeAlertsNone => 'No alert in force for your area.';

  @override
  String get inboxTitle => 'Messages';

  @override
  String get inboxEmpty => 'No message yet.';

  @override
  String get inboxNoIdentity =>
      'Choose how to use the app to receive messages.';

  @override
  String get inboxLoadMore => 'Show older messages';

  @override
  String get inboxAlertActive => 'Alert in force';

  @override
  String get inboxAlertEnded => 'Alert ended';

  @override
  String get alertTitle => 'Alert';

  @override
  String get alertOpen => 'Open the alert';

  @override
  String alertUntil(String time) {
    return 'Until $time';
  }

  @override
  String alertPublishedAt(String time) {
    return 'Issued $time';
  }

  @override
  String get alertNotActive => 'This alert has ended or was lifted.';

  @override
  String get alertAreaNational => 'Whole country';

  @override
  String get alertAreaZone => 'Zone drawn on the map';

  @override
  String alertAreaGouvernorats(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count gouvernorates',
      one: '1 gouvernorate',
    );
    return '$_temp0';
  }

  @override
  String get severityHigh => 'Red alert';

  @override
  String get severityMedium => 'Orange alert';

  @override
  String get severityLow => 'Yellow alert';

  @override
  String get severityExtreme => 'Extreme alert';

  @override
  String get hazardHeavyRain => 'Heavy rain';

  @override
  String get hazardFlood => 'Flood';

  @override
  String get hazardStorm => 'Storm';

  @override
  String get hazardWind => 'Strong wind';

  @override
  String get hazardHeatWave => 'Heat wave';

  @override
  String get hazardColdWave => 'Cold wave';

  @override
  String get hazardSea => 'Rough sea';

  @override
  String get hazardForestFire => 'Forest fire';

  @override
  String get hazardChemical => 'Chemical hazard';

  @override
  String get hazardOther => 'Other hazard';

  @override
  String get topicActivity => 'Activity';

  @override
  String get topicAwareness => 'Awareness';

  @override
  String get topicTraining => 'Training';

  @override
  String get topicWorldDay => 'World day';

  @override
  String get topicOther => 'Information';

  @override
  String get settingsAlerts => 'Alerts and notifications';

  @override
  String get settingsLocationAlerts => 'Alerts where I am';

  @override
  String get settingsLocationAlertsHelp =>
      'Uses the phone’s approximate position (about 1 km) to send you alerts for the area you are in.';

  @override
  String get channelAlerts => 'Urgent alerts';

  @override
  String get channelAlertsDesc =>
      'Civil Protection alerts and volunteer call-outs.';

  @override
  String get channelGeneral => 'Information';

  @override
  String get channelGeneralDesc =>
      'Follow-up of your reports and information messages.';

  @override
  String get pushSimulationBadge => 'Simulation mode';

  @override
  String get pushSimulationHelp =>
      'Push notifications come from the local simulator, not from Firebase. Nothing is delivered by a real push service.';

  @override
  String get tipsTitle => 'Safety tips';

  @override
  String get tipsIntro =>
      'What to do and what to avoid. Available without connection.';

  @override
  String get tipsDo => 'Do';

  @override
  String get tipsDont => 'Don’t';

  @override
  String get tipEarthquake => 'Earthquake';

  @override
  String get homeTipsDesc => 'The right actions in an emergency, even offline.';

  @override
  String get volunteerTitle => 'Volunteering';

  @override
  String get homeVolunteerDesc =>
      'Join the volunteers and answer call-outs near you.';

  @override
  String get volunteerIntro =>
      'Volunteers help the Civil Protection teams in emergencies, according to their skills. Your application is reviewed before you can be called out.';

  @override
  String get volunteerApply => 'Apply as a volunteer';

  @override
  String get volunteerApplication => 'My application';

  @override
  String get volunteerStatusPending => 'Under review';

  @override
  String get volunteerStatusApproved => 'Approved';

  @override
  String get volunteerStatusRejected => 'Rejected';

  @override
  String get volunteerStatusSuspended => 'Suspended';

  @override
  String get volunteerStatusWithdrawn => 'Withdrawn';

  @override
  String get volunteerPendingHelp =>
      'Your application will be reviewed by the Civil Protection. You will receive an e-mail with the decision.';

  @override
  String get volunteerApprovedHelp =>
      'You can declare yourself ready and receive call-outs near you.';

  @override
  String get volunteerRejectedHelp =>
      'Your application was not accepted. You can correct it and apply again.';

  @override
  String get volunteerSuspendedHelp =>
      'Your volunteering is suspended: you will not receive call-outs.';

  @override
  String get volunteerWithdrawnHelp =>
      'You have withdrawn. You can apply again at any time.';

  @override
  String volunteerReason(String reason) {
    return 'Reason: $reason';
  }

  @override
  String volunteerPeriodFrom(String from) {
    return 'From $from';
  }

  @override
  String volunteerPeriodRange(String from, String to) {
    return 'From $from to $to';
  }

  @override
  String get availabilityContinuous => 'Continuous';

  @override
  String get availabilityIntermittent => 'Intermittent';

  @override
  String get volunteerEdit => 'Edit my application';

  @override
  String get volunteerResubmit => 'Apply again';

  @override
  String get volunteerWithdraw => 'Withdraw';

  @override
  String get volunteerWithdrawConfirm =>
      'You will no longer receive call-outs and your position will no longer be shared.';

  @override
  String get volunteerReady => 'Ready to help';

  @override
  String get volunteerReadyHelp =>
      'While you are ready, the Civil Protection sees your position to call you out.';

  @override
  String volunteerReadyUntil(String time) {
    return 'Ready until $time';
  }

  @override
  String get volunteerReadyFor => 'For';

  @override
  String hoursShort(int hours) {
    return '$hours h';
  }

  @override
  String get volunteerLocationPrivacy =>
      'Your position is shared only while you are ready, is deleted when readiness ends and is never archived.';

  @override
  String get locationConsentTitle => 'Share your position while ready?';

  @override
  String get locationConsentBody =>
      'While you are ready, your position is sent to the Civil Protection of your gouvernorat so that it can call out the volunteers closest to an incident.\n\n• Who sees it: Civil Protection operators, on a map rounded to about 100 m; distances are rounded too.\n• How long: only while you are ready. It is kept in memory, deleted when readiness ends and never archived.\n• You can withdraw this consent at any time in this screen; readiness then ends at once.';

  @override
  String get locationConsentAccept => 'I agree';

  @override
  String get locationConsentSwitch => 'Share my position while ready';

  @override
  String get locationConsentSwitchOn =>
      'Consent given. Turning it off ends readiness and deletes your position.';

  @override
  String get locationConsentSwitchOff => 'Required to be ready.';

  @override
  String get locationConsentWithdrawn =>
      'Consent withdrawn: your position is deleted.';

  @override
  String get volunteerNoFix =>
      'Your position could not be determined. Try again outdoors.';

  @override
  String get volunteerSkills => 'Skills';

  @override
  String get volunteerSkillsRequired => 'Choose at least one skill.';

  @override
  String get volunteerOtherSkill => 'Other skill';

  @override
  String get volunteerAvailability => 'Availability';

  @override
  String get volunteerPeriod => 'Volunteering period';

  @override
  String get volunteerFrom => 'Start';

  @override
  String get volunteerTo => 'End';

  @override
  String get volunteerNoEnd => 'No end date';

  @override
  String get volunteerNotes => 'Notes (optional)';

  @override
  String get volunteerProfileNote =>
      'Your name, phone and gouvernorate are taken from your profile.';

  @override
  String get volunteerSubmit => 'Send my application';

  @override
  String get volunteerSubmitted => 'Application sent.';

  @override
  String get fieldRequired => 'Required';

  @override
  String get skillFirstAid => 'First aid';

  @override
  String get skillDiving => 'Diving';

  @override
  String get skillHeavyVehicles => 'Heavy vehicles';

  @override
  String get skillFirefighting => 'Firefighting';

  @override
  String get skillSearchRescue => 'Search and rescue';

  @override
  String get skillLogistics => 'Logistics';

  @override
  String get skillMedical => 'Medical';

  @override
  String get skillOther => 'Other';

  @override
  String get calloutsTitle => 'Call-outs';

  @override
  String get calloutsDesc => 'Requests for help near you.';

  @override
  String get calloutsEmpty => 'No call-out at the moment.';

  @override
  String get calloutAccept => 'I’m going';

  @override
  String get calloutDecline => 'Not available';

  @override
  String get calloutArrived => 'I’m on site';

  @override
  String get calloutEtaLabel => 'Arrival in (minutes)';

  @override
  String calloutEta(int minutes) {
    return 'Arrival in $minutes min';
  }

  @override
  String calloutSkill(String skill) {
    return 'Skill: $skill';
  }

  @override
  String calloutDistance(String distance) {
    return 'At $distance';
  }

  @override
  String get calloutAnswerSent => 'Awaiting your answer';

  @override
  String get calloutAnswerAccepted => 'On the way';

  @override
  String get calloutAnswerDeclined => 'Declined';

  @override
  String get calloutAnswerExpired => 'Expired';

  @override
  String get calloutAnswerArrived => 'On site';

  @override
  String distanceMeters(int meters) {
    return '$meters m';
  }

  @override
  String distanceKm(String km) {
    return '$km km';
  }

  @override
  String get errorRegistrationRequired => 'You need an account to volunteer.';

  @override
  String get errorNotVolunteer => 'You have not applied as a volunteer.';

  @override
  String get errorProfileIncomplete =>
      'Complete your profile (phone and gouvernorate) first.';

  @override
  String get errorInvalidPeriod =>
      'The period is invalid (end before start or more than two years ahead).';

  @override
  String get errorVolunteerNotApproved =>
      'Your volunteer application is not approved.';

  @override
  String get errorOutsidePeriod => 'Today is outside your volunteering period.';

  @override
  String get errorNotReady => 'You are no longer ready.';

  @override
  String get errorLocationRequired => 'Your position is needed to be ready.';

  @override
  String get errorLocationConsentRequired =>
      'Agree to share your position before being ready.';

  @override
  String get errorCalloutClosed => 'This call-out is closed.';

  @override
  String get errorEtaRequired => 'Enter a time between 1 and 600 minutes.';

  @override
  String get errorInvalidTransition => 'This action is no longer possible.';

  @override
  String get errorVersionConflict =>
      'Your data changed meanwhile. Reload and try again.';

  @override
  String get locationServiceDisabled => 'Location is turned off on this phone.';

  @override
  String get volunteerLocationDenied =>
      'Allow location access to declare yourself ready.';

  @override
  String get actionNotNow => 'Not now';

  @override
  String get channelCritical => 'Critical official alerts';

  @override
  String get channelCriticalDesc =>
      'The most severe alerts of the civil protection, heard even in Do Not Disturb (only if you allowed it).';

  @override
  String get alertCheckTitle => 'Alert delivery check';

  @override
  String get alertCheckSubtitle => 'What could keep alerts from reaching you';

  @override
  String get alertCheckIntro =>
      'Official alerts use their own sound, vibration and channel, separate from other apps. Some phone settings can still silence them: check them here.';

  @override
  String get alertCheckAllGood =>
      'Nothing blocks official alerts on this phone.';

  @override
  String get alertCheckFix => 'Fix';

  @override
  String get alertChannelSettings => 'Alert sound and vibration settings';

  @override
  String get issueNotificationsOff => 'Notifications are turned off';

  @override
  String get issueNotificationsOffHelp =>
      'Without notifications you will not receive alerts or call-outs.';

  @override
  String get issueChannelMuted => 'Official alerts are muted';

  @override
  String get issueChannelMutedHelp =>
      'The “Official alerts” category was lowered in the phone settings: it no longer rings nor pops up.';

  @override
  String get issueDnd => 'Do Not Disturb is on';

  @override
  String get issueDndHelp =>
      'Alerts may arrive silently. You can let the most severe official alerts through.';

  @override
  String get issueFullScreen => 'Full-screen alerts are not allowed';

  @override
  String get issueFullScreenHelp =>
      'The most severe alerts should open over the lock screen. Allow “full-screen notifications” for e-Himaya.';

  @override
  String get issueBatteryOptimized =>
      'Battery optimisation may delay call-outs';

  @override
  String get issueBatteryOptimizedHelp =>
      'You are on call: the phone may put the app to sleep and delay call-outs. Exempt e-Himaya while you volunteer.';

  @override
  String get issuePushUnavailable => 'Push notifications are unavailable';

  @override
  String get issuePushUnavailableHelp =>
      'This phone cannot receive pushes (for example without Google services): alerts are checked only while the app is open.';

  @override
  String get testAlertButton => 'Send a test alert';

  @override
  String get testAlertTitle => 'Test — official alert';

  @override
  String get testAlertBody =>
      'This is what an alert from the civil protection looks and sounds like. No action needed.';

  @override
  String get testAlertSent => 'Test alert sent.';

  @override
  String get criticalAlertsTitle => 'Critical alerts in Do Not Disturb';

  @override
  String get criticalAlertsIntro =>
      'You can let the most severe official alerts (danger to life: flood, fire, evacuation) ring even when Do Not Disturb is on.';

  @override
  String get criticalAlertsHow =>
      'Only alerts of the highest severity use this. The phone will ask you to give e-Himaya “Do Not Disturb access”; you can turn this off here at any time.';

  @override
  String get criticalAlertsEnable => 'Allow critical alerts';

  @override
  String get criticalAlertsEnabled =>
      'Critical alerts can ring in Do Not Disturb.';

  @override
  String get criticalAlertsDisable => 'Turn off';

  @override
  String get batteryExemptTitle => 'Keep call-outs on time';

  @override
  String get batteryExemptBody =>
      'You are on call. To save battery, the phone may put e-Himaya to sleep and deliver call-outs late. Exempting the app from battery optimisation avoids this; e-Himaya itself only uses location while it is open and you are ready.';

  @override
  String get batteryExemptAllow => 'Exempt the app';

  @override
  String get batterySaverTitle => 'Battery saver';

  @override
  String get batterySaverHelp =>
      'Checks less often for updates, shares your volunteer position less often and keeps large videos for Wi-Fi. Alerts and SOS are never delayed.';

  @override
  String get batterySaverAuto => 'Automatic (low battery)';

  @override
  String get batterySaverOn => 'Always on';

  @override
  String get batterySaverOff => 'Off';

  @override
  String get batterySaverActive => 'active';

  @override
  String get batterySaverInactive => 'inactive';

  @override
  String batteryLevel(int percent) {
    return 'battery $percent%';
  }

  @override
  String get pushCalloutTitle => 'Call-out';

  @override
  String get pushOpenToSee => 'Open the app to see the details.';

  @override
  String pushReportTitle(String code) {
    return 'Report $code';
  }

  @override
  String get myDataTitle => 'My data';

  @override
  String get myDataSubtitle => 'Download a copy or delete your account';

  @override
  String get myDataIntro =>
      'You can get a copy of all the personal data e-Himaya holds about you (profile, consents, reports, volunteer record, devices), at most 3 times a day. Keep the file private: it contains personal data.';

  @override
  String get myDataDownload => 'Download my data';

  @override
  String get myDataCopy => 'Copy';

  @override
  String get myDataCopied => 'Copied to the clipboard.';

  @override
  String get myDataSave => 'Save as file';

  @override
  String myDataSaved(String path) {
    return 'Saved: $path';
  }

  @override
  String get myDataSaveFailed => 'The file could not be saved.';

  @override
  String get deleteAccountTitle => 'Delete my account';

  @override
  String get deleteAccountSubtitle =>
      'Your personal data is erased; this cannot be undone.';

  @override
  String get deleteAccountExplain =>
      'Your profile, consents, devices and volunteer record are erased and your account is closed. Reports you sent are kept without your name, as the law requires. Everything stored on this phone is wiped and the app starts again from the beginning.';

  @override
  String get deleteAccountExplainAnonymous =>
      'This phone\'s anonymous identity is deleted on the server. Reports you sent are kept without any link to this phone, as the law requires. Everything stored on this phone is wiped and the app starts again from the beginning.';

  @override
  String get deleteAccountWord => 'DELETE';

  @override
  String deleteAccountTypeWord(String word) {
    return 'Type $word to confirm';
  }

  @override
  String get deleteAccountConfirm => 'Delete permanently';

  @override
  String get deleteAccountDone => 'Your account was deleted.';

  @override
  String get deleteAccountLastAdmin =>
      'You are the last administrator of an institution. Hand the administration over to another member first, then delete your account.';

  @override
  String get lockedAlertOpenApp => 'Unlock to open the app';

  @override
  String get liveBadge => 'LIVE';

  @override
  String get homeLive => 'Go live';

  @override
  String get homeLiveDesc => 'Show the incident live to the Civil Protection.';

  @override
  String get liveTitle => 'Live stream';

  @override
  String get liveIntro =>
      'The camera picture and the microphone sound go live to the Civil Protection operations room, are recorded and linked to your report. Your position is sent for as long as the stream lasts.';

  @override
  String get livePermissionRationale =>
      'Streaming needs the camera, the microphone and your location. Your phone asks for permission when you start; they are used only while streaming.';

  @override
  String get liveCategoryLabel => 'Incident type';

  @override
  String get liveStart => 'Start live';

  @override
  String get liveStop => 'Stop live';

  @override
  String get liveMute => 'Mute microphone';

  @override
  String get liveUnmute => 'Unmute microphone';

  @override
  String get liveSwitchCamera => 'Switch camera';

  @override
  String get livePreparing => 'Preparing the live stream…';

  @override
  String get liveConnecting => 'Connecting to the video server…';

  @override
  String liveReconnecting(int attempt, int max) {
    return 'Connection lost. Attempt $attempt of $max…';
  }

  @override
  String get liveWeakNetwork =>
      'The network is too weak for live video. You can record a short clip and send it instead.';

  @override
  String get liveLocationOff =>
      'Location is off: your position is not sent during the stream.';

  @override
  String get liveLocationOn => 'Position shared while live';

  @override
  String liveEndsIn(String time) {
    return 'The stream stops automatically in $time';
  }

  @override
  String liveReportCode(String code) {
    return 'Report $code';
  }

  @override
  String liveSemanticsOnAir(String duration) {
    return 'Live for $duration';
  }

  @override
  String get liveEndedTitle => 'Live stream ended';

  @override
  String get liveEndedByUser =>
      'You stopped the stream. The recording is kept with your report.';

  @override
  String get liveEndedByOperator =>
      'The operator ended the stream. Thank you, the pictures arrived.';

  @override
  String liveEndedMaxDuration(int minutes) {
    return 'The stream reached its maximum length ($minutes min).';
  }

  @override
  String get liveEndedByServer => 'The platform ended the stream.';

  @override
  String get liveEndedLocked =>
      'The stream stopped because the phone went back to the lock screen.';

  @override
  String liveDuration(String duration) {
    return 'Duration: $duration';
  }

  @override
  String get liveFailedTitle => 'Live stream not possible';

  @override
  String get liveFailNoLocation =>
      'Your position could not be found, so the report cannot be created. Call 198.';

  @override
  String get liveFailReportNotSent =>
      'Your report is saved on the phone and will be sent when the network is back. You can record a clip to attach to it.';

  @override
  String get liveFailPermission =>
      'Camera or microphone access was refused. Allow it in the phone settings to stream.';

  @override
  String get liveFailCamera =>
      'The camera is not available (another app may be using it).';

  @override
  String get liveFailConnection =>
      'The video server could not be reached after several attempts.';

  @override
  String get liveFailLocked =>
      'Live streaming is not available from the alert over the lock screen. Unlock the phone first.';

  @override
  String get liveFallbackTitle => 'Send a video clip instead';

  @override
  String get liveFallbackBody =>
      'Record a clip of up to 60 seconds: it is uploaded automatically with your report, even on a weak network.';

  @override
  String get liveRecordClip => 'Record a clip (60 s)';

  @override
  String get liveClipQueued =>
      'The clip is saved and will be sent with your report.';

  @override
  String get liveClipFailed => 'The clip could not be saved.';

  @override
  String get liveRetry => 'Try again';

  @override
  String get liveOpenSettings => 'Open settings';

  @override
  String get liveDone => 'Done';

  @override
  String get liveLeaveTitle => 'Stop the live stream?';

  @override
  String get liveLeaveBody =>
      'The stream is on. Leaving stops sending the picture and your position.';

  @override
  String get liveSimulationBadge => 'Simulation mode';

  @override
  String get liveSimulationHelp =>
      'This stream goes through the simulation platform and reaches no real operations room.';

  @override
  String get reportGoLive => 'Go live for this report';

  @override
  String get errorStreamAlreadyActive =>
      'A live stream is already running for this report.';

  @override
  String get errorStreamNotActive => 'This live stream is over.';

  @override
  String get errorReportClosed =>
      'This report is closed: a live stream cannot be opened on it.';

  @override
  String get weatherTitle => 'Weather near you';

  @override
  String get weatherLoading => 'Loading the weather…';

  @override
  String get weatherNoLocation =>
      'Allow location access to see the weather where you are.';

  @override
  String get weatherUseLocation => 'Use my location';

  @override
  String get weatherOutsideCoverage =>
      'The weather forecast covers Tunisia only.';

  @override
  String get weatherOffline =>
      'No internet: the weather will be shown when the connection is back.';

  @override
  String get weatherUnavailable => 'The weather could not be loaded.';

  @override
  String get weatherRetry => 'Retry';

  @override
  String get weatherNotRefreshed =>
      'Not refreshed: showing the last data received.';

  @override
  String weatherUpdated(String time) {
    return 'Updated $time';
  }

  @override
  String weatherCachedAt(String time) {
    return 'Offline copy from $time';
  }

  @override
  String get weatherNow => 'Now';

  @override
  String get weatherNextHours => 'Next hours';

  @override
  String weatherTemperature(String value) {
    return '$value °C';
  }

  @override
  String weatherWind(String speed) {
    return 'Wind $speed km/h';
  }

  @override
  String weatherGusts(String speed) {
    return 'gusts $speed km/h';
  }

  @override
  String weatherHumidity(String value) {
    return 'Humidity $value%';
  }

  @override
  String weatherRain(String value) {
    return 'Rain $value mm/h';
  }

  @override
  String weatherRain24h(String value) {
    return '$value mm over 24 h';
  }

  @override
  String weatherFireDanger(String level) {
    return 'Fire danger: $level';
  }

  @override
  String get weatherFireLow => 'low';

  @override
  String get weatherFireModerate => 'moderate';

  @override
  String get weatherFireHigh => 'high';

  @override
  String get weatherFireVeryHigh => 'very high';

  @override
  String get weatherFireExtreme => 'extreme';

  @override
  String weatherHeavyRain(String level) {
    return 'Heavy rain: $level';
  }

  @override
  String get weatherRainWatch => 'watch';

  @override
  String get weatherRainWarning => 'warning';

  @override
  String get weatherCondClear => 'Clear sky';

  @override
  String get weatherCondCloudy => 'Cloudy';

  @override
  String get weatherCondFog => 'Fog';

  @override
  String get weatherCondRain => 'Rain';

  @override
  String get weatherCondSnow => 'Snow';

  @override
  String get weatherCondStorm => 'Thunderstorm';

  @override
  String get weatherAlertsTitle => 'Weather alerts in force';

  @override
  String weatherSource(String source) {
    return 'Data: $source';
  }

  @override
  String get weatherSimulationBadge => 'Simulation mode';

  @override
  String get weatherSimulationHelp =>
      'These weather values are simulated, not real measurements.';

  @override
  String get offlineFallbackTitle => 'No internet connection';

  @override
  String get offlineFallbackBody =>
      'Your report is saved on the phone and will be sent automatically when the internet is back. To alert the civil protection now:';

  @override
  String get offlineSendSms => 'Send by SMS';

  @override
  String get offlineSmsHelp =>
      'Opens your SMS app with a short message (type and position of the report). You press Send yourself.';

  @override
  String get offlineSmsFee =>
      'Your operator may charge the price of a standard SMS.';

  @override
  String get offlineSmsFailed => 'The SMS app could not be opened. Call 198.';

  @override
  String get rewardsTitle => 'My rewards';

  @override
  String get homeRewardsDesc =>
      'Points, badges and certificates earned by useful reports.';

  @override
  String get rewardsBalanceLabel => 'Points balance';

  @override
  String get rewardsNoBadge => 'No badge yet';

  @override
  String rewardsCurrentBadge(String badge) {
    return 'Current badge: $badge';
  }

  @override
  String rewardsNextBadge(String badge, int points) {
    return 'Next badge, $badge: $points points to go';
  }

  @override
  String get rewardsTopBadge =>
      'You hold the highest badge. Thank you for your vigilance.';

  @override
  String get rewardsConfirmNote =>
      'Silver, gold and ambassador badges appear once a civil protection officer has confirmed them.';

  @override
  String get badgeBronze => 'Bronze';

  @override
  String get badgeSilver => 'Silver';

  @override
  String get badgeGold => 'Gold';

  @override
  String get badgeAmbassador => 'Ambassador';

  @override
  String get rewardsPausedTitle => 'Points paused';

  @override
  String get rewardsPausedBody =>
      'A disaster level is in force. New points are kept and will be added when the level drops.';

  @override
  String rewardsPendingPoints(int points) {
    return 'Points waiting: $points';
  }

  @override
  String get rewardsHistoryTitle => 'History';

  @override
  String get rewardsHistoryEmpty =>
      'No points yet. Points are added when a report you sent is verified and closed.';

  @override
  String get rewardsShowMore => 'Show more';

  @override
  String get pointsReasonReportVerified => 'Verified report';

  @override
  String get pointsReasonHelpedRescue => 'Report that helped a rescue';

  @override
  String get pointsReasonAccurateCategory => 'Right category chosen';

  @override
  String get pointsReasonVolunteerMission => 'Volunteer mission completed';

  @override
  String get pointsReasonManual => 'Adjustment by the civil protection';

  @override
  String get pointsReasonRevocation => 'Points withdrawn';

  @override
  String get pointsReasonOther => 'Other';

  @override
  String get rewardsCapped => 'daily limit reached';

  @override
  String rewardsDailyCap(int points) {
    return 'At most $points points can be earned per day.';
  }

  @override
  String get rewardsCertificatesTitle => 'Certificates';

  @override
  String get rewardsCertificatesEmpty => 'No certificate yet.';

  @override
  String rewardsCertificateYear(String year) {
    return 'Year $year';
  }

  @override
  String get distinctionVigilantCitizen => 'Vigilant citizen';

  @override
  String get distinctionBraveVolunteer => 'Brave volunteer';

  @override
  String get distinctionLeadingInstitution => 'Leading institution';

  @override
  String distinctionBadge(String badge) {
    return '$badge badge';
  }

  @override
  String get distinctionOther => 'Distinction';

  @override
  String get rewardsOpenPdf => 'Open the PDF certificate';

  @override
  String get rewardsPdfNoViewer => 'No app on this phone can open the PDF.';

  @override
  String get rewardsAnonymousTitle => 'Anonymous reports earn no points';

  @override
  String get rewardsAnonymousBody =>
      'A report sent without an account cannot be linked to a person, so it earns no points, badges or certificates. Create an account to take part; reports already sent anonymously stay anonymous.';

  @override
  String get rewardsSafetyNotice =>
      'Never put yourself in danger to report. Your safety comes first: in an emergency, call 198.';

  @override
  String get rewardsPrizesNotice =>
      'Points, badges and certificates are a public recognition, not money. Any annual prize is subject to a decision of the competent authority.';

  @override
  String rewardsOfflineCopy(String date) {
    return 'Offline: copy saved on $date.';
  }

  @override
  String get rewardsHowTitle => 'How to earn points';

  @override
  String get rewardsHowBody =>
      'Points are added when a report you sent is verified and closed, with more when it helped a rescue or when you chose the right category, and for each volunteer mission completed. No points are given for false or rejected reports.';

  @override
  String trackPointsEarned(int points) {
    return 'Points earned by this report: $points';
  }

  @override
  String get trackPointsOpenRewards => 'See my rewards';

  @override
  String get anonQuotaCardTitle => 'Reports without an account';

  @override
  String anonQuotaRemaining(int remaining, int limit) {
    return '$remaining of $limit left';
  }

  @override
  String anonQuotaRemainingShort(int remaining) {
    return '$remaining left';
  }

  @override
  String get anonQuotaExhaustedHint =>
      'Limit reached: create an account to keep reporting. SOS and 198 always work.';

  @override
  String get anonQuotaTitle => 'Reporting without an account';

  @override
  String get anonQuotaExplanation =>
      'To prevent abuse, each installation of the app can send a limited number of reports without an account. With a free account you can keep reporting, follow your reports on any device, and your reports carry more weight.';

  @override
  String get anonQuotaEmergencyNote =>
      'In an emergency, the SOS button and a call to 198 always work, with or without an account.';

  @override
  String anonQuotaDraftKept(String code) {
    return 'Your report $code is kept on this phone. It will be sent as soon as you create an account or sign in.';
  }

  @override
  String get anonQuotaReportKeptBody =>
      'The limit of reports without an account is reached. This report is kept on this phone and will be sent as soon as you create an account or sign in.';

  @override
  String get anonQuotaOpen => 'Why a limit?';

  @override
  String get errorAnonQuotaExhausted =>
      'The limit of reports without an account is reached on this device. Please create an account.';

  @override
  String get intro1Title => 'Welcome to e-Himaya';

  @override
  String get intro1Body =>
      'e-Himaya finds your position from your phone. In an emergency it sends it with your report straight to the competent Civil Protection operations room, so help reaches you faster and with the right resources.';

  @override
  String get intro2Title => 'Run by the National Civil Protection Office';

  @override
  String get intro2Body =>
      'This app is provided by the National Civil Protection Office, the public body in charge of rescue, firefighting and disaster response across Tunisia, which answers the 198 emergency line.';

  @override
  String get intro3Title => 'When should I use it?';

  @override
  String get intro3Body =>
      'Fire, road accident, a person in danger or injured, drowning, collapse, gas leak, flood, or any situation that threatens lives or property and needs Civil Protection.';

  @override
  String get intro4Title => 'How does it work?';

  @override
  String get intro4Body =>
      'Choose the type of incident, add a photo, video or voice message if you can do so safely, and send. Your report and position reach the operator at once; you can follow it step by step and the operator may call you back. Without internet the report goes by SMS, and calling 198 is always available.';

  @override
  String get intro5Title => 'Where does it work?';

  @override
  String get intro5Body =>
      'Throughout the Republic of Tunisia, in all 24 governorates; your report is routed automatically to the competent regional directorate. Outside Tunisia, call the local emergency number (112 in most countries).';

  @override
  String get terms1Title => '1. Purpose';

  @override
  String get terms1Body =>
      'e-Himaya is a digital platform of the National Civil Protection Office (\"the Office\") for reporting emergencies and following them up. These terms govern the relationship between the Office and the users of the mobile app and the institutions portal.';

  @override
  String get terms2Title => '2. Our mission';

  @override
  String get terms2Body =>
      'To protect lives and property, and to rebuild trust between citizens and Civil Protection through direct and open communication. Describing the incident accurately and showing the scene as it is shortens response time and makes the intervention more effective.';

  @override
  String get terms3Title => '3. Nature and limits of the service';

  @override
  String get terms3Body =>
      '3.1 The app complements 198 and does not replace it. In immediate danger, call 198 directly.\n3.2 The app gives no medical advice; its safety tips are for general awareness and do not replace the instructions of Civil Protection staff.\n3.3 It depends on factors outside the Office\'s control: mobile network and internet coverage, location signal, battery and the condition of the phone. The Office aims for the highest availability and fixes faults as fast as possible.';

  @override
  String get terms4Title => '4. User obligations';

  @override
  String get terms4Body =>
      '4.1 Use the app in good faith and only for real emergencies; give accurate, up-to-date information, especially your phone number.\n4.2 Keep location turned on and use the latest version of the app.\n4.3 Do not put yourself in danger to film, and follow the instructions of responders.\n4.4 Do not harm, disrupt, bypass the protections of, or reverse-engineer the app.';

  @override
  String get terms5Title => '5. False alarms and misuse';

  @override
  String get terms5Body =>
      'Every report sends out rescue teams that other lives may need at the same moment. A deliberate false report or any misuse of the app exposes its author to prosecution under Tunisian law, and may lead to temporary or permanent suspension of the account or of reporting from the device concerned.';

  @override
  String get terms6Title => '6. Institutions\' obligations';

  @override
  String get terms6Body =>
      'A registered institution provides accurate, up-to-date information on its identity, activity, buildings and managers, and is responsible for it. Filing and updating the evacuation plan and building plans makes the intervention easier and shortens search and rescue inside the building. The account is activated only after the Office approves it.';

  @override
  String get terms7Title => '7. Volunteers';

  @override
  String get terms7Body =>
      'Volunteer status is granted only after the Office approves it. Volunteers follow the operations room\'s instructions and act only within the task assigned to them.';

  @override
  String get terms8Title => '8. Personal data protection';

  @override
  String get terms8Body =>
      '8.1 Personal data is processed under Organic Law No. 2004-63 of 27 July 2004 on the protection of personal data, under the supervision of the National Authority for the Protection of Personal Data (INPDP), solely to handle emergencies and to keep you informed about your reports.\n8.2 When you send a report, the Office receives your position, the type of incident, the description and attached media, and your account details if you have an account.\n8.3 Emergency contacts and the text of your SOS message are stored encrypted on your phone only and are never sent to the Office.\n8.4 You can report without an account under a pseudonym; your IP address is not recorded.\n8.5 Only authorised staff can access the data, which is kept as long as needed to handle the case and meet legal obligations. You have the right to access, correct and object to the processing of your data.';

  @override
  String get terms9Title => '9. Changes to the app and these terms';

  @override
  String get terms9Body =>
      'The Office may improve the app or change these terms. You are told about each new version and what it contains, and asked to accept again when the terms change.';

  @override
  String get terms10Title => '10. Applicable law';

  @override
  String get terms10Body =>
      'These terms are governed by Tunisian law; Tunisian courts have jurisdiction over any dispute.';

  @override
  String get languageTitle => 'Choose your language';

  @override
  String get languageSubtitle =>
      'You can change it at any time from the language bar at the top of every screen.';

  @override
  String get languageMenuTooltip => 'Language';

  @override
  String get introSkip => 'Skip';

  @override
  String introPage(int current, int total) {
    return 'Page $current of $total';
  }

  @override
  String get call198 => 'Call 198';

  @override
  String get termsScrollHint =>
      'Scroll to the end of the terms to accept them.';

  @override
  String get termsAccept => 'I accept';

  @override
  String get termsDecline => 'I decline';

  @override
  String get termsDeclinedTitle => 'Terms not accepted';

  @override
  String get termsDeclinedBody =>
      'Without accepting the terms you cannot use the app, but calling 198 is always available.';

  @override
  String get termsReadAgain => 'Read the terms';

  @override
  String get permissionsTitle => 'Permissions';

  @override
  String get permissionsIntro =>
      'e-Himaya asks only for what it needs to help you. You can change these choices later in your phone settings.';

  @override
  String get permLocationTitle => 'Location';

  @override
  String get permLocationBody =>
      'Sent with your report so help finds you. Without it you must describe the place and help may take longer.';

  @override
  String get permNotificationsTitle => 'Notifications';

  @override
  String get permNotificationsBody =>
      'Follow-up of your reports and public alerts near you. Without them you will not be warned of a danger in your area.';

  @override
  String get permSmsTitle => 'SMS';

  @override
  String get permSmsBody =>
      'Without internet your report leaves by SMS. No permission is needed: the app opens a ready message that you send yourself.';

  @override
  String get permContactsTitle => 'Contacts';

  @override
  String get permContactsBody =>
      'Asked only when you choose an emergency contact, later.';

  @override
  String get permAllow => 'Allow';

  @override
  String get permAllowed => 'Allowed';

  @override
  String get permRefused => 'Refused: you can allow it in the phone settings';

  @override
  String get permNoneNeeded => 'No permission needed';

  @override
  String get permLater => 'Later';

  @override
  String get signInTitle => 'Sign in';

  @override
  String get signInIntro =>
      'Sign in with your mobile number: we send you a code by SMS. No password.';

  @override
  String get signInPhoneLabel => 'Mobile number';

  @override
  String get signInPhoneHint => '8 digits';

  @override
  String get signInPhoneInvalid =>
      'Enter a Tunisian mobile number: 8 digits starting with 2, 3, 4, 5 or 9.';

  @override
  String get signInSendCode => 'Send the code';

  @override
  String get signInCodeLabel => 'Code received by SMS';

  @override
  String signInCodeSentTo(String phone) {
    return 'A 6-digit code was sent to $phone.';
  }

  @override
  String get signInVerify => 'Sign in';

  @override
  String signInResendIn(int seconds) {
    return 'Resend the code in $seconds s';
  }

  @override
  String get signInResend => 'Resend the code';

  @override
  String get signInChangeNumber => 'Change the number';

  @override
  String signInWrongCode(int tries) {
    return 'Wrong code. Tries left: $tries.';
  }

  @override
  String get signInCodeExpired =>
      'The code expired or was used up. Ask for a new one.';

  @override
  String get signInTooSoon =>
      'Please wait a minute before asking for a new code.';

  @override
  String get signInLimit =>
      'Too many codes for this number. Try again in an hour.';

  @override
  String get signInSmsUnavailable =>
      'The SMS could not be sent. Try again, or continue as a guest.';

  @override
  String get signInNetworkError =>
      'No connection. Check your internet and try again.';

  @override
  String get signInGuest => 'Continue as a guest';

  @override
  String get signInGuestDesc =>
      'Report without an account (a limited number of reports).';

  @override
  String get signInInstitution => 'Institution account';

  @override
  String get signInInstitutionDesc =>
      'For companies, schools, hotels and administrations.';

  @override
  String get signInEmail => 'Sign in with e-mail and password';

  @override
  String get signInPrivacyNote =>
      'Your number is used only to reach you about your reports.';

  @override
  String get simBanner =>
      '[SIM] Simulation: the SMS goes to the test gateway (notify-sim), not to a real phone.';

  @override
  String get homeSubtitle => 'Tunisian Civil Protection';

  @override
  String get homeReportCardTitle => 'Report an incident';

  @override
  String get homeReportCardDesc =>
      'Photo, voice or text, with your position automatically';

  @override
  String get homeNumbersOffline => 'Work without internet';

  @override
  String get homeShortcuts => 'Shortcuts';

  @override
  String get homeMyReports => 'My reports';

  @override
  String get homeSosMessage => 'SOS message';

  @override
  String get homeCall198 => 'Emergency call 198';

  @override
  String get locationOn => 'Location on';

  @override
  String get locationOff =>
      'Location is off: help may take longer to find you.';

  @override
  String get locationTurnOn => 'Turn on';

  @override
  String get locationChecking => 'Checking location…';

  @override
  String get themeToggleTooltip => 'Light or dark';

  @override
  String get settingsColors => 'Colours';

  @override
  String get colorOffice => 'Civil Protection (logo)';

  @override
  String get colorRed => 'Royal red';

  @override
  String get colorBlue => 'Royal blue';

  @override
  String get colorGreen => 'Green';

  @override
  String get updateTitle => 'A new version is available';

  @override
  String get updateMandatoryTitle => 'Update required';

  @override
  String get updateMandatoryBody =>
      'This version is no longer supported. Update to keep using e-Himaya. Emergency numbers stay available.';

  @override
  String updateWhatsNew(String version) {
    return 'What\'s new in $version';
  }

  @override
  String get updateDataKept => 'Your reports and settings are kept.';

  @override
  String get updateNow => 'Update';

  @override
  String get updateLater => 'Later';

  @override
  String get updateOpenFailed => 'The download page could not be opened.';

  @override
  String get requiredNote => 'Fields marked * are required.';

  @override
  String get requiredSemantics => 'required';

  @override
  String get errorOffensiveText =>
      'This text contains words that are not allowed. Please rephrase it.';

  @override
  String get guideTitle => 'Emergency guide';

  @override
  String get guideHubHint =>
      'Fires, fractures, first aid, breathing problems… Available without connection.';

  @override
  String get guideIntro =>
      'Choose a topic, then the situation. While waiting for help, follow the steps in order.';

  @override
  String guideItemsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count items',
      one: '1 item',
      zero: 'No item',
    );
    return '$_temp0';
  }

  @override
  String get guideEmpty => 'Nothing is published here at the moment.';

  @override
  String get guideCallNow => 'Call 198 at once if';

  @override
  String get guideSteps => 'What to do';

  @override
  String get guideDont => 'Do not';

  @override
  String get guideCall198 => 'Call Civil Protection, 198';

  @override
  String get guideSimBanner =>
      '[SIM] Content awaiting validation by the medical staff of the Civil Protection. Call 198 first.';

  @override
  String get guideSimTag => '[SIM] awaiting medical validation';

  @override
  String get nearestTitle => 'Nearest to me';

  @override
  String get nearestHint =>
      'Civil Protection centres, hospitals, pharmacies… and your coordinates. Works without connection once downloaded.';

  @override
  String get nearestMyPosition => 'My position';

  @override
  String get nearestNoLocation =>
      'Location is off or not allowed. Turn it on to see the nearest places.';

  @override
  String get nearestCopy => 'Copy';

  @override
  String get nearestCopied =>
      'Coordinates copied. You can read them to the operator.';

  @override
  String get nearestOffline =>
      'No connection: showing the copy saved on this phone.';

  @override
  String get nearestEmpty =>
      'Nothing saved on this phone yet. Connect once to download the places.';

  @override
  String get nearestLoading => 'Downloading the places for offline use…';

  @override
  String nearestUpdated(String date) {
    return 'Places updated on $date';
  }

  @override
  String get nearestToVerify => 'To be verified';

  @override
  String get nearestSimBanner =>
      '[SIM] Some of these places are approximate and invented for a trial: they are not real places. In an emergency, call 198.';

  @override
  String get nearestSimChip => '[SIM] Trial';

  @override
  String get nearestNeedPosition => 'Waiting for your position.';

  @override
  String get nearestNone => 'No place of this kind is listed yet.';

  @override
  String nearestSource(String source) {
    return 'Source: $source';
  }

  @override
  String nearestCall(String phone) {
    return 'Call $phone';
  }

  @override
  String get nearestRoute => 'Route';

  @override
  String get contactTitle => 'Contact us';

  @override
  String get contactMineTitle => 'My requests';

  @override
  String get contactEmergencyBanner =>
      'Not for emergencies. For an emergency, call 198.';

  @override
  String get contactIntro =>
      'Ask a question, request information held by the Civil Protection, report a non-urgent hazard, suggest an idea or report a problem with the app. You get a number to follow your request.';

  @override
  String get contactKind => 'Kind of request';

  @override
  String get contactKindAccessInfo => 'Access to information (law 2016-22)';

  @override
  String get contactKindHazard => 'Non-urgent hazard';

  @override
  String get contactKindQuestion => 'Question';

  @override
  String get contactKindSuggestion => 'Suggestion';

  @override
  String get contactKindAppProblem => 'Problem with the app';

  @override
  String get contactKindPartnership => 'Partnership';

  @override
  String get contactAccessInfoHint =>
      'The law asks for your name. The Office answers within the legal deadline (20 days).';

  @override
  String get contactNoGouvernorat => 'Not specific to a gouvernorat';

  @override
  String get contactSubject => 'Subject';

  @override
  String get contactMessage => 'Your message';

  @override
  String get contactDetailsHint =>
      'Contact details are optional: without them, the answer is only shown here in “My requests”.';

  @override
  String get contactName => 'Full name';

  @override
  String get contactEmail => 'E-mail';

  @override
  String get contactEmailInvalid => 'Enter a valid e-mail address.';

  @override
  String contactLength(int min, int max) {
    return 'Between $min and $max characters.';
  }

  @override
  String get contactSend => 'Send';

  @override
  String get contactSentTitle => 'Request sent';

  @override
  String get contactSentBody => 'Keep this number to follow your request:';

  @override
  String get contactSeeMine => 'See my requests';

  @override
  String get contactMineEmpty => 'You have not sent any request yet.';

  @override
  String get contactStatusReceived => 'Received';

  @override
  String get contactStatusInProgress => 'In progress';

  @override
  String get contactStatusAnswered => 'Answered';

  @override
  String get contactStatusClosed => 'Closed';

  @override
  String get contactStatusRejected => 'Rejected';

  @override
  String contactDue(String date) {
    return 'Answer due by $date';
  }

  @override
  String get contactAnswer => 'Answer of the Office';

  @override
  String get contactRejectReason => 'Reason given by the Office';

  @override
  String get errorFeatureOff => 'This feature is not available yet.';

  @override
  String get errorAlreadyLinked => 'You are already linked with this person.';

  @override
  String get errorOwnInvitation =>
      'This is your own code: give it to the other person.';

  @override
  String get errorTooManyLinks =>
      'You reached the maximum number of linked contacts.';

  @override
  String get errorTooManyInvitations =>
      'Too many open invitations. Use or let one expire first.';

  @override
  String get errorNoLinkedContact => 'No linked contact to alert in the app.';

  @override
  String get errorCheckActive => 'A safety check is already running.';

  @override
  String get errorHistoryOff => 'The location history is off.';

  @override
  String get errorDurationTooLong => 'This duration is longer than allowed.';

  @override
  String get safetyTitle => 'Personal safety';

  @override
  String get safetySettingsHint =>
      'Emergency contacts, SOS message, medical file';

  @override
  String get safetyIntro =>
      'Prepare who to warn and what to send if something happens to you. Your contacts, your message and your medical file stay on this phone.';

  @override
  String get safetySendSos => 'Send my SOS message';

  @override
  String get safetySomeone => 'A contact';

  @override
  String get safetyDelete => 'Delete';

  @override
  String get safetyEdit => 'Edit';

  @override
  String get safetyCopy => 'Copy';

  @override
  String get safetyCopied => 'Copied.';

  @override
  String get safetyDone => 'Done';

  @override
  String get safetySaved => 'Saved.';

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
  String get safetyContactsTitle => 'Emergency contacts';

  @override
  String safetyContactsCount(int count) {
    return 'Contacts: $count';
  }

  @override
  String get safetyContactsIntro =>
      'Up to 10 people who receive your SOS message by SMS or WhatsApp.';

  @override
  String get safetyContactsPrivacy =>
      'Kept on this phone only. The app never reads or uploads your address book: you choose each number.';

  @override
  String safetyContactsFull(int max) {
    return 'You reached $max contacts.';
  }

  @override
  String get safetyContactsEmpty => 'No emergency contact yet.';

  @override
  String get safetyContactAdd => 'Add a contact';

  @override
  String get safetyContactPick => 'Choose from my contacts';

  @override
  String get safetyContactPickHint =>
      'Only the number you choose reaches the app.';

  @override
  String get safetyContactType => 'Type a number';

  @override
  String get safetyContactTitle => 'Emergency contact';

  @override
  String get safetyContactName => 'Name';

  @override
  String get safetyContactNameRequired => 'Enter a name.';

  @override
  String get safetyContactPhone => 'Phone number';

  @override
  String get safetyContactExists => 'This number is already in your list.';

  @override
  String get safetyContactLinked => 'Linked: receives the alert in the app';

  @override
  String get safetyContactGroups => 'Groups';

  @override
  String safetyContactDeleteTitle(String name) {
    return 'Delete $name?';
  }

  @override
  String get safetyGroupsTitle => 'Groups';

  @override
  String get safetyGroupsEmpty =>
      'Groups let you warn only some people (family, neighbours…).';

  @override
  String get safetyGroupAdd => 'New group';

  @override
  String get safetyGroupName => 'Group name';

  @override
  String get safetyGroupNameHint => 'Family, neighbours, work…';

  @override
  String safetyGroupDeleteTitle(String name) {
    return 'Delete the group $name?';
  }

  @override
  String get safetyGroupDeleteBody => 'The contacts stay in your list.';

  @override
  String get safetyMessageTitle => 'SOS message';

  @override
  String get safetyMessageHint =>
      'Your text, and the 5-second window to cancel';

  @override
  String get safetyMessageText => 'Your message';

  @override
  String get safetyMessageAdded =>
      'The app adds the link to your position, its accuracy, the time and your battery level.';

  @override
  String get safetyCancelWindow => '5 seconds to cancel';

  @override
  String get safetyCancelWindowHint =>
      'Avoids a message sent by mistake. Turn it off to send at once.';

  @override
  String get safetyPreview => 'Preview';

  @override
  String get sosDefaultTemplate => 'I need help. This is my position.';

  @override
  String get sosLabelPosition => 'Position';

  @override
  String get sosLabelAccuracy => 'Accuracy';

  @override
  String get sosLabelTime => 'Time';

  @override
  String get sosLabelBattery => 'Battery';

  @override
  String get sosLabelNoPosition => 'Position not available.';

  @override
  String get safetySendIntro =>
      'Your contacts receive your message with your position. Linked contacts are alerted in the app; the SMS app opens with every number, and you press Send.';

  @override
  String get safetyNoContacts => 'Add at least one emergency contact first.';

  @override
  String get safetySendTo => 'Send to';

  @override
  String safetySendToAll(int count) {
    return 'Everyone ($count)';
  }

  @override
  String safetySendChannels(int count) {
    return 'Linked contacts alerted in the app: $count. Then SMS, then WhatsApp.';
  }

  @override
  String get safetySendSmsOnly =>
      'Without an account, the message goes by SMS and WhatsApp only.';

  @override
  String get safetySendNow => 'Send now';

  @override
  String safetySendingIn(int seconds) {
    return 'Sending in $seconds s…';
  }

  @override
  String get safetySending => 'Getting your position and sending…';

  @override
  String safetySentApp(int count) {
    return 'Alert received in the app by $count linked contact(s).';
  }

  @override
  String get safetySentAppFailed =>
      'The alert in the app could not be sent (no network?). The SMS still opened.';

  @override
  String safetySentSms(int count) {
    return 'SMS ready for $count number(s): press Send in the SMS app.';
  }

  @override
  String get safetyWhatsApp => 'Also by WhatsApp';

  @override
  String get safetyWhatsAppChoose => 'Choose a WhatsApp chat or group';

  @override
  String get safetyLinkedTitle => 'Linked contacts';

  @override
  String safetyLinkedCount(int count) {
    return 'Linked: $count';
  }

  @override
  String get safetyLinkedIntro =>
      'A relative who also uses e-Himaya can be linked to you. Your SOS message then rings on their phone, even in silent mode.';

  @override
  String get safetyLinkedNeedsAccount =>
      'Links need an e-Himaya account on both phones.';

  @override
  String get safetyLinkedEmpty => 'Nobody is linked yet.';

  @override
  String get safetyLinkedPrivacy =>
      'A linked person sees your first name and number, and your alerts. Either of you can remove the link at any time.';

  @override
  String get safetyLinkedDone => 'You are now linked.';

  @override
  String safetyLinkedPush(String name) {
    return 'You are now linked with $name.';
  }

  @override
  String get safetyInvite => 'Invite';

  @override
  String get safetyInviteTitle => 'Your invitation code';

  @override
  String get safetyInviteBody =>
      'Give this code to the person. They enter it in e-Himaya, Personal safety, Linked contacts.';

  @override
  String safetyInviteExpires(String time) {
    return 'Valid until $time, once.';
  }

  @override
  String safetyInviteText(String code) {
    return 'Link with me in e-Himaya so we can alert each other in an emergency. My code: $code';
  }

  @override
  String get safetyEnterCode => 'Enter a code';

  @override
  String get safetyCodeInvalid => 'This code is wrong, used or expired.';

  @override
  String get safetyLinkConfirmTitle => 'Link with this person?';

  @override
  String safetyLinkConfirmBody(String who) {
    return '$who will receive your alerts and you will receive theirs.';
  }

  @override
  String get safetyLinkAccept => 'Link';

  @override
  String get safetyUnlink => 'Remove the link';

  @override
  String safetyUnlinkTitle(String name) {
    return 'Remove the link with $name?';
  }

  @override
  String get safetyUnlinkBody =>
      'Neither of you will receive the other’s alerts.';

  @override
  String get safetyAlertTitle => 'Distress alert';

  @override
  String safetyAlertFrom(String name) {
    return '$name needs help';
  }

  @override
  String safetyAlertCheckFrom(String name) {
    return '$name did not confirm being safe';
  }

  @override
  String get safetyAlertMine => 'Your alert';

  @override
  String safetyAlertAt(String time) {
    return 'Sent at $time';
  }

  @override
  String safetyAlertBattery(int level) {
    return 'battery $level%';
  }

  @override
  String safetyAlertSeenBy(int seen, int total) {
    return 'Opened by $seen of $total';
  }

  @override
  String get safetyAlertNoPosition => 'No position was sent.';

  @override
  String safetyAlertLive(String time) {
    return 'Live position, updated $time';
  }

  @override
  String safetyAlertPositionAt(String time) {
    return 'Position at $time';
  }

  @override
  String safetyAlertCall(String name) {
    return 'Call $name';
  }

  @override
  String get safetyAlertRoute => 'Route';

  @override
  String get safetyAlertReportHint =>
      'If they are in danger, call the Civil Protection and give the position shown above.';

  @override
  String get safetyAlertCall198 => 'Call 198 for them';

  @override
  String get safetyAlertReport => 'Report it in the app';

  @override
  String get safetyLiveTitle => 'Live location';

  @override
  String get safetyLiveHint =>
      'A link that shows where you are, for a limited time';

  @override
  String get safetyLiveRunning => 'Your location is being shared';

  @override
  String get safetyLiveIntro =>
      'Create a link that shows your position as you move. It stops by itself at the end, or when you press Stop. Whoever has the link sees the point on a map, not your name.';

  @override
  String get safetyLiveNeedsAccount =>
      'Live location needs an e-Himaya account.';

  @override
  String get safetyLiveFor => 'Share for';

  @override
  String get safetyLiveStart => 'Start sharing';

  @override
  String get safetyLiveStop => 'Stop sharing';

  @override
  String get safetyLivePrivacy =>
      'The positions are deleted 24 hours after the share ends. A notification stays visible while it runs.';

  @override
  String safetyLiveLeft(String duration) {
    return '$duration left';
  }

  @override
  String safetyLiveLastSent(String time) {
    return 'last sent $time';
  }

  @override
  String safetyLiveShareText(String link) {
    return 'Follow my position live: $link';
  }

  @override
  String get safetyLiveSmsContacts => 'SMS to my contacts';

  @override
  String get safetyLiveNoticeTitle => 'e-Himaya: location shared';

  @override
  String get safetyLiveNoticeText =>
      'Your position is sent while the share or the safety check runs.';

  @override
  String get safetyCheckTitle => 'Safety check';

  @override
  String get safetyCheckHint =>
      'Linked contacts alerted if you do not confirm in time';

  @override
  String get safetyCheckRunning => 'A safety check is running';

  @override
  String get safetyCheckIntro =>
      'Going out alone, walking at night, a trip? Set a time. If you have not pressed “I am fine” by then, your linked contacts receive an alert with your last position, even if your phone is off. The Civil Protection is not alerted.';

  @override
  String get safetyCheckNeedsAccount =>
      'The safety check needs an e-Himaya account and linked contacts.';

  @override
  String get safetyCheckNoLinks =>
      'Link at least one contact first: the alert goes to linked contacts.';

  @override
  String get safetyCheckIn => 'Check in after';

  @override
  String get safetyCheckMessage => 'Message for your contacts';

  @override
  String get safetyCheckMessageHint =>
      'I did not confirm that I arrived safely.';

  @override
  String get safetyCheckStart => 'Start the check';

  @override
  String get safetyCheckPrivacy =>
      'Reminders 10 minutes and 1 minute before. The check and its position are deleted 7 days after it ends.';

  @override
  String safetyCheckDue(String time) {
    return 'Confirm before $time';
  }

  @override
  String safetyCheckContacts(int count) {
    return 'linked contacts: $count';
  }

  @override
  String get safetyCheckOk => 'I am fine';

  @override
  String safetyCheckExtend(int minutes) {
    return 'Add $minutes minutes';
  }

  @override
  String get safetyCheckFired => 'Your contacts were alerted';

  @override
  String get safetyCheckFiredHint =>
      'You did not confirm in time. If you are fine, tell them; otherwise send your SOS message.';

  @override
  String get safetyCheckReminder10 =>
      'Your safety check ends in 10 minutes. Open e-Himaya to confirm.';

  @override
  String get safetyCheckReminder1 =>
      'One minute left: confirm now or your contacts will be alerted.';

  @override
  String get safetyTestTitle => 'Self-test';

  @override
  String get safetyTestHint =>
      'Check that everything works, without sending anything';

  @override
  String get safetyTestIntro =>
      'Checks this phone: alarm sound, position, network, notifications and battery.';

  @override
  String get safetyTestAlarm => 'Play the alarm';

  @override
  String get safetyTestAlarmTitle => 'Test: distress alert';

  @override
  String get safetyTestAlarmBody =>
      'This is how an alert from a linked contact sounds. Nothing was sent.';

  @override
  String get safetyTestAlarmSent => 'Test alarm shown.';

  @override
  String get safetyTestRunning => 'Checking…';

  @override
  String get safetyTestNotificationsOn => 'Notifications allowed';

  @override
  String get safetyTestNotificationsOff =>
      'Notifications are blocked: alerts cannot reach you';

  @override
  String get safetyTestCriticalOn => 'Alerts ring even in silent mode';

  @override
  String get safetyTestCriticalOff => 'Alerts do not ring in silent mode';

  @override
  String get safetyTestCriticalFix => 'Turn on';

  @override
  String get safetyTestDnd => 'Do Not Disturb is on right now';

  @override
  String get safetyTestOnline => 'Network available';

  @override
  String get safetyTestOffline => 'No network: only SMS and calls work';

  @override
  String get safetyTestPosition => 'Position found';

  @override
  String get safetyTestNoPosition => 'No position: turn on location';

  @override
  String safetyTestBattery(int level) {
    return 'Battery $level%';
  }

  @override
  String get safetyTestBatteryUnknown => 'Battery level unknown';

  @override
  String get safetyTestPowerSave =>
      'Battery saver is on: alerts may arrive late';

  @override
  String safetyTestContacts(int contacts, int links) {
    return 'Emergency contacts: $contacts · linked: $links';
  }

  @override
  String get safetyTestAgain => 'Test again';

  @override
  String get safetyTestNothingSent =>
      'Nothing is sent to anyone during the self-test.';

  @override
  String get safetyRecentTitle => 'Recent alerts';

  @override
  String get safetyRecentReceived => 'Received (last 24 hours)';

  @override
  String get safetyRecentSentTitle => 'Sent from this phone';

  @override
  String get safetyRecentClear => 'Clear';

  @override
  String get safetyRecentEmpty => 'Nothing yet.';

  @override
  String get safetyRecentSos => 'SOS message';

  @override
  String get safetyRecentSent => 'sent';

  @override
  String get safetyRecentCancelled => 'cancelled';

  @override
  String get safetyRecentOk => 'done';

  @override
  String get safetyRecentFailed => 'not sent';

  @override
  String safetyRecentRecipients(int count) {
    return '$count recipient(s)';
  }

  @override
  String get safetyChannelApp => 'In-app alert';

  @override
  String get safetyRecentPrivacy => 'This list stays on this phone.';

  @override
  String get safetyMedicalTitle => 'Medical file';

  @override
  String get safetyMedicalHint =>
      'Useful information for rescuers, on this phone only';

  @override
  String get safetyMedicalSaved => 'Saved on this phone';

  @override
  String get medicalConsentTitle => 'Before you start';

  @override
  String get medicalConsentBody =>
      'Your medical file is health data. It stays encrypted on this phone. It is sent to the Civil Protection only with a report for which you tick “Attach my medical file”, and is then deleted 30 days after the report is closed. You can change or delete it at any time. Every field is optional.';

  @override
  String get medicalConsentCheck =>
      'I agree to keep my medical file on this phone under these conditions';

  @override
  String get medicalCreate => 'Create my medical file';

  @override
  String get medicalIntro =>
      'Fill in only what you want. Kept encrypted on this phone.';

  @override
  String get medicalSex => 'Sex';

  @override
  String get medicalSexFemale => 'Female';

  @override
  String get medicalSexMale => 'Male';

  @override
  String get medicalNotSaid => 'Not given';

  @override
  String get medicalBirthDate => 'Date of birth';

  @override
  String get medicalBloodGroup => 'Blood group';

  @override
  String get medicalAllergies => 'Allergies';

  @override
  String get medicalConditions => 'Chronic conditions';

  @override
  String get medicalMedications => 'Regular medicines';

  @override
  String get medicalOther => 'Other (pregnancy, device, disability…)';

  @override
  String get medicalTreatmentCard => 'Treatment card number';

  @override
  String get medicalContactName => 'Person to contact';

  @override
  String get medicalContactPhone => 'Their phone number';

  @override
  String get medicalContact => 'Contact';

  @override
  String get medicalLock => 'Ask for the phone lock';

  @override
  String get medicalLockHint =>
      'Your PIN, pattern or fingerprint before the file opens.';

  @override
  String get medicalLocked => 'Your medical file is locked.';

  @override
  String get medicalUnlock => 'Unlock';

  @override
  String get medicalUnlockHint => 'Confirm it is you to open the medical file.';

  @override
  String get medicalNoPhoneLock =>
      'This phone has no screen lock, so the file cannot be locked.';

  @override
  String get medicalForRescuer => 'Show to a rescuer';

  @override
  String get medicalCopy => 'Copy as text';

  @override
  String get medicalEmpty => 'The medical file is empty.';

  @override
  String get medicalAttachHint =>
      'In a report, tick “Attach my medical file” to send it with that report only.';

  @override
  String get medicalDelete => 'Delete my medical file';

  @override
  String get medicalDeleteTitle => 'Delete the medical file?';

  @override
  String get medicalDeleteBody =>
      'It is erased from this phone. Copies already attached to reports are deleted 30 days after each report is closed.';

  @override
  String get medicalDeleted => 'Medical file deleted.';

  @override
  String get reportAttachMedical => 'Attach my medical file to this report';

  @override
  String get reportAttachMedicalHint =>
      'The operations room reads your emergency card only. The rest is locked on your phone for the Civil Protection doctors of the area and the medical committee; each opening is recorded and shown in your app.';

  @override
  String get safetyHistoryTitle => 'Location history (72 h)';

  @override
  String get safetyHistoryOn => 'On';

  @override
  String get safetyHistoryOff => 'Off';

  @override
  String get safetyHistoryNotice =>
      'If you go missing, the Civil Protection can see where your phone was during the last 72 hours. They read it only for a report they handle, with a reason, and you are told. Each position is deleted after 72 hours, and all of them at once when you turn it off.';

  @override
  String get safetyHistoryUnavailable => 'Not available yet.';

  @override
  String get safetyHistoryConsent =>
      'I agree that my positions are kept for 72 hours under these conditions';

  @override
  String get safetyHistoryTurnOn => 'Turn on';

  @override
  String get safetyHistoryTurnOff => 'Turn off and delete';

  @override
  String safetyHistoryUntil(String time) {
    return 'Until $time';
  }

  @override
  String get safetyHistoryViewedTitle => 'Your location history was consulted';

  @override
  String get safetyHistoryViewedBody =>
      'The Civil Protection consulted it for a report. Open e-Himaya for details.';

  @override
  String get doctorTitle => 'Doctors\' space';

  @override
  String get doctorIntro =>
      'Are you a doctor? Register to receive the medical files attached to reports, locked so that only verified doctors can read them. The Civil Protection checks your registration number before any file reaches you.';

  @override
  String get doctorChoose => 'Choose your role';

  @override
  String get doctorKindVolunteer => 'Volunteer doctor';

  @override
  String get doctorKindVolunteerHelp =>
      'A specialist who accepts medical files to give an opinion, when a colleague refers them.';

  @override
  String get doctorKindCivilProtection => 'Civil Protection doctor';

  @override
  String get doctorKindCivilProtectionHelp =>
      'A doctor of the Civil Protection: receives the medical files of their gouvernorate\'s reports and refers them to specialists.';

  @override
  String get doctorApply => 'Register as a doctor';

  @override
  String get doctorKind => 'Role';

  @override
  String get doctorSpecialties => 'Specialties (1 to 4)';

  @override
  String get doctorSpecialtiesRequired => 'Choose 1 to 4 specialties.';

  @override
  String get doctorLicence => 'Medical council registration number';

  @override
  String get doctorNumberInvalid =>
      '3 to 30 characters: digits, Latin letters, - and /.';

  @override
  String get doctorWorkplace => 'Workplace (institution)';

  @override
  String get doctorGouvernorat => 'Gouvernorate of the workplace';

  @override
  String get doctorGouvernoratHelp => 'It sets your doctors\' group.';

  @override
  String get doctorCpUnit => 'Unit or regional directorate';

  @override
  String get doctorCpStaffNo => 'Staff number';

  @override
  String get doctorTermsTitle => 'Terms of the doctor role';

  @override
  String get doctorTermsBody =>
      'Medical files are confidential: they are opened only to help the person, never copied or shared outside the system, and every opening is recorded. An opinion given remotely is advisory and does not replace an examination. The Civil Protection may suspend your role if these terms are broken.';

  @override
  String get doctorTermsAccept => 'I have read and accept these terms';

  @override
  String get doctorTermsRequired => 'You must accept the terms.';

  @override
  String get doctorRecheckNote =>
      'Changing the role, specialties, numbers or gouvernorate sends your registration back for checking.';

  @override
  String get doctorSubmit => 'Send for checking';

  @override
  String get doctorSubmitted =>
      'Sent. The Civil Protection will check your registration number.';

  @override
  String get doctorHelpPending =>
      'Your registration is being checked. No medical file reaches you before.';

  @override
  String get doctorHelpApproved =>
      'Your role is verified: you are in your gouvernorate\'s doctors\' group.';

  @override
  String get doctorHelpRejected =>
      'Your registration was not accepted. You can correct it and send it again.';

  @override
  String get doctorHelpSuspended =>
      'Your role is suspended: you will not receive medical files.';

  @override
  String get doctorHelpWithdrawn =>
      'You gave up the doctor role; your numbers are deleted.';

  @override
  String get doctorAvailable => 'Available for requests';

  @override
  String doctorAvailableUntil(String time) {
    return 'Available until $time';
  }

  @override
  String doctorCommitteeMember(String date) {
    return 'Member of the medical committee until $date';
  }

  @override
  String get doctorCommitteeHelp =>
      'Appointed by the system administrator. From this account you will consult the medical files and the specialists\' opinions of every gouvernorat. Each opening needs a reason and is logged; the citizen sees “Medical committee”, not your name.';

  @override
  String get doctorAvailableHelp =>
      'Available doctors come first in the referral list. It ends by itself after 8 hours.';

  @override
  String get doctorAvailableBadge => 'Available';

  @override
  String get medicalCardTitle => 'Emergency card';

  @override
  String get medicalCardHint =>
      'What you tick stays readable by the operations room and the rescuers. The other fields are locked for the doctors only.';

  @override
  String get errorDoctorKeyMissing => 'Create your personal key first.';

  @override
  String get errorNotCommitteeMember =>
      'You are no longer on the medical committee.';

  @override
  String get errorReasonRequired => 'Give a reason.';

  @override
  String get doctorKeyTitle => 'My personal key';

  @override
  String get doctorKeyCreateHelp =>
      'Medical files are locked for you with a key protected by a code you choose. We do not know your code and cannot recover it.';

  @override
  String get doctorKeyReady => 'Your key is ready on this phone.';

  @override
  String get doctorKeyRestoreHelp =>
      'Your key is not on this phone. Enter your code to get it back.';

  @override
  String get doctorKeyCreate => 'Create my key';

  @override
  String get doctorKeyRestore => 'Get my key back';

  @override
  String get doctorKeyForgot => 'I forgot my code';

  @override
  String get doctorKeyResetWarning =>
      'A new key will be created. Files received with the old one can no longer be opened unless a colleague refers them to you again.';

  @override
  String get doctorKeyNew => 'New key';

  @override
  String get doctorKeyChooseCode => 'Choose your code';

  @override
  String get doctorKeyEnterCode => 'Enter your code';

  @override
  String get doctorKeyCodeHint =>
      '6 to 12 digits. Keep it safe: it cannot be recovered.';

  @override
  String get doctorKeyCode => 'Code';

  @override
  String get doctorKeyCodeAgain => 'Repeat the code';

  @override
  String get doctorKeyCodeInvalid => 'The code has 6 to 12 digits.';

  @override
  String get doctorKeyCodeMismatch => 'The two codes differ.';

  @override
  String get doctorKeyWrongCode => 'Wrong code.';

  @override
  String get doctorFiles => 'Medical files';

  @override
  String get doctorFilesEmpty => 'No medical files yet.';

  @override
  String get doctorFileViaGouvernorat => 'Your gouvernorat';

  @override
  String get doctorFileViaCommittee => 'Medical committee';

  @override
  String get doctorFileViaReferral => 'Referral';

  @override
  String get doctorFileReasonTitle => 'Reason for opening';

  @override
  String get doctorFileReasonHint =>
      'The reason is recorded. The citizen sees “Medical committee”, not your name.';

  @override
  String get doctorFileOpen => 'Open';

  @override
  String get doctorFileConfidential =>
      'Confidential file: do not copy or share it. Opened on this phone only, and the opening is recorded.';

  @override
  String get doctorFileCannotOpen => 'The file cannot be opened with your key.';

  @override
  String get doctorDirectory => 'Doctors\' directory';

  @override
  String get doctorSpecialty => 'Specialty';

  @override
  String get doctorRegion => 'Region';

  @override
  String get doctorAllSpecialties => 'All specialties';

  @override
  String get doctorAllGouvernorats => 'All gouvernorates';

  @override
  String get doctorDirectoryEmpty => 'No verified doctor matches.';

  @override
  String get doctorEdit => 'Edit my details';

  @override
  String get doctorWithdraw => 'Give up the doctor role';

  @override
  String get doctorWithdrawConfirm =>
      'Your registration number will be deleted and no file will reach you. You can register again later.';

  @override
  String get doctorJoinTitle => 'Are you a doctor?';

  @override
  String get doctorJoinBody =>
      'Register as a volunteer or Civil Protection doctor.';

  @override
  String get errorNotDoctor => 'You have not registered as a doctor.';

  @override
  String get errorDoctorNotApproved => 'Your doctor role is not verified yet.';

  @override
  String get errorCpDetailsRequired =>
      'Enter the unit and staff number of a Civil Protection doctor.';

  @override
  String get errorUnknownTermsVersion =>
      'The terms changed. Update the app and try again.';

  @override
  String get specialtyGeneralPractice => 'General practice';

  @override
  String get specialtyEmergencyMedicine => 'Emergency medicine';

  @override
  String get specialtyAnesthesiaIcu => 'Anaesthesia and intensive care';

  @override
  String get specialtyCardiology => 'Cardiology';

  @override
  String get specialtyPulmonology => 'Pulmonology';

  @override
  String get specialtyNeurology => 'Neurology';

  @override
  String get specialtyPediatrics => 'Paediatrics';

  @override
  String get specialtyObstetricsGynecology => 'Obstetrics and gynaecology';

  @override
  String get specialtyInternalMedicine => 'Internal medicine';

  @override
  String get specialtyEndocrinology => 'Endocrinology and diabetes';

  @override
  String get specialtyNephrology => 'Nephrology';

  @override
  String get specialtyGastroenterology => 'Gastroenterology';

  @override
  String get specialtyAllergyImmunology => 'Allergy and immunology';

  @override
  String get specialtyInfectiousDiseases => 'Infectious diseases';

  @override
  String get specialtyDermatologyBurns => 'Dermatology and burns';

  @override
  String get specialtyOrthopedics => 'Orthopaedics and trauma';

  @override
  String get specialtyGeneralSurgery => 'General surgery';

  @override
  String get specialtyPsychiatry => 'Psychiatry';

  @override
  String get specialtyToxicology => 'Toxicology';

  @override
  String get specialtyOphthalmology => 'Ophthalmology';

  @override
  String get specialtyEnt => 'Ear, nose and throat';

  @override
  String get doctorRefer => 'Refer to a specialist';

  @override
  String get doctorReferTitle => 'Refer the file';

  @override
  String get doctorReferHint =>
      'The file key is locked on your phone for each doctor you choose; the server never sees it. At most five referrals per file.';

  @override
  String get doctorReferPickSpecialty => 'Choose the specialty first.';

  @override
  String get doctorReferNoKey => 'Has not set their key yet';

  @override
  String get doctorReferReason => 'Reason for the referral';

  @override
  String get doctorReferSend => 'Refer';

  @override
  String get doctorReferDone =>
      'File referred. The doctor gets a notification without any content.';

  @override
  String get doctorReferrals => 'Referrals';

  @override
  String get doctorReferralsMine => 'Referred by you';

  @override
  String get doctorOpinions => 'Medical opinions';

  @override
  String get doctorOpinionsEmpty => 'No opinion yet.';

  @override
  String get doctorOpinionWrite => 'Write an opinion';

  @override
  String get doctorOpinionHint =>
      'An advisory opinion locked on your phone for the gouvernorat and committee doctors holding the file, and for the doctor who referred it.';

  @override
  String get doctorOpinionSend => 'Send the opinion';

  @override
  String get doctorOpinionSent => 'Opinion sent, locked.';

  @override
  String get doctorOpinionMine => 'Your opinion';

  @override
  String get doctorOpinionCannotOpen =>
      'This opinion cannot be opened with your key.';

  @override
  String get doctorPendingTitle => 'Files waiting for a new member';

  @override
  String get doctorPendingShare => 'Lock for them';

  @override
  String get doctorPendingReasonHint =>
      'Your phone opens each file to lock its key for the new member. Each opening is recorded with the reason.';

  @override
  String get doctorPendingDone =>
      'The files are now available to the new member.';

  @override
  String get medicalOpeningsTitle => 'Who saw my medical file';

  @override
  String get medicalOpeningsEmpty =>
      'Nobody has opened the locked part of your file.';

  @override
  String get medicalOpeningsNote =>
      'Only the role is shown, never the doctors\' names.';

  @override
  String get medicalOpeningCommittee => 'The medical committee';

  @override
  String get medicalOpeningOpened => 'Opened the file';

  @override
  String get pushMedicalReferralTitle => 'A medical file was referred to you';

  @override
  String get pushMedicalReferralBody => 'Open it in the doctor\'s space.';

  @override
  String get pushMedicalOpinionTitle => 'New medical opinion';

  @override
  String get pushMedicalOpinionBody =>
      'A specialist\'s opinion on a file you follow. Open it in the doctor\'s space.';

  @override
  String get errorTooManyReferrals =>
      'The file reached the maximum number of referrals (5).';

  @override
  String get errorAlreadyHoldsFile =>
      'One of the chosen doctors already holds the file.';

  @override
  String get errorReferralNotAllowed =>
      'A specialist cannot refer the file on.';

  @override
  String get errorRecipientsChanged =>
      'The list of readers changed. Try again.';

  @override
  String get errorInvalidRecipient =>
      'The file cannot be locked for this doctor.';

  @override
  String doctorPendingBody(int count, String name) {
    return '$count item(s) for $name';
  }

  @override
  String doctorOpinionBy(String specialty) {
    return 'Specialist: $specialty';
  }

  @override
  String medicalOpeningCp(String gouvernorat) {
    return 'Civil Protection doctor, gouvernorat of $gouvernorat';
  }

  @override
  String medicalOpeningSpecialist(String specialty, String workplace) {
    return 'Specialist: $specialty, $workplace';
  }

  @override
  String medicalOpeningReferral(String specialty) {
    return 'Your file was referred to a specialist in $specialty';
  }

  @override
  String medicalOpeningsCount(int count) {
    return 'Who saw my medical file ($count)';
  }

  @override
  String get envBannerDevelopment =>
      '[SIM] Development environment: all data is test data';

  @override
  String get envBannerPilot => '[SIM] Field pilot environment: test data';

  @override
  String get envBannerTraining => '[SIM] Exercise: test data, not real reports';

  @override
  String get orgReadiness => 'Readiness';

  @override
  String orgReadinessMissing(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count missing requirements',
      one: '1 missing requirement',
    );
    return '$_temp0';
  }

  @override
  String get orgReadinessDone => 'All requirements are met';

  @override
  String get orgMissingTitle => 'Missing requirements';

  @override
  String get orgSectionsTitle => 'Sections';

  @override
  String get orgSectionCard => 'Card';

  @override
  String get orgSectionEquipment => 'Equipment and maintenance';

  @override
  String get orgSectionHazmat => 'Hazardous materials';

  @override
  String get orgSectionEvacuation => 'Evacuation';

  @override
  String get orgSectionReports => 'Reports';

  @override
  String get orgSectionCertificates => 'Certificates';

  @override
  String get orgSectionMembers => 'Members and roles';

  @override
  String get orgSectionPortal => 'Portal';

  @override
  String get orgReportAs => 'Report for the institution';

  @override
  String get orgPendingNote =>
      'Under review: reporting for the institution becomes possible once the Office approves it.';

  @override
  String get orgRegister => 'Register an institution';

  @override
  String orgRegisterStep(int current, int total) {
    return 'Step $current of $total';
  }

  @override
  String get orgRegisterKindTitle => 'What kind is your institution?';

  @override
  String get orgRegisterIdentityTitle => 'Identifier and contact';

  @override
  String get orgRegisterLocationTitle => 'Location and building';

  @override
  String get orgRegisterReviewTitle => 'Review';

  @override
  String get orgName => 'Institution name';

  @override
  String get orgIdentifierType => 'Identifier type';

  @override
  String get orgIdentifierMf => 'Tax identifier';

  @override
  String get orgIdentifierRne => 'National business register';

  @override
  String get orgIdentifier => 'Identifier';

  @override
  String get orgManagerName => 'Manager: full name';

  @override
  String get orgManagerPhone => 'Manager: phone';

  @override
  String get orgContactEmail => 'Institution e-mail';

  @override
  String get orgUseMyLocation => 'Use my current location';

  @override
  String orgLocationSet(String lat, String lon) {
    return 'Location: $lat, $lon';
  }

  @override
  String get orgLocationUnavailable =>
      'Location unavailable. Turn on location and try again.';

  @override
  String get orgLocationRequired => 'Set the institution\'s location.';

  @override
  String get orgReceivesPublic => 'Receives the public';

  @override
  String get orgFloors => 'Floors';

  @override
  String get orgHeight => 'Height (m)';

  @override
  String get orgNext => 'Next';

  @override
  String get orgBack => 'Back';

  @override
  String get orgSubmit => 'Send the registration';

  @override
  String get orgRegisteredTitle => 'Registration sent';

  @override
  String get orgRegisteredBody =>
      'The institution stays “under review” until the Office approves it.';

  @override
  String get orgOpenInstitution => 'Open “My institution”';

  @override
  String get orgInvalidIdentifier =>
      'Invalid identifier: 7 digits and a letter.';

  @override
  String get orgInvalidPhone =>
      'Phone: 8 digits, or +216 followed by 8 digits.';

  @override
  String get orgInvalidNumber => 'Enter a whole number within the limits.';

  @override
  String get orgInvalidEmail => 'Invalid e-mail.';

  @override
  String get orgEmailNotVerified =>
      'Confirm your e-mail before registering an institution.';

  @override
  String get orgIdentifierTaken => 'This identifier is already registered.';

  @override
  String get orgKindFieldsTitle => 'Kind-specific';

  @override
  String get orgKindFieldsSim =>
      'Working list [SIM] pending the Office\'s approval';

  @override
  String get orgKindFieldsEmpty => 'No field specific to this kind.';

  @override
  String get orgCardTabIdentity => 'Identity';

  @override
  String get orgCardTabBuilding => 'Building';

  @override
  String get orgEdit => 'Edit';

  @override
  String get orgSave => 'Save';

  @override
  String get orgCancel => 'Cancel';

  @override
  String get orgSaved => 'Saved.';

  @override
  String get orgVersionConflict =>
      'Someone else changed the card meanwhile. Reload and try again.';

  @override
  String get orgYes => 'Yes';

  @override
  String get orgNo => 'No';

  @override
  String get orgNotSet => 'Not set';

  @override
  String get orgEquipmentEmpty => 'No equipment registered.';

  @override
  String orgEquipmentCount(int count) {
    return 'Count: $count';
  }

  @override
  String get orgMaintenanceOk => 'Maintenance up to date';

  @override
  String get orgMaintenanceDueSoon => 'Maintenance due soon';

  @override
  String get orgMaintenanceOverdue => 'Maintenance overdue';

  @override
  String get orgMaintenanceUnknown => 'No maintenance date';

  @override
  String orgMaintenanceNext(String date) {
    return 'Next maintenance: $date';
  }

  @override
  String get orgLogMaintenance => 'Log a maintenance';

  @override
  String get orgMaintenanceLogged => 'Maintenance logged.';

  @override
  String get orgEvacuationEmpty =>
      'No point on the map. Points are added on the portal.';

  @override
  String get orgCertificatesEmpty => 'No certificate yet.';

  @override
  String orgCertificateValidUntil(String date) {
    return 'Valid until $date';
  }

  @override
  String get orgMembersEmpty => 'No member.';

  @override
  String get orgInvite => 'Invite a member';

  @override
  String get orgInviteEmail => 'E-mail';

  @override
  String get orgInviteRole => 'Role';

  @override
  String get orgInviteSend => 'Send the invitation';

  @override
  String orgInviteSent(String email) {
    return 'Invitation sent to $email.';
  }

  @override
  String get orgAdminOnly => 'Administrator only.';

  @override
  String get orgKindHealth => 'Health';

  @override
  String get orgKindEnergy => 'Energy and fuel';

  @override
  String get orgKindTourism => 'Tourism';

  @override
  String get orgKindEducation => 'Education';

  @override
  String get orgKindSocialCare => 'Social care';

  @override
  String get orgKindPublicAdmin => 'Public administration';

  @override
  String get orgKindCultureSport => 'Culture and sport';

  @override
  String get orgKindCommercial => 'Commercial';

  @override
  String get orgKindTransport => 'Transport';

  @override
  String get orgKindReligious => 'Religious';

  @override
  String get kindFieldReceptionPhone => 'Reception number';

  @override
  String get kindFieldBeds => 'Beds';

  @override
  String get kindFieldIcu => 'Intensive care';

  @override
  String get kindFieldOxygenHours => 'Oxygen reserve (hours)';

  @override
  String get kindFieldGenerator => 'Generator';

  @override
  String get kindFieldHelipad => 'Helipad';

  @override
  String get kindFieldNonAmbulatory => 'Non-ambulatory people';

  @override
  String get kindFieldWorkersPerShift => 'Workers per shift';

  @override
  String get kindFieldSelfFireFighting => 'Own fire-fighting means';

  @override
  String get kindFieldTanks => 'Tanks';

  @override
  String get kindFieldFuelTypes => 'Fuel types';

  @override
  String get kindFieldStorageM3 => 'Storage (m³)';

  @override
  String get kindFieldShutoffValves => 'Shut-off valves';

  @override
  String get kindFieldRooms => 'Rooms';

  @override
  String get kindFieldGuestLanguages => 'Guest languages';

  @override
  String get kindFieldPoolOrBeach => 'Pool or beach';

  @override
  String get kindFieldOccupancyPct => 'Occupancy (%)';

  @override
  String get kindFieldStudents => 'Students';

  @override
  String get kindFieldAgeRange => 'Age range';

  @override
  String get kindFieldBoarding => 'Boarding';

  @override
  String get kindFieldStudentsSpecialNeeds => 'Students with special needs';

  @override
  String get kindFieldResidents => 'Residents';

  @override
  String get kindFieldNightWatch => 'Night watch';

  @override
  String get kindFieldStaff => 'Staff';

  @override
  String get kindFieldArchive => 'Archive';

  @override
  String get kindFieldSeatedCapacity => 'Seats';

  @override
  String get kindFieldStands => 'Stands';

  @override
  String get kindFieldShops => 'Shops';

  @override
  String get kindFieldUndergroundParking => 'Underground parking';

  @override
  String get kindFieldDailyPassengers => 'Daily passengers';

  @override
  String get kindFieldEmergencyExits => 'Emergency exits';

  @override
  String get kindFieldPeakTimes => 'Peak times';

  @override
  String get orgVisibilityPublic => 'Public';

  @override
  String get orgVisibilityOrgOffice => 'Institution and Office';

  @override
  String get orgVisibilityIncident => 'On a nearby report';

  @override
  String get orgReqSafetyFile => 'Safety file (stored)';

  @override
  String get orgReqSafetyPlan => 'Safety plan (stored)';

  @override
  String get orgReqSafetyTeam =>
      'Safety team: a representative and at least one member';

  @override
  String get orgReqTraining =>
      'Every team member has a training date, none expired';

  @override
  String get orgReqHazmatSds =>
      'A safety data sheet for every hazardous material';

  @override
  String get orgReqEquipment => 'At least one equipment item, none overdue';

  @override
  String get orgReqEvacuationPoints =>
      'At least one evacuation point on the map';

  @override
  String get orgEquipExtinguisher => 'Fire extinguisher';

  @override
  String get orgEquipFireHoseReel => 'Fire hose reel';

  @override
  String get orgEquipSprinkler => 'Sprinkler';

  @override
  String get orgEquipSmokeDetector => 'Smoke detector';

  @override
  String get orgEquipAlarmPanel => 'Alarm panel';

  @override
  String get orgEquipEmergencyLighting => 'Emergency lighting';

  @override
  String get orgEquipFireDoor => 'Fire door';

  @override
  String get orgEquipOther => 'Other';

  @override
  String get orgFeatureEvacuationPoint => 'Evacuation and assembly point';

  @override
  String get orgFeatureWaterPoint => 'Water point';

  @override
  String get orgFeatureAlarm => 'Alarm';

  @override
  String get orgRoleAdmin => 'Administrator';

  @override
  String get orgRoleEditor => 'Editor';

  @override
  String get orgRoleMember => 'Member';

  @override
  String get orgCertDraft => 'Draft';

  @override
  String get orgCertSubmitted => 'Submitted';

  @override
  String get orgCertApproved => 'Approved';

  @override
  String get orgCertRejected => 'Rejected';

  @override
  String get orgCertRevoked => 'Revoked';

  @override
  String get orgAlertTrainingExpired => 'Expired training in the safety team';

  @override
  String get orgAlertTrainingExpiring =>
      'Training expiring soon in the safety team';

  @override
  String get orgAlertMaintenanceOverdue => 'Equipment maintenance overdue';

  @override
  String get orgAlertMaintenanceDueSoon => 'Equipment maintenance due soon';

  @override
  String get orgKindLabelTitle => 'Kind';

  @override
  String get orgSectionMessages => 'Office messages';

  @override
  String get orgSectionActivities => 'Drills and events';

  @override
  String get orgSectionAwareness => 'Awareness';

  @override
  String orgMessagesPending(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count Office messages await your acknowledgement',
      one: '1 Office message awaits your acknowledgement',
    );
    return '$_temp0';
  }

  @override
  String get orgMessagesPendingHint =>
      'Open them and confirm you have read them.';

  @override
  String get orgMessagesEmpty => 'No message from the Office yet.';

  @override
  String get orgMessageAck => 'I have read it';

  @override
  String get orgMessageWaiting => 'Acknowledgement requested';

  @override
  String orgMessageAcked(String date) {
    return 'Acknowledged on $date';
  }

  @override
  String get orgMessageAckDone => 'The Office knows you have read it.';

  @override
  String get orgMessageAckEditors =>
      'An editor or administrator of the institution confirms the reading.';

  @override
  String get orgAwarenessEmpty =>
      'No awareness tips for your kind of institution yet.';

  @override
  String get orgAwarenessIntro =>
      'Tips the Office prepared for institutions of your kind.';

  @override
  String get orgActivitiesEmpty => 'No drill or event recorded yet.';

  @override
  String get orgActivityDrill => 'Drill';

  @override
  String get orgActivityEvent => 'Public event';

  @override
  String get orgActivityAdd => 'Add a drill or event';

  @override
  String get orgActivityHint =>
      'A drill is recorded once held; a public event is declared ahead so the Office can prepare.';

  @override
  String get orgActivityTitle => 'Title';

  @override
  String get orgActivityTitleRequired => 'Enter a title.';

  @override
  String get orgActivityStarts => 'Date';

  @override
  String get orgActivityEnds => 'End date (optional)';

  @override
  String get orgActivityParticipants => 'Participants (optional)';

  @override
  String orgActivityParticipantsCount(int count) {
    return '$count participants';
  }

  @override
  String get orgActivityNotes => 'Notes (optional)';

  @override
  String get orgActivityDelete => 'Delete';

  @override
  String orgActivityDeleteConfirm(String title) {
    return 'Delete “$title”?';
  }

  @override
  String get orgActivityDeleted => 'Deleted.';

  @override
  String get orgMaintenanceSheetTitle => 'Log a maintenance';

  @override
  String get orgMaintenanceDate => 'Done on';

  @override
  String get orgMaintenanceNote => 'Note (optional)';

  @override
  String get orgMaintenancePhoto => 'Take a photo';

  @override
  String get orgMaintenancePhotoRetake => 'Retake';

  @override
  String get orgMaintenancePhotoReady => 'Photo attached';

  @override
  String get orgMaintenancePhotoUnsupported => 'Only JPEG or PNG photos.';

  @override
  String get orgMaintenancePhotoTooLarge => 'The photo is larger than 10 MB.';

  @override
  String get orgMaintenancePhotoFailed =>
      'The photo could not be sent; the maintenance was not recorded.';

  @override
  String get orgMaintenanceSave => 'Record';

  @override
  String get orgMaintenanceHistory => 'Maintenance log';

  @override
  String get orgMaintenanceHistoryEmpty => 'No maintenance recorded yet.';

  @override
  String get orgMaintenancePhotoStored => 'Photo kept';

  @override
  String get orgMaintenancePhotoChecking => 'Photo being checked';

  @override
  String get errorAckNotRequired =>
      'This message does not ask for an acknowledgement.';

  @override
  String get errorDrillInFuture =>
      'A drill is recorded once held: choose today or an earlier date.';

  @override
  String get errorInvalidDates => 'The end date must follow the start date.';

  @override
  String get errorMaintenanceInFuture =>
      'A maintenance cannot be dated in the future.';

  @override
  String get errorInvalidDocument =>
      'The photo is not valid for this maintenance.';

  @override
  String get orgAlertCertificateExpiring =>
      'The safety certificate expires soon';

  @override
  String get orgAlertCertificateExpired => 'The safety certificate has expired';

  @override
  String get orgAlertCertificateNeedsUpdate =>
      'The safety certificate needs updating';

  @override
  String get orgCertNeedsUpdate => 'Needs updating';

  @override
  String orgCertNeedsUpdateBody(String sections) {
    return 'Changed since approval: $sections. Generate a new certificate on the portal.';
  }

  @override
  String get orgCertUpToDate => 'Matches the institution';

  @override
  String get orgCertStamped => 'Stamped';

  @override
  String get orgCertSectionIdentity => 'Identity';

  @override
  String get orgCertSectionBuilding => 'Building';

  @override
  String get orgCertSectionClassification => 'Classification';

  @override
  String get orgCertSectionHazmat => 'Hazardous materials';

  @override
  String get orgCertSectionDocuments => 'Documents';

  @override
  String get orgCertSectionSafetyTeam => 'Safety team';

  @override
  String get orgCertSectionEvacuation => 'Evacuation';

  @override
  String get orgSectionRecords => 'Reports and records';

  @override
  String get orgRecordsHint =>
      'Everything the Office recorded about the institution: visit reports, reservations and deadlines, certificates, drills and the annual report. Requests and answers are made on the portal.';

  @override
  String get orgRecordsVisits => 'Prevention visits';

  @override
  String get orgRecordsVisitsEmpty => 'No prevention visit yet.';

  @override
  String get orgVisitOriginRequest => 'Requested by the institution';

  @override
  String get orgVisitOriginOffice => 'Scheduled by the Office';

  @override
  String get orgVisitStatusRequested => 'Requested';

  @override
  String get orgVisitStatusScheduled => 'Scheduled';

  @override
  String get orgVisitStatusInspected => 'Inspected, decision pending';

  @override
  String get orgVisitStatusDecided => 'Decided';

  @override
  String get orgVisitStatusCancelled => 'Cancelled';

  @override
  String get orgVisitDecisionApproved => 'Approved';

  @override
  String get orgVisitDecisionReservations => 'Approved with reservations';

  @override
  String get orgVisitDecisionRefused => 'Refused';

  @override
  String orgVisitOn(String date) {
    return 'Visit on $date';
  }

  @override
  String orgVisitInspector(String name) {
    return 'Inspector: $name';
  }

  @override
  String orgVisitComparison(int conform, int nonconform, int notChecked) {
    return 'Comparison: $conform conforming · $nonconform non-conforming · $notChecked not checked';
  }

  @override
  String orgVisitReason(String reason) {
    return 'Reason: $reason';
  }

  @override
  String get orgVisitReport => 'Visit report (PDF)';

  @override
  String get orgCertificatePdf => 'Certificate (PDF)';

  @override
  String get orgPdfUnavailable => 'The document could not be opened.';

  @override
  String get orgRecordsReservations => 'Reservations and deadlines';

  @override
  String get orgRecordsReservationsEmpty => 'No reservation to address.';

  @override
  String orgReservationDue(String date) {
    return 'Due by $date';
  }

  @override
  String get orgReservationOpen => 'Open';

  @override
  String get orgReservationResponded => 'Answered, awaiting the Office';

  @override
  String get orgReservationOverdue => 'Overdue';

  @override
  String get orgReservationLifted => 'Lifted';

  @override
  String get orgCertKindSafety => 'Safety certificate';

  @override
  String get orgCertKindPrevention => 'Prevention certificate';

  @override
  String get orgCertPreventionSim => '[SIM] Model awaiting the Office';

  @override
  String get orgRecordsDrills => 'Drill reports';

  @override
  String get orgRecordsDrillsEmpty => 'No drill recorded this year.';

  @override
  String get orgRecordsAnnual => 'Annual report';

  @override
  String get orgRecordsYear => 'Year';

  @override
  String orgAnnualDrills(int count, int participants) {
    return '$count drill(s), $participants participant(s)';
  }

  @override
  String orgAnnualEvents(int count) {
    return '$count public event(s)';
  }

  @override
  String orgAnnualMaintenance(int count) {
    return '$count maintenance operation(s)';
  }

  @override
  String orgAnnualTraining(int valid, int expiring, int expired) {
    return 'Training: $valid valid · $expiring expiring · $expired expired';
  }

  @override
  String orgAnnualVisits(int count) {
    return '$count prevention visit(s)';
  }

  @override
  String orgAnnualReservations(int opened, int lifted, int overdue) {
    return 'Reservations: $opened issued · $lifted lifted · $overdue overdue';
  }

  @override
  String orgAnnualCertificates(int count, int stamps) {
    return '$count certificate(s), $stamps stamp(s)';
  }

  @override
  String orgAnnualReports(int count) {
    return '$count report(s) sent from the institution';
  }

  @override
  String get orgRecordsReminders => 'Reminders';

  @override
  String get orgRecordsRemindersEmpty => 'Nothing to do for now.';

  @override
  String get orgAlertVisitScheduled => 'A prevention visit is scheduled';

  @override
  String get orgAlertReservationDueSoon => 'A reservation is due soon';

  @override
  String get orgAlertReservationOverdue => 'A reservation is overdue';

  @override
  String get orgAlertPreventionExpiring =>
      'The prevention certificate expires soon';

  @override
  String get orgAlertPreventionExpired =>
      'The prevention certificate has expired';

  @override
  String get listenAction => 'Listen';

  @override
  String get listenStop => 'Stop reading';

  @override
  String get listenNoVoice =>
      'No voice for this language on your phone. Install one in the phone settings: Accessibility, then “Text-to-speech”.';

  @override
  String get listenFailed => 'Could not read aloud.';

  @override
  String get a11yTitle => 'Accessibility';

  @override
  String get a11ySubtitle => 'Read aloud and flashes for deaf users';

  @override
  String get a11yUrgentSection =>
      'When an urgent alert arrives while the app is open';

  @override
  String get a11yScreenFlash => 'Screen flash';

  @override
  String get a11yScreenFlashHelp => 'Three red flashes, one per second';

  @override
  String get a11yTorchFlash => 'Camera light flash';

  @override
  String get a11yTorchFlashHelp => 'Three flashes, one per second';

  @override
  String get a11yTorchUnavailable => 'No light on this phone';

  @override
  String get a11yReadAlerts => 'Read the alert aloud';

  @override
  String get a11yReadAlertsHelp => 'The title and text, in the app’s language';

  @override
  String get a11yTry => 'Try';

  @override
  String get a11yTrySample => 'Test alert from e-Himaya. There is no danger.';

  @override
  String get a11yTryNothing => 'Choose at least one cue.';

  @override
  String get a11yAlwaysNote =>
      'An urgent notification always vibrates (long-short-long) and lights the LED. When the app is closed, turn on “Flash notifications” in the phone’s accessibility settings if it has them.';

  @override
  String get a11yPhoneSection => 'In the phone settings';

  @override
  String get a11yPhoneNote =>
      'Text size and the screen reader (TalkBack or VoiceOver) are set in the phone; the app follows them up to 200%. Guides, tips and alerts have a “Listen” button.';

  @override
  String get a11ySimpleSection => 'Simplified mode';

  @override
  String get a11ySimpleMode => 'Simplified mode';

  @override
  String get a11ySimpleModeHelp =>
      'A home with five large buttons in plain words, within reach of the thumb.';

  @override
  String get simpleCall198 => 'Call Civil Protection 198';

  @override
  String get simpleReport => 'Report a danger';

  @override
  String get simpleSosMessage => 'Send a help message to my family';

  @override
  String get simpleWhatToDo => 'What should I do?';

  @override
  String get simpleAlerts => 'Alerts';

  @override
  String get simpleSosHint => 'Emergency: press and hold the red button.';

  @override
  String get simpleShowAll => 'Show all options';

  @override
  String get rateTitle => 'Rate the app';

  @override
  String get rateSubtitle => 'Your opinion improves the app';

  @override
  String get rateQuestion => 'What do you think of the app?';

  @override
  String rateStar(int count) {
    return '$count out of 5';
  }

  @override
  String get rateRemark => 'Remark (optional)';

  @override
  String get rateSend => 'Send';

  @override
  String get rateChooseStars => 'Choose a number of stars.';

  @override
  String get rateThanks => 'Thank you, your rating was sent.';

  @override
  String get rateContactNote => 'Need an answer? Use “Contact us”.';

  @override
  String get introReplayTitle => 'Introduction tour';

  @override
  String get introReplaySubtitle => 'The five cards from the first launch';

  @override
  String get institutionRegister => 'Register my institution';

  @override
  String get emailConfirmTitle => 'Work e-mail';

  @override
  String get emailConfirmBody =>
      'To register an institution we need a confirmed e-mail. We send a 6-digit code to it.';

  @override
  String get emailField => 'E-mail';

  @override
  String get emailSendCode => 'Send the code';

  @override
  String emailCodeSent(String email) {
    return 'A code was sent to $email. Valid for 10 minutes.';
  }

  @override
  String get emailCodeField => 'Code';

  @override
  String get emailVerify => 'Confirm';

  @override
  String emailConfirmed(String email) {
    return 'E-mail confirmed: $email';
  }

  @override
  String get emailChange => 'Change e-mail';

  @override
  String get emailCodeInvalid => 'Wrong code.';

  @override
  String get emailCodeExpired => 'The code expired. Ask for a new one.';

  @override
  String get staffAppTitle => 'e-Himaya Field Response';

  @override
  String get staffSignInTitle => 'Team leader sign-in';

  @override
  String get staffSignInBody =>
      'You sign in on this phone\'s browser with your staff account and your second factor. No password is typed in this app.';

  @override
  String get staffSignIn => 'Sign in';

  @override
  String get staffCodeIntro => 'Check that the sign-in page shows this code:';

  @override
  String staffCodeSemantics(String code) {
    return 'Sign-in code $code';
  }

  @override
  String get staffOpenSignInPage => 'Open the sign-in page';

  @override
  String get staffWaitingSignIn => 'Waiting for the sign-in…';

  @override
  String get staffSignInRefused =>
      'Sign-in refused. Check that your account has the team leader role.';

  @override
  String get staffSignInExpired => 'The code expired. Sign in again.';

  @override
  String get staffWiped =>
      'This phone was withdrawn from the team leaders\' phones. Its data was erased.';

  @override
  String get staffPinWiped =>
      'Five wrong PINs: the data on this phone was erased. Sign in again.';

  @override
  String get staffOffline =>
      'No connection to the operations room. What you see is the last copy.';

  @override
  String get staffPinCreate => 'Choose a 6-digit PIN';

  @override
  String get staffPinConfirm => 'Type the PIN again';

  @override
  String get staffPinEnter => 'Enter your PIN';

  @override
  String get staffPinHelp =>
      'It is asked after 5 minutes away from the app. Five wrong PINs erase the phone.';

  @override
  String get staffPinLabel => 'PIN';

  @override
  String get staffPinMismatch => 'The two PINs differ. Start again.';

  @override
  String staffPinWrong(int left) {
    return 'Wrong PIN. $left tries left.';
  }

  @override
  String get staffSignOut => 'Sign out and erase';

  @override
  String get staffShiftTitle => 'Start of shift';

  @override
  String staffHello(String name) {
    return 'Hello $name';
  }

  @override
  String get staffChooseVehicle => 'Your vehicle';

  @override
  String get staffNoVehicles =>
      'No vehicle in your gouvernorat. Ask the operations room.';

  @override
  String get staffVehicleTaken => 'already on shift';

  @override
  String get staffCrewSize => 'Crew on board';

  @override
  String staffCrewCount(int count) {
    return '$count crew';
  }

  @override
  String get staffLess => 'Less';

  @override
  String get staffMore => 'More';

  @override
  String get staffCrewNames => 'Crew names';

  @override
  String get staffOptional => 'Optional';

  @override
  String get staffStartShift => 'Start the shift';

  @override
  String get staffEndShift => 'End the shift';

  @override
  String get staffEndShiftConfirm =>
      'The vehicle will no longer receive missions on this phone.';

  @override
  String get staffOnShift => 'On shift';

  @override
  String get staffActiveMissions => 'Missions';

  @override
  String get staffRecentMissions => 'Finished in the last hours';

  @override
  String get staffNoMission =>
      'No mission. The phone rings when the room orders the vehicle.';

  @override
  String get staffNewMission => 'New mission';

  @override
  String get staffOrder => 'Order';

  @override
  String get staffAcknowledge => 'Received';

  @override
  String get staffMissionGone => 'This mission is no longer on the vehicle.';

  @override
  String get staffStatusOrdered => 'Ordered';

  @override
  String get staffStatusEnRoute => 'En route';

  @override
  String get staffStatusOnScene => 'On scene';

  @override
  String get staffStatusReleased => 'Released';

  @override
  String get staffStatusCancelled => 'Cancelled';

  @override
  String staffNearScene(int meters) {
    return 'You are $meters m from the incident. Arrived?';
  }

  @override
  String get staffSeverity => 'Severity';

  @override
  String get staffSeverity1 => '1 · Minor';

  @override
  String get staffSeverity2 => '2 · Moderate';

  @override
  String get staffSeverity3 => '3 · Serious';

  @override
  String get staffSeverity4 => '4 · Critical';

  @override
  String get staffCrewDanger => 'Danger to the crew';

  @override
  String get staffSend => 'Send';

  @override
  String get staffDeceased => 'Deceased';

  @override
  String get staffRescued => 'Survivors';

  @override
  String get staffTrapped => 'Trapped';

  @override
  String get staffAddTransport => 'Transfer a patient';

  @override
  String get staffTriage => 'Triage';

  @override
  String get staffTriageRed => 'Red · immediate';

  @override
  String get staffTriageYellow => 'Yellow · urgent';

  @override
  String get staffTriageGreen => 'Green · minor';

  @override
  String get staffTriageBlack => 'Black · deceased';

  @override
  String get staffAge => 'Age';

  @override
  String get staffSex => 'Sex';

  @override
  String get staffSexFemale => 'Female';

  @override
  String get staffSexMale => 'Male';

  @override
  String get staffUnknown => 'Unknown';

  @override
  String get staffHospital => 'Hospital';

  @override
  String get staffKindFireEngine => 'Fire engine';

  @override
  String get staffKindWaterTanker => 'Water tanker';

  @override
  String get staffKindAmbulance => 'Ambulance';

  @override
  String get staffKindRescue => 'Rescue vehicle';

  @override
  String get staffKindHeavy => 'Heavy equipment';

  @override
  String get staffKindDrone => 'Drone';

  @override
  String get staffKindExtinguisher => 'Large extinguisher';

  @override
  String get staffKindBoat => 'Boat';

  @override
  String get staffKindWaterBomber => 'Water bomber';

  @override
  String get staffKindHelicopter => 'Helicopter';

  @override
  String get staffKindCommand => 'Command vehicle';

  @override
  String get staffKindOther => 'Other';

  @override
  String get staffErrVehicleTaken =>
      'Another leader already holds this vehicle.';

  @override
  String get staffErrShiftOpen => 'You already have a shift open.';

  @override
  String get staffErrMissionActive =>
      'A mission is still in progress: finish it first.';

  @override
  String get staffErrNotOnScene => 'Mark the arrival on scene first.';

  @override
  String get staffErrNoShift => 'No shift open on this phone.';

  @override
  String get staffErrGeneric =>
      'The room refused this action. Try again or call the room.';

  @override
  String staffOnline(int seconds) {
    return 'Connected · updated $seconds s ago';
  }

  @override
  String staffOnlineMinutes(int minutes) {
    return 'Connected · updated $minutes min ago';
  }

  @override
  String get staffMission => 'Mission';

  @override
  String get staffHighPriority => 'High priority';

  @override
  String get staffRoomNote => 'Room\'s note';

  @override
  String staffDistanceKm(String km) {
    return '$km km away';
  }

  @override
  String get staffStepReceived => 'Mission received';

  @override
  String get staffStepLeft => 'We left';

  @override
  String get staffStepOnTheWay => 'On the way';

  @override
  String get staffStepArrived => 'Arrived';

  @override
  String get staffStepOver => 'Intervention over';

  @override
  String get staffStepLeftScene => 'Left the scene';

  @override
  String get staffStepAtHospital => 'At the hospital';

  @override
  String get staffStepAvailable => 'Free on the way back';

  @override
  String get staffStepBackAtUnit => 'Back at the unit';

  @override
  String get staffBackEndsMission =>
      'Back at the unit ends the mission and frees the vehicle.';

  @override
  String get staffRecordTitle => 'Crew and resources';

  @override
  String get staffRecordCrew => 'Agents on the mission';

  @override
  String get staffRecordUsed => 'Resources used';

  @override
  String get staffRecordSend => 'Send to the room';

  @override
  String get staffUsedWater => 'Water (m³)';

  @override
  String get staffUsedFoam => 'Foam (L)';

  @override
  String get staffUsedPowder => 'Powder (kg)';

  @override
  String get staffUsedCo2 => 'CO₂ (kg)';

  @override
  String get staffUsedExtinguishers => 'Extinguishers used';

  @override
  String get staffUsedOxygen => 'Oxygen (L)';

  @override
  String get staffUsedFuel => 'Fuel (L)';

  @override
  String get staffUsedSandbags => 'Sandbags';

  @override
  String get staffUsedAbsorbent => 'Absorbent (kg)';

  @override
  String get staffDamagesTitle => 'Damage: burnt areas and farm losses';

  @override
  String get staffDamagesHint =>
      'Forest in hectares; cereals in hectares, hay and straw in bales.';

  @override
  String get staffDamageForest => 'Burnt forest';

  @override
  String get staffDamageAgri => 'Farm loss';

  @override
  String get staffDamageAddForest => 'Add burnt forest';

  @override
  String get staffDamageAddAgri => 'Add a farm loss';

  @override
  String get staffDamagePlace => 'Place';

  @override
  String get staffDamageCrop => 'Crop or fodder';

  @override
  String get staffDamageValue => 'Amount';

  @override
  String get staffDamageRemove => 'Remove this line';

  @override
  String get staffDamageHectare => 'hectares';

  @override
  String get staffDamageBale => 'bales';

  @override
  String get staffDamageBag => 'bags';

  @override
  String staffRecordAgents(int count) {
    return '$count agents';
  }

  @override
  String staffAwayFrom(int meters) {
    return 'You are $meters m from the scene';
  }

  @override
  String get staffRoute => 'Route';

  @override
  String get staffRoom => 'Room';

  @override
  String get staffReporter => 'Reporter';

  @override
  String get staffAskBackup => 'Request backup';

  @override
  String get staffAlertSent => 'Sent to the room.';

  @override
  String staffAlertSeen(String time) {
    return 'Room saw it at $time';
  }

  @override
  String get staffAlertWaiting => 'Waiting for the room';

  @override
  String get staffAlertChoose => 'Tap what applies, then send.';

  @override
  String get staffBackupFireEngine => 'Fire engine';

  @override
  String get staffBackupAmbulance => 'Ambulance';

  @override
  String get staffBackupExtrication => 'Rescue (cutting)';

  @override
  String get staffBackupLadder => 'Ladder';

  @override
  String get staffBackupWaterTanker => 'Water tanker';

  @override
  String get staffBackupHazmat => 'Hazardous materials';

  @override
  String get staffBackupPolice => 'Security';

  @override
  String get staffBackupHeavy => 'Heavy equipment';

  @override
  String get staffBackupBoat => 'Rescue boat';

  @override
  String get staffBackupDivers => 'Divers';

  @override
  String get staffBackupWaterBomber => 'Water bomber';

  @override
  String get staffBackupHelicopter => 'Helicopter';

  @override
  String get staffDangerFireSpread => 'Fire spreading';

  @override
  String get staffDangerCollapse => 'Collapse';

  @override
  String get staffDangerGas => 'Gas or hazardous materials';

  @override
  String get staffDangerElectricity => 'Electricity';

  @override
  String get staffDangerViolence => 'Assault';

  @override
  String get staffDangerTraffic => 'Traffic';

  @override
  String get staffSituation => 'Situation report';

  @override
  String get staffSituationDue => 'First report: under 30 seconds';

  @override
  String staffSituationLast(String time, String severity) {
    return 'Last report $time · $severity';
  }

  @override
  String get staffType => 'Type';

  @override
  String staffConfirmed(String type) {
    return 'Confirmed: $type';
  }

  @override
  String get staffDifferent => 'Different';

  @override
  String get staffNeedBackup => 'Backup needed?';

  @override
  String get staffNo => 'No';

  @override
  String get staffYes => 'Yes';

  @override
  String get staffLiveCounts => 'Live counts';

  @override
  String get staffInjuredLight => 'Lightly injured';

  @override
  String get staffInjuredSerious => 'Seriously injured';

  @override
  String get staffTransported => 'Transported';

  @override
  String get staffAttachments => 'Attachments';

  @override
  String get staffPhoto => 'Photo';

  @override
  String get staffVoice => 'Voice note';

  @override
  String get staffText => 'Text';

  @override
  String get staffSendReport => 'Send the report';

  @override
  String get staffTransportTitle => 'Patients transported (no names)';

  @override
  String staffTransportsCount(int count) {
    return 'Transported ($count)';
  }

  @override
  String get staffHospitalOther => 'Other';

  @override
  String get staffHospitalName => 'Hospital name';

  @override
  String get staffTimeAuto => 'The time is recorded automatically.';

  @override
  String get staffSendNow => 'Send now';

  @override
  String get staffAgeUnder12 => 'Under 12';

  @override
  String get staffAge12 => '12–17';

  @override
  String get staffAge18 => '18–29';

  @override
  String get staffAge30 => '30–44';

  @override
  String get staffAge45 => '45–59';

  @override
  String get staffAge60 => '60 and over';

  @override
  String get staffDetailedReport => 'Detailed report';

  @override
  String get staffDetailedDue =>
      'Answers by tapping, from the approved template';

  @override
  String staffDetailedSent(String time, int version) {
    return 'Sent at $time · template v$version';
  }

  @override
  String staffTemplateVersion(int version) {
    return 'Template version $version';
  }

  @override
  String get staffNote => 'Note';

  @override
  String get staffNoteHint => '500 characters at most';

  @override
  String get staffRequired => 'Required';

  @override
  String get staffRecord => 'Record';

  @override
  String get staffRecordStop => 'Stop';

  @override
  String get staffRecordAgain => 'Record again';

  @override
  String get staffVoiceMax => '60 seconds at most.';

  @override
  String get staffSent => 'Sent.';

  @override
  String get staffErrTooLarge => 'The file is too large.';

  @override
  String get staffErrTooMany => 'This mission already has 20 attachments.';

  @override
  String get staffErrBadMedia => 'This file type is not accepted.';

  @override
  String get staffErrTemplateChanged =>
      'The template changed: open the report again.';

  @override
  String get staffSimTemplate =>
      '[SIM] Model template, until the Office approves it';

  @override
  String get staffSimHospital => '[SIM]';

  @override
  String get staffHospitalBest => 'Best fit';

  @override
  String get staffErNormal => 'ER normal';

  @override
  String get staffErSaturated => 'ER saturated';

  @override
  String get staffErClosed => 'ER closed';

  @override
  String get staffErStale => 'not updated';

  @override
  String get staffHospitalCrewDecides =>
      'Inside the crisis axis: emergency room status and best fit. The crew decides.';

  @override
  String get staffTriageGreenShort => 'Green';

  @override
  String get staffTriageYellowShort => 'Yellow';

  @override
  String get staffTriageRedShort => 'Red';

  @override
  String get staffTriageBlackShort => 'Black';

  @override
  String get staffTransportShort => 'Patients transported';

  @override
  String get staffNoNames => 'no names';

  @override
  String get prevVisitsTitle => 'Prevention visits';

  @override
  String get prevVisitsEmpty => 'No visit scheduled in your governorate.';

  @override
  String get prevMine => 'Mine';

  @override
  String get prevTakenByOther => 'Taken by another inspector';

  @override
  String get prevOnPhone => 'On the phone';

  @override
  String prevScheduledOn(String date) {
    return 'On $date';
  }

  @override
  String get prevNoDate => 'No date';

  @override
  String get prevTake => 'I take it';

  @override
  String get prevTakeHelp =>
      'The visit is kept encrypted on your phone: you can work on site without a network.';

  @override
  String get prevStartGrid => 'Start the inspection';

  @override
  String get prevContinueGrid => 'Continue the inspection';

  @override
  String get prevGridTitle => 'Inspection grid';

  @override
  String get prevSignTitle => 'Attendees and signatures';

  @override
  String get prevDecisionTitle => 'Decision';

  @override
  String prevPending(int count) {
    return '$count waiting to be sent';
  }

  @override
  String get prevSendNow => 'Send now';

  @override
  String get prevSavedOffline =>
      'Kept on the phone, sent when the network is back.';

  @override
  String prevDeclared(String value) {
    return 'Declared: $value';
  }

  @override
  String get prevAllConform => 'All conforming';

  @override
  String get prevObserved => 'Observed';

  @override
  String get prevResultConform => 'Conforming';

  @override
  String get prevResultNonconform => 'Non-conforming';

  @override
  String get prevResultNotChecked => 'Not checked';

  @override
  String get prevReasonMissing => 'Missing';

  @override
  String get prevReasonBroken => 'Out of order';

  @override
  String get prevReasonExpired => 'Expired';

  @override
  String get prevReasonBlocked => 'Blocked';

  @override
  String get prevReasonInsufficient => 'Insufficient';

  @override
  String get prevReasonNotAsPlan => 'Not as on the plan';

  @override
  String get prevNeedsDetail => 'Choose a reason or correct the count';

  @override
  String get prevNoteOptional => 'Note (optional)';

  @override
  String get prevPhoto => 'Photo';

  @override
  String prevPhotos(int count) {
    return 'Photos: $count';
  }

  @override
  String get prevPhotoLimit => '20 photos at most per visit.';

  @override
  String get prevGeneral => 'General photo';

  @override
  String prevSummary(int conform, int nonconform, int notChecked) {
    return '$conform conforming · $nonconform non-conforming · $notChecked not checked';
  }

  @override
  String prevSuggested(String decision) {
    return 'Suggested decision: $decision';
  }

  @override
  String get prevNextSign => 'Next: signatures';

  @override
  String get prevAttendees => 'Attendees';

  @override
  String get prevRepresentative => 'Institution’s representative';

  @override
  String get prevRepresentativeName => 'Representative’s name';

  @override
  String get prevRoleDirector => 'Director';

  @override
  String get prevRoleSafetyOfficer => 'Safety officer';

  @override
  String get prevRoleManager => 'Manager';

  @override
  String get prevRoleGuard => 'Security guard';

  @override
  String get prevRoleTechnician => 'Technician';

  @override
  String get prevSignInspector => 'Inspector’s signature';

  @override
  String get prevSignRepresentative => 'Representative’s signature';

  @override
  String get prevSignHere => 'Sign here with your finger';

  @override
  String get prevClear => 'Clear';

  @override
  String get prevSigned => 'Signed';

  @override
  String get prevSignOff => 'Close and send the inspection';

  @override
  String get prevSignMissing =>
      'Both signatures and the representative’s name are needed.';

  @override
  String prevDetailMissing(int count) {
    return 'Non-conforming items without a reason: $count';
  }

  @override
  String get prevInspectionSent => 'Inspection sent, report issued.';

  @override
  String get prevInspectionQueued =>
      'Inspection kept, sent when the network is back.';

  @override
  String get prevValidFor => 'Valid for';

  @override
  String prevYears(int years) {
    String _temp0 = intl.Intl.pluralLogic(
      years,
      locale: localeName,
      other: '$years years',
      one: '1 year',
    );
    return '$_temp0';
  }

  @override
  String get prevReservations => 'Reservations';

  @override
  String get prevReservationsHelp =>
      'Proposed from the non-conforming items; remove what does not apply.';

  @override
  String get prevDueIn => 'Deadline';

  @override
  String prevMonths(int months) {
    String _temp0 = intl.Intl.pluralLogic(
      months,
      locale: localeName,
      other: '$months months',
      one: '1 month',
    );
    return '$_temp0';
  }

  @override
  String get prevRefusalReason => 'Reason for refusal';

  @override
  String get prevRefuseDanger => 'Serious danger to people';

  @override
  String get prevRefuseExits => 'Exits unusable';

  @override
  String get prevRefuseEquipment => 'Fire equipment insufficient';

  @override
  String get prevRefuseDocuments => 'Safety documents missing';

  @override
  String get prevSendDecision => 'Send the decision';

  @override
  String get prevDecisionSent => 'Decision sent.';

  @override
  String get prevDecisionQueued =>
      'Decision kept, sent after the inspection when the network is back.';

  @override
  String get prevDecisionAfterInspection =>
      'The decision comes after the inspection is closed.';

  @override
  String prevCertificate(String code) {
    return 'Certificate $code';
  }

  @override
  String get prevErrTaken => 'Another inspector took this visit.';

  @override
  String get prevErrTooManyPhotos => 'This visit already has 20 photos.';

  @override
  String get prevErrSignature => 'Invalid signature, sign again.';

  @override
  String get prevErrValidUntil => 'Validity period refused.';

  @override
  String get prevErrState => 'The visit changed on the dashboard.';

  @override
  String get prevSectionEquipment => 'Safety equipment';

  @override
  String get prevSectionSite => 'On-site checks';

  @override
  String get prevSimGrid =>
      '[SIM] On-site checks: model until the Office’s official grid';

  @override
  String prevItemHazmat(int n) {
    return 'Hazardous material $n';
  }

  @override
  String get prevItemCapacity => 'Capacity';

  @override
  String get prevItemFloors => 'Floors';

  @override
  String get prevItemHeight => 'Height (m)';

  @override
  String get prevItemAddress => 'Address';

  @override
  String get prevItemFamily => 'Family';

  @override
  String get prevItemCategory => 'Category';

  @override
  String get prevItemEvacuation => 'Assembly points';

  @override
  String get prevItemRepresentative => 'Team representative';

  @override
  String get prevItemMembers => 'Team members';

  @override
  String get prevItemSafetyFile => 'Safety file';

  @override
  String get prevItemSafetyPlan => 'Safety plan';

  @override
  String get prevItemExits => 'Exits clear';

  @override
  String get prevItemSignage => 'Signage';

  @override
  String get prevItemLighting => 'Emergency lighting works';

  @override
  String get prevItemAlarm => 'Alarm test';

  @override
  String get prevItemExtinguishers => 'Extinguishers within reach';

  @override
  String get prevItemElectrical => 'Electrical installations';

  @override
  String get prevDeclaredNone => 'None';

  @override
  String get prevYes => 'Yes';

  @override
  String get prevNo => 'No';

  @override
  String staffPending(int count) {
    return '$count waiting, sent when the network is back';
  }

  @override
  String get staffSendSms => 'Send by SMS';

  @override
  String get staffSmsOpened => 'The SMS app is open: press Send.';

  @override
  String get staffTrackingTitle => 'e-Himaya: mission under way';

  @override
  String get staffTrackingText =>
      'The vehicle\'s position goes to the operations room until the mission ends.';

  @override
  String get staffMissionChannel => 'Missions';

  @override
  String get staffWaitingBadge => 'Waiting';

  @override
  String get teamEnRoute => 'The team is on its way';

  @override
  String get teamOnScene => 'The team has arrived';

  @override
  String get teamNoticesSetting => 'Tell me when the team is coming';

  @override
  String get teamNoticesHint =>
      'A notification when the team leaves, then when it arrives.';

  @override
  String get staffKept => 'Kept on the phone: sent when the network is back.';

  @override
  String get beachesTitle => 'Beaches today';

  @override
  String get beachesHint => 'The colour of each beach and why (drowning risk)';

  @override
  String get beachesSimBanner =>
      '[SIM] Simulated marine weather: these colours are for a trial, not real. In an emergency call 198.';

  @override
  String get beachesWarnToggle => 'Warn me near a yellow or red beach';

  @override
  String get beachesWarnHint =>
      'Computed on this phone; your position is not sent.';

  @override
  String beachesDanger(String name, String level, String distance) {
    return 'You are $distance from $name: $level';
  }

  @override
  String get beachesEmpty => 'No beach data yet.';

  @override
  String get beachesNoPosition =>
      'Location is off: beaches are listed by name.';

  @override
  String get beachesMapLabel => 'Map of the beaches coloured by drowning risk';

  @override
  String get beachLevelRed => 'Red: high risk';

  @override
  String get beachLevelYellow => 'Yellow: caution';

  @override
  String get beachLevelGreen => 'Green: normal';

  @override
  String get beachLevelUnknown => 'Not computed';

  @override
  String beachScore(int score) {
    return 'Score $score/100';
  }

  @override
  String beachFactorWaves(String value) {
    return 'Waves $value m';
  }

  @override
  String beachFactorOnshore(String value) {
    return 'Wind from the sea $value km/h';
  }

  @override
  String beachFactorCurrent(String value) {
    return 'Current $value km/h';
  }

  @override
  String get beachFactorSeason => 'Bathing season or heat';

  @override
  String get beachFactorCrowd => 'Very crowded';

  @override
  String get beachFactorUnguarded => 'No lifeguards';

  @override
  String beachFactorDrownings(String value) {
    return 'Past drownings nearby ($value)';
  }

  @override
  String get beachDecisionNote =>
      'This colour helps you decide; always follow the lifeguards and the flags on the beach.';

  @override
  String get beachDays => 'Next days';

  @override
  String beachWaves(String value) {
    return 'Waves $value m';
  }

  @override
  String beachSeaTemp(String value) {
    return 'Sea $value °C';
  }

  @override
  String get beachCardTitle => 'Beach card';

  @override
  String get beachCardClassification => 'Classification';

  @override
  String get beachCardBlueFlag => 'Blue Flag';

  @override
  String get beachCardGuarded => 'Lifeguards';

  @override
  String get beachCardGuardHours => 'Lifeguard hours';

  @override
  String get beachCardSand => 'Sand';

  @override
  String get beachCardSlope => 'Slope';

  @override
  String get beachCardDepth => 'Depth';

  @override
  String get beachCardCurrents => 'Known currents';

  @override
  String get beachCardCrowd => 'Crowd';

  @override
  String get beachCardUsage => 'Use';

  @override
  String get beachCardPeakSeason => 'Peak season';

  @override
  String get beachCardWaterQuality => 'Water quality';

  @override
  String get beachYes => 'Yes';

  @override
  String get beachNo => 'No';

  @override
  String beachSource(String source) {
    return 'Source: $source';
  }

  @override
  String get beachPresenceToggle => 'Count me when I say I am at a beach';

  @override
  String get beachPresenceHint =>
      'Anonymous: a random code of the day, no account and no position. It helps the rescue teams plan.';

  @override
  String get beachPresenceButton => 'I am at this beach';

  @override
  String get beachPresenceSent => 'Thank you, you are counted for 30 minutes.';

  @override
  String nearestByRoad(int minutes) {
    return '$minutes min by road';
  }

  @override
  String nearestByRoadEstimate(int minutes) {
    return 'about $minutes min by road (estimate)';
  }

  @override
  String stepperIncrease(String label) {
    return 'Increase $label';
  }

  @override
  String stepperDecrease(String label) {
    return 'Decrease $label';
  }

  @override
  String get availabilityTitle => 'My availability calendar';

  @override
  String get availabilityDesc => 'When you can be called, and when not';

  @override
  String get availabilityIntro =>
      'The room reads this calendar. While it says unavailable, you are not suggested for call-outs.';

  @override
  String get availabilityNowAvailable => 'Available now by your calendar';

  @override
  String get availabilityNowUnavailable => 'Unavailable now by your calendar';

  @override
  String get availabilityNowNone => 'Nothing planned now';

  @override
  String get availabilityEmpty =>
      'No period yet. Add when you are available or away.';

  @override
  String get availabilityAdd => 'Add a period';

  @override
  String get availabilitySave => 'Save the calendar';

  @override
  String get availabilitySaved => 'Calendar saved';

  @override
  String get availabilityKindAvailable => 'Available';

  @override
  String get availabilityKindUnavailable => 'Unavailable';

  @override
  String get availabilityEveryDay => 'Every day';

  @override
  String get availabilityStartsOn => 'From';

  @override
  String get availabilityEndsOn => 'To';

  @override
  String get availabilityNoEnd => 'No end date';

  @override
  String get availabilityFromTime => 'From';

  @override
  String get availabilityToTime => 'To';

  @override
  String get availabilityOvernight => 'into the next day';

  @override
  String get availabilityRemove => 'Remove this period';

  @override
  String get availabilityMax => '20 periods at most';

  @override
  String get availabilityEmptyHours => 'The start and end hours must differ';

  @override
  String get availabilityOk => 'Add';

  @override
  String availabilityFromDate(String date) {
    return 'From $date';
  }

  @override
  String availabilityBetween(String from, String to) {
    return 'From $from to $to';
  }

  @override
  String get staffActivationTitle => 'Activate the phone';

  @override
  String get staffActivationHelp =>
      'Type your professional number and the activation code the room chief gave you. The code works once.';

  @override
  String get staffActivationMatricule => 'Professional number';

  @override
  String get staffActivationCode => 'Activation code';

  @override
  String get staffActivationSubmit => 'Activate';

  @override
  String get staffActivationRefused => 'Wrong professional number or code.';

  @override
  String get staffActivationExpired =>
      'The code has expired. Ask the room chief for a new one.';

  @override
  String get staffActivationLater => 'Too many tries. Try again later.';

  @override
  String get staffSignInAccount =>
      'Team leaders with an account of the institution:';

  @override
  String get staffAgentWaitShift =>
      'Your team leader will add you to their shift; its missions will show here to read.';

  @override
  String get staffCharterTitle => 'Agent\'s charter';

  @override
  String get staffCharterIntro =>
      'Before using the app, read this charter drawn from the civil protection law:';

  @override
  String get staffCharter1 =>
      'I record the mission\'s steps when they happen and nothing that did not.';

  @override
  String get staffCharter2 =>
      'I keep professional secrecy: no photos or victims\' data outside the app.';

  @override
  String get staffCharter3 =>
      'The phone is in my care: I report its loss to the room at once so it is disabled and erased.';

  @override
  String get staffCharter4 =>
      'I give my PIN to no one and never leave the phone unlocked.';

  @override
  String get staffCharter5 =>
      'The team\'s safety first: I ask for backup and report danger without delay.';

  @override
  String get staffCharterAccept => 'I have read the charter and commit to it';

  @override
  String get staffCharterSms => 'I agree to receive work text messages';

  @override
  String get staffCharterLocation =>
      'I agree to send the phone\'s location during missions';

  @override
  String get staffCharterSubmit => 'I accept';

  @override
  String get staffCrewAgents => 'Agents on the shift';

  @override
  String get staffReadOnly =>
      'Read only: only the team leader\'s phone records the steps.';

  @override
  String get staffFlowLeftUnit => 'Left the unit';

  @override
  String get staffFlowArrived => 'Arrived on scene';

  @override
  String get staffFlowLeftScene => 'Left the scene';

  @override
  String get staffFlowAtHospital => 'At the hospital';

  @override
  String get staffFlowAvailable => 'Free on the way back';

  @override
  String get staffFlowBackAtUnit => 'Back at the unit';

  @override
  String get staffFlowHoldHint => 'Press and hold to record';

  @override
  String staffFlowRecorded(String step, String time) {
    return '\"$step\" recorded at $time';
  }

  @override
  String staffFlowUndo(int seconds) {
    return 'Undo ($seconds)';
  }

  @override
  String get staffFlowSkip => 'Skip the step';

  @override
  String staffFlowSkipWhy(String step) {
    return 'Why skip \"$step\"?';
  }

  @override
  String get staffFlowNoIntervention => 'No intervention';

  @override
  String get staffFlowNoInterventionWhy =>
      'Why the mission ends without intervention';

  @override
  String get staffFlowNoInterventionConfirm =>
      'End the mission without intervention?';

  @override
  String get staffFlowNoInterventionYes => 'Yes, end it';

  @override
  String get staffReasonOther => 'Other reason';

  @override
  String get staffSkipNoTransport => 'No one to transport';

  @override
  String get staffSkipOtherTransport => 'Transported by other means';

  @override
  String get staffSkipRefused => 'Transport refused';

  @override
  String get staffSkipNotNeeded => 'Not needed';

  @override
  String get staffNoIntFalseAlarm => 'False alarm';

  @override
  String get staffNoIntPutOut => 'Put out before we arrived';

  @override
  String get staffNoIntOtherAgency => 'Handled by another service';

  @override
  String get staffNoIntNotFound => 'Place not found';

  @override
  String get staffNoIntCancelled => 'Cancelled by the room';

  @override
  String get staffNature => 'Nature of the intervention';

  @override
  String get staffNatureFire => 'Fire';

  @override
  String get staffNatureFlood => 'Flood';

  @override
  String get staffNatureTraffic => 'Traffic accident';

  @override
  String get staffNatureRescue => 'Rescue';

  @override
  String get staffNatureMedical => 'Medical';

  @override
  String get staffNatureDrowning => 'Drowning';

  @override
  String get staffNatureLandslide => 'Landslide';

  @override
  String get staffNatureChemical => 'Hazardous leak';

  @override
  String get staffNatureAnimal => 'Animal';

  @override
  String get staffNatureEarthquake => 'Earthquake';

  @override
  String get staffNatureOther => 'Other';

  @override
  String get staffPointFromRoom => 'Mission point from the room';

  @override
  String get staffPointIncident => 'Incident location';

  @override
  String get staffPointCopy => 'Copy coordinates';

  @override
  String get staffPointCopied => 'Coordinates copied';

  @override
  String get staffToll => 'Toll';

  @override
  String get staffTollDue => 'Casualties, material damage and description';

  @override
  String get staffTollDescription => 'Description of the incident';

  @override
  String get staffDamage => 'Material damage';

  @override
  String get staffDamageNone => 'None';

  @override
  String get staffDamageMinor => 'Minor';

  @override
  String get staffDamageModerate => 'Moderate';

  @override
  String get staffDamageMajor => 'Major';

  @override
  String get staffDamageTotal => 'Total';

  @override
  String staffSentAt(String time) {
    return 'Sent at $time';
  }

  @override
  String get staffInterventionReport => 'Intervention report';

  @override
  String get staffInterventionReportDue => 'Type it or dictate it';

  @override
  String get staffInterventionReportHelp =>
      'Dictate the report then correct the text, or type it. The recording is deleted after transcription.';

  @override
  String get staffVoiceSpeak => 'Dictate';

  @override
  String get staffVoiceListening => 'Transcribing…';

  @override
  String get staffVoiceDeleted =>
      'The voice is transcribed then deleted; only the corrected text is sent.';

  @override
  String get staffOpenMission => 'Open a mission from the field';

  @override
  String get staffOpenMissionSub =>
      'An incident met on the way; the room is told at once';

  @override
  String get staffOpenMissionHelp =>
      'Choose the nature and add a note. The phone\'s position is sent and the room is told at once.';

  @override
  String get staffOpenMissionNote => 'Note for the room';

  @override
  String get staffOpenMissionSend => 'Open and tell the room';

  @override
  String get staffOpenMissionLocating => 'Locating…';

  @override
  String get staffOpenMissionNoFix =>
      'No position. Move into the open and try again.';

  @override
  String get safetyAlertWhatsAppReply =>
      'I got your e-Himaya alert. I am following your position and will call you.';

  @override
  String get safetyAlertShareWhatsApp => 'Send the position on WhatsApp';

  @override
  String safetyAlertShareText(String name, String link, String coords) {
    return 'Distress alert from $name through e-Himaya.\nPosition: $link\nCoordinates: $coords';
  }

  @override
  String get safetyAlertCopyCoords => 'Copy the coordinates';

  @override
  String safetyAlertCoordsCopied(String coords) {
    return 'Coordinates $coords copied: paste them in a message or read them to 198.';
  }

  @override
  String get prealertPushTitle => 'Pre-alert from a camera of your institution';

  @override
  String get prealertPushBody =>
      'Confirm or cancel before it goes to the Civil Protection.';

  @override
  String get prealertTitle => 'Pre-alert';

  @override
  String get prealertFire => 'Fire';

  @override
  String get prealertSmoke => 'Smoke';

  @override
  String prealertCountdown(int seconds) {
    return 'Sent to the Civil Protection room in $seconds s';
  }

  @override
  String get prealertConfirm => 'Confirm the report (SOS)';

  @override
  String get prealertFalseAlarm => 'False alarm or unconfirmed';

  @override
  String get prealertHint =>
      'The alarm rings until you answer. Without an answer from the safety officer then the owner, the room is told automatically. A cancellation is recorded with its reason.';

  @override
  String get prealertWhyFalse => 'Why is it a false alarm or unconfirmed?';

  @override
  String get prealertReasonTest => 'Test or maintenance';

  @override
  String get prealertReasonCooking => 'Cooking or barbecue';

  @override
  String get prealertReasonDrill => 'Evacuation drill';

  @override
  String get prealertReasonCamera => 'Camera error';

  @override
  String get prealertReasonOther => 'Another reason checked on site';

  @override
  String get prealertCancelled => 'Cancelled: false alarm or unconfirmed';

  @override
  String get prealertConfirmed => 'Confirmed, the room was told';

  @override
  String get prealertEscalated =>
      'Nobody answered in both delays: the room was told';

  @override
  String get prealertPending => 'Waiting for your answer';

  @override
  String get prealertGone => 'This pre-alert is no longer available.';

  @override
  String get prealertRecent => 'Camera pre-alerts';

  @override
  String get prealertSimulated =>
      '[SIM] Test pre-alert from a simulated camera';

  @override
  String get sosEmailSubject => 'e-Himaya: distress message';

  @override
  String safetySentEmail(int count) {
    return 'E-mail ready for $count address(es): press Send in the mail app.';
  }

  @override
  String safetySendBySms(int count) {
    return 'Send by SMS to $count number(s)';
  }

  @override
  String safetySendByEmail(int count) {
    return 'Send by e-mail to $count address(es)';
  }

  @override
  String get safetyChannelsTitle => 'Message channels and their order';

  @override
  String get safetyChannelsHint =>
      'The in-app alert goes first. Then the first channel that is on and has recipients opens, the others appear as buttons in the same order.';

  @override
  String get safetyChannelAppHint =>
      'To linked contacts, rings through silent mode. Always first.';

  @override
  String get safetyChannelSms => 'SMS';

  @override
  String get safetyChannelEmail => 'E-mail';

  @override
  String get actionMoveUp => 'Move up';

  @override
  String get actionMoveDown => 'Move down';

  @override
  String get safetyContactEmail => 'E-mail (optional)';

  @override
  String get safetyContactEmailInvalid => 'Not a valid e-mail address';

  @override
  String get nearestMapTitle => 'On the map';

  @override
  String nearestMapHint(int count) {
    return '$count places from the copy kept on the phone, works offline';
  }

  @override
  String get staffLive => 'Live to the room';

  @override
  String get staffLiveSub => 'The room sees the scene as you do';

  @override
  String get staffLiveHint =>
      'The room sees it on the video wall and the incident page';

  @override
  String get staffLiveEnded =>
      'Stream over. The recording is kept with the incident.';

  @override
  String get staffLiveAgain => 'Stream again';

  @override
  String get staffLiveBack => 'Back to the mission';

  @override
  String get staffNews => 'Live news from the field';

  @override
  String get staffNewsSub => 'The room sees what you see, without a mission';

  @override
  String get staffNewsHint =>
      'The room sees it on the video wall as news from the field';

  @override
  String get staffNewsEnded => 'Stream over. The room keeps the recording.';

  @override
  String get staffNewsBack => 'Back to home';

  @override
  String get calloutBySms =>
      'No internet: your answer is ready in a signed SMS. Press Send in the messaging app.';

  @override
  String get channelPrealert => 'Fire alerts from your institution\'s cameras';

  @override
  String get channelPrealertDesc =>
      'Ring like an alarm even on silent or Do Not Disturb, full screen.';

  @override
  String get prealertReasonUnconfirmed =>
      'Unconfirmed: no fire or smoke on site';

  @override
  String get prealertRoom =>
      'Device followed by the Civil Protection: the room was told directly';

  @override
  String get prealertMedia => 'Captured picture';

  @override
  String get prealertNoMedia => 'No picture for this alert';

  @override
  String prealertStageOfficer(int seconds) {
    return 'Safety officer\'s turn: $seconds s, then the owner is alerted';
  }

  @override
  String prealertStageOwner(int seconds) {
    return 'Owner\'s turn: $seconds s, then the room is told automatically';
  }

  @override
  String get prealertMute => 'Silence the alarm';

  @override
  String get staffStageMessage => 'Field update';

  @override
  String get staffStageMessageSub =>
      'Say what you see at this step: transcribed, tidied, then checked before sending';

  @override
  String staffStageNow(String stage) {
    return 'Current step: $stage';
  }

  @override
  String get staffStageSpeak => 'Record a voice message';

  @override
  String get staffStageHeard => 'What was heard';

  @override
  String get staffStageByModel =>
      'Tidied automatically (spelling, terms, punctuation) without changing any fact. Check it, then send.';

  @override
  String get staffStageByRules =>
      'Cleaned by simple rules (the correction model is unavailable). Check it, then send.';

  @override
  String get staffStageText => 'Message text';

  @override
  String get staffStageSend => 'Send to the room';

  @override
  String get staffStageSentList => 'Messages sent on this mission';

  @override
  String get staffStageSpoken => 'Spoken, corrected';

  @override
  String get staffCallCard => 'Call-taking card';

  @override
  String get staffCallCardHelp =>
      'What the caller answered the room. Complete from the scene what stayed “doesn\'t know” or correct what proves wrong; the room sees it at once, and the band never goes down.';

  @override
  String staffCardBand(String band) {
    return 'Band: $band';
  }

  @override
  String staffCardFieldBand(String band) {
    return 'After the team: $band';
  }

  @override
  String get staffCardBandCritical => 'Critical';

  @override
  String get staffCardBandHigh => 'High';

  @override
  String get staffCardBandNormal => 'Normal';

  @override
  String get staffCardBandLow => 'Low';

  @override
  String get staffCardYes => 'Yes';

  @override
  String get staffCardNo => 'No';

  @override
  String get staffCardUnknown => 'Doesn\'t know';

  @override
  String get staffCardKey => 'Decisive';

  @override
  String staffCardCaller(String answer) {
    return 'Caller: $answer';
  }

  @override
  String get staffCardCallerNone => 'Not asked to the caller';

  @override
  String get staffCardRead => 'Instructions read to the caller';

  @override
  String get staffMissionSheet => 'Mission sheet (PDF)';

  @override
  String get staffMissionSheetHelp =>
      'To print or keep on the phone; opens without network';

  @override
  String get staffMissionSheetSaved =>
      'No network: the copy saved on the phone was opened';

  @override
  String get staffMissionSheetNoViewer =>
      'Mission sheet saved, but no app on the phone opens PDF files';

  @override
  String get staffMissionSheetFailed =>
      'Could not download the mission sheet, and no copy is saved yet';

  @override
  String get awCatGas => 'Gas store';

  @override
  String get awCatChem => 'Hazardous materials';

  @override
  String get awCatFuel => 'Fuel tank';

  @override
  String get awCatBatt => 'Batteries and power';

  @override
  String get awCatColl => 'Unsafe building';

  @override
  String get awCatAcc => 'Hard to reach';

  @override
  String get awCatDog => 'Dangerous animal';

  @override
  String get awCatOcc => 'Many people';

  @override
  String get awCatMob => 'Needs help to evacuate';

  @override
  String get awCatOxy => 'Home oxygen';

  @override
  String get awCatDeaf => 'Cannot hear the alarm';

  @override
  String get awTitle => 'Address warnings';

  @override
  String get awNone => 'No warning at this address';

  @override
  String awCardTitle(int n) {
    return 'Address warnings: $n';
  }

  @override
  String get lifeTitle => 'Life of the report';

  @override
  String get lifeReadOnly => 'Closed · read only';

  @override
  String get lifeReceived => 'Received';

  @override
  String get lifeDispatched => 'Means sent';

  @override
  String get lifeEnRoute => 'En route';

  @override
  String get lifeOnScene => 'On scene';

  @override
  String get lifeControlled => 'Under control';

  @override
  String get lifeClosed => 'Closed';

  @override
  String get lifeStateDone => 'done';

  @override
  String get lifeStateCurrent => 'awaited';

  @override
  String get lifeStateLate => 'late';

  @override
  String get lifeStateSkipped => 'skipped';

  @override
  String get lifeStateFailed => 'failed';

  @override
  String get lifeStateTodo => 'to come';

  @override
  String lifeWaiting(int minutes) {
    return '$minutes min';
  }

  @override
  String get awAllRead => 'Read by the team';

  @override
  String get awProposeHint =>
      'Saw a danger here? Propose a mark; the room approves it';

  @override
  String get awAcked => 'Recorded: the warnings were read';

  @override
  String get awFailed => 'Could not reach the server, try again';

  @override
  String get awAck => 'I read the warnings';

  @override
  String get awPropose => 'Propose a mark';

  @override
  String get awNote =>
      'A mark shows when the incident is inside its circle. Personal marks are given by their owners, without names.';

  @override
  String awCriticalWith(String kind) {
    return 'Critical with $kind';
  }

  @override
  String awDistance(int m) {
    return '$m m away';
  }

  @override
  String get awOffHours => 'Outside its hours';

  @override
  String get awConsent => 'With its owner\'s consent';

  @override
  String awReadAt(String time) {
    return 'Read at $time';
  }

  @override
  String get awProposed => 'Sent; the room will approve it';

  @override
  String get awProposeText => 'What did you see?';

  @override
  String get awProposeSend => 'Send the proposal';

  @override
  String get awConsentTitle => 'Tell rescuers about my home';

  @override
  String get awConsentCard => 'If someone at home needs help to evacuate';

  @override
  String get awConsentRegistered =>
      'This needs a registered account, so the room knows whom to call.';

  @override
  String get awConsentSaved => 'Your consent was saved';

  @override
  String get awConsentIntro =>
      'If an incident happens near your home, the operations room and the team see that someone at this address needs help, without your name. Choose what applies.';

  @override
  String get awConsentNote => 'What helps the team (optional)';

  @override
  String get awConsentAddress => 'The address as the team finds it';

  @override
  String get awConsentLocate => 'Set the home from my location now';

  @override
  String get awConsentLocated => 'Location set (tap to update)';

  @override
  String get awConsentPrivacy =>
      'Your name and phone are not shown. If the room needs them for an incident, it is recorded with the reason and you see it here. Renewed each year; withdraw any time.';

  @override
  String get awConsentReveals => 'When the room read your name';

  @override
  String get awConsentWithdraw => 'Withdraw all my consent';

  @override
  String get awViewedPushTitle => 'Rescue teams viewed your name';

  @override
  String get awViewedPushBody =>
      'Because of an incident near your address. Open e-Himaya to see why.';

  @override
  String get awDispute => 'I know of no incident at my home';

  @override
  String get awDisputed =>
      'Your objection was sent to the central room, which will review it.';

  @override
  String get inspOpen => 'Inspector\'s space';

  @override
  String get inspOpenHelp =>
      'Periodic inspections: sign in with the code you received.';

  @override
  String get inspTitle => 'Periodic inspections';

  @override
  String get inspEntryIntro =>
      'Type your number and the code you received by SMS or email once the general inspectorate has activated your account.';

  @override
  String get inspWiped =>
      'This phone was signed out of the inspector\'s space and its reports erased (account closed or phone reported lost).';

  @override
  String inspRegistered(String destination) {
    return 'Request sent. Once the general inspectorate accepts it, your code will be sent to $destination.';
  }

  @override
  String get inspMatricule => 'Staff number';

  @override
  String get inspCode => 'Activation code';

  @override
  String get inspCodeHelp =>
      'Valid for a limited time; ask for a new one if it expired.';

  @override
  String get inspActivate => 'Activate this phone';

  @override
  String get inspNoAccount => 'No account yet? Ask for one';

  @override
  String get inspHaveCode => 'I already have a code';

  @override
  String get inspRegisterTitle => 'Ask for an account';

  @override
  String get inspInternal => 'Civil protection';

  @override
  String get inspExternal => 'External';

  @override
  String get inspName => 'Full name';

  @override
  String get inspOrganisation => 'Organisation';

  @override
  String get inspVia => 'Send my code by';

  @override
  String get inspViaSms => 'SMS';

  @override
  String get inspViaEmail => 'Email';

  @override
  String get inspPhone => 'Phone';

  @override
  String get inspEmail => 'Email';

  @override
  String get inspRegister => 'Send the request';

  @override
  String get inspMissionsTitle => 'My missions';

  @override
  String get inspSignOut => 'Leave the inspector\'s space';

  @override
  String inspAccountUntil(String date) {
    return 'Account until $date';
  }

  @override
  String get inspNoMissions =>
      'Your inspections basket is empty: no inspection without a mission order. Your past inspections are in «My inspections».';

  @override
  String get inspKindPeriodic => 'Periodic';

  @override
  String get inspKindSurprise => 'Surprise';

  @override
  String get inspRoomCentral => 'Central operations room';

  @override
  String get inspRoomRegional => 'Regional operations room';

  @override
  String get inspUnitRegionalDirectorate => 'Regional directorate';

  @override
  String get inspUnitBrigade => 'Brigade';

  @override
  String get inspUnitCentre => 'Centre';

  @override
  String get inspUnitAdvancedCentre => 'Advanced centre';

  @override
  String get inspUnitGuardPost => 'Guard post';

  @override
  String get inspUnitBeach => 'Beach';

  @override
  String get inspUnitOther => 'Other unit';

  @override
  String get inspStateNew => 'To inspect';

  @override
  String inspStateProgress(int answered, int total) {
    return '$answered/$total';
  }

  @override
  String get inspStateQueued => 'Waiting to send';

  @override
  String get inspStateSent => 'Sent';

  @override
  String get inspArrive => 'I have arrived';

  @override
  String get inspLeave => 'I have left';

  @override
  String inspArrivedAt(String time) {
    return 'Arrived $time';
  }

  @override
  String inspLeftAt(String time) {
    return 'Left $time';
  }

  @override
  String get inspMarkedOffline => 'recorded offline';

  @override
  String inspMarksWaiting(int count) {
    return 'Arrivals and departures waiting: $count';
  }

  @override
  String get inspHistory => 'My inspections';

  @override
  String get inspHistoryEmpty => 'You have made no inspection yet.';

  @override
  String get inspHistoryProgress => 'In progress';

  @override
  String inspHistoryLine(String ref, String day) {
    return '$ref · $day';
  }

  @override
  String inspHistoryScore(String verdict, int score, String receipt) {
    return '$verdict · $score% · receipt $receipt';
  }

  @override
  String get inspOffline => 'No network';

  @override
  String inspWaiting(int count) {
    return 'Reports waiting: $count';
  }

  @override
  String get inspRetry => 'Send now';

  @override
  String inspAnswered(int answered, int total) {
    return '$answered of $total items answered';
  }

  @override
  String get inspAnswerOk => 'Compliant';

  @override
  String get inspAnswerNote => 'Remark';

  @override
  String get inspAnswerKo => 'Not compliant';

  @override
  String get inspPresenceTitle => 'Presence';

  @override
  String get inspPresent => 'Present';

  @override
  String get inspExpected => 'Expected';

  @override
  String get inspExitTitle => 'Exit drill';

  @override
  String get inspExitSeconds => 'Seconds to the exit';

  @override
  String get inspExitStart => 'Start';

  @override
  String inspExitStop(int seconds) {
    return 'Stop ($seconds s)';
  }

  @override
  String get inspToSign => 'Recommendations and signatures';

  @override
  String get inspSeeReport => 'See the report';

  @override
  String inspReceipt(String receipt, String verdict, String score) {
    return 'Received: $receipt. Verdict $verdict, $score%.';
  }

  @override
  String get inspQueuedNote =>
      'Signed and sealed on the phone; it will be sent as soon as the network is back.';

  @override
  String get inspSignTitle => 'Close the report';

  @override
  String get inspSummary => 'Summary';

  @override
  String get inspSummaryHint => 'What the inspection found, in a few lines';

  @override
  String get inspRecommendations => 'Recommendations';

  @override
  String get inspRecDetailed => 'On an item';

  @override
  String get inspRecGeneral => 'General';

  @override
  String get inspRemove => 'Remove';

  @override
  String get inspAddRec => 'Add a recommendation';

  @override
  String get inspRecItem => 'Item';

  @override
  String get inspRecText => 'Recommendation';

  @override
  String get inspRecSave => 'Add';

  @override
  String get inspPriorityHigh => 'High';

  @override
  String get inspPriorityMedium => 'Medium';

  @override
  String get inspPriorityLow => 'Low';

  @override
  String get inspHeadTitle => 'Head of the place';

  @override
  String get inspHeadName => 'Name of the head of the place';

  @override
  String get inspSignInspector => 'Inspector\'s signature';

  @override
  String get inspSignHead => 'Signature of the head of the place';

  @override
  String get inspSignSend => 'Sign and send';

  @override
  String get inspSignNeeds =>
      'Needs the head\'s name, both signatures and a priority on every detailed recommendation.';

  @override
  String get inspErrActivationRefused => 'Wrong number or code.';

  @override
  String get inspErrActivationExpired =>
      'This code expired; ask the general inspectorate for a new one.';

  @override
  String get inspErrAlreadyRegistered =>
      'A request already exists for this number.';

  @override
  String get inspErrNotToday => 'This mission is not for today yet.';

  @override
  String get inspErrCancelled => 'This mission was cancelled.';

  @override
  String get inspErrSealed => 'This report is already sealed.';

  @override
  String get inspErrDeleted => 'This report was deleted by the administration.';

  @override
  String get inspErrPriority =>
      'Give a priority to every detailed recommendation.';

  @override
  String get inspErrRateLimited => 'Too many attempts; try again later.';

  @override
  String inspErrGeneric(String code) {
    return 'The server refused ($code).';
  }

  @override
  String get parTitle => 'Danger-zone roll call';

  @override
  String get parEnterHint =>
      'Before going into the danger zone, start the timer: the room sees your team and you confirm it is complete at every check.';

  @override
  String get parEnterHot => 'We enter the hot zone';

  @override
  String get parEnterWarm => 'We enter the warm zone';

  @override
  String get parClosed => 'Check ended and archived with the intervention';

  @override
  String get parPaused => 'Check paused by the commander or the room';

  @override
  String parLeft(String time) {
    return '$time to the next check';
  }

  @override
  String get parUntilCheck => 'to the next check';

  @override
  String parZoneHot(int min) {
    return 'Hot zone · every $min min';
  }

  @override
  String parZoneWarm(int min) {
    return 'Warm zone · every $min min';
  }

  @override
  String parLastConfirmed(String time) {
    return 'Last confirmed $time';
  }

  @override
  String parSetTime(String time) {
    return 'Set time $time';
  }

  @override
  String parOutAt(String time) {
    return 'Out of the zone at $time';
  }

  @override
  String parCrew(int n) {
    return 'Crew in the zone ($n)';
  }

  @override
  String get parLeader => 'Team leader';

  @override
  String get parAway => 'Out for a while';

  @override
  String get parBack => 'Back';

  @override
  String parAwayNow(String why) {
    return 'Out: $why';
  }

  @override
  String parAwayTitle(String name) {
    return 'Why is $name out?';
  }

  @override
  String get parAwayNote =>
      'Not counted at the checks until back; the room sees it.';

  @override
  String get parAwayAir => 'Air refill';

  @override
  String get parAwayWater => 'Water or fuel';

  @override
  String get parAwayCare => 'Care';

  @override
  String get parAwayRest => 'Rest';

  @override
  String get parAwayOther => 'Other task';

  @override
  String get parAllHere => 'All here now';

  @override
  String get parSitrep => 'Word from the scene';

  @override
  String get parMissing => 'Missing resource';

  @override
  String get parWeAreOut => 'We are out';

  @override
  String parMissingLine(String resource, String name) {
    return 'Missing: $resource · with $name';
  }

  @override
  String get parMissingWhat => 'What is missing?';

  @override
  String get parMissingWho => 'Who had it?';

  @override
  String get parMissingPlace => 'Last known place (optional)';

  @override
  String get parAddResource => 'Add a resource or equipment';

  @override
  String get parMissingSend => 'Report the missing resource';

  @override
  String get parSitrepTitle => 'Is the incident under control?';

  @override
  String get parSituationControlled => 'Under control';

  @override
  String get parSituationProgress => 'Being brought under control';

  @override
  String get parSituationNot => 'Not under control';

  @override
  String get parReinforcement => 'Ask for reinforcement';

  @override
  String get parSpeak => 'Speak: turned into text';

  @override
  String get parSitrepText => 'Message (typed)';

  @override
  String get parSitrepCorrect => 'The text heard: correct it before sending';

  @override
  String get parSitrepSend => 'Send to the commander and the room';

  @override
  String parLastWord(String situation) {
    return 'Last word sent: $situation';
  }

  @override
  String parExitTitle(int out, int all) {
    return 'Headcount at the exit: $out of $all';
  }

  @override
  String get parExitHint =>
      'Tick every member out of the zone: the timer stops only when everyone is out.';

  @override
  String get parExitSend => 'Everyone is out';

  @override
  String get parHeadcountIncomplete => 'A member is still inside';

  @override
  String get parNote =>
      'The check is filed with the intervention when it ends.';

  @override
  String get parFailed => 'Not sent: check the network and try again';

  @override
  String get staffRepositionTitle => 'Repositioning order';

  @override
  String staffRepositionReinforce(String from, String to) {
    return 'As reinforcement: from $from to $to';
  }

  @override
  String staffRepositionReturn(String from, String to) {
    return 'Back to the unit: from $from to $to';
  }

  @override
  String staffRepositionBy(String name, String time) {
    return 'From $name at $time';
  }

  @override
  String get staffRepositionSeen => 'Seen';

  @override
  String get staffRepositionDeparted => 'Left';

  @override
  String get staffRepositionArrived => 'Arrived';

  @override
  String staffRepositionStepDone(String step, String time) {
    return '$step at $time';
  }

  @override
  String get staffRepositionClosed => 'Order cancelled';

  @override
  String get staffRepositionLeaderOnly => 'The team leader confirms the steps.';

  @override
  String get ewTitle => 'Early-warning cameras';

  @override
  String get ewOpenSub =>
      'A thermal camera alerts you, then the Civil Protection: trial and activation';

  @override
  String get ewIntro =>
      'The thermal camera detects smoke, heat and fire. It alerts the safety officer, then the owner, then the Civil Protection automatically without an answer. The first camera has a free trial; after it a written request and an activation code are needed.';

  @override
  String get ewAdd => 'Add a camera';

  @override
  String get ewSerial => 'Serial number (on the device plate)';

  @override
  String get ewLabel => 'Camera name (e.g. warehouse)';

  @override
  String get ewAdded => 'Camera added';

  @override
  String get ewBridgeOnce =>
      'This is the bridge\'s file, shown once. Send it to the technician: they fill in the camera\'s local address and password, then put it in C:\\ProgramData\\ehimaya-bridge\\bridge.json on a Windows PC (or /etc/ehimaya-bridge/bridge.json on Linux). If the bridge already runs, they add only this camera\'s entry to the cameras list and restart the service.';

  @override
  String get ewCopy => 'Copy';

  @override
  String get ewCopied => 'Copied';

  @override
  String get ewRedeem => 'Enter a code';

  @override
  String get ewCodeField => 'Code received by e-mail';

  @override
  String get ewRequest => 'Written activation request';

  @override
  String get ewRequestHelp =>
      'Give the official letter\'s reference and date, then one line per group of devices: their serial numbers and the duration. After approval and payment, one code per line arrives by e-mail.';

  @override
  String get ewReference => 'Letter reference';

  @override
  String get ewLetterDate => 'Letter date';

  @override
  String get ewLineSerials => 'Serial numbers';

  @override
  String get ewLineSerialsHint => 'Separated by a comma or a space';

  @override
  String get ewMonths => 'Duration (months)';

  @override
  String get ewAddLine => 'Another line, another duration';

  @override
  String get ewSend => 'Send the request';

  @override
  String get ewRequestSent => 'Request sent. You will be told of the decision.';

  @override
  String get ewWithdraw => 'Withdraw';

  @override
  String get ewCameras => 'Cameras';

  @override
  String get ewNoCamera => 'No camera yet.';

  @override
  String get ewLicenses => 'Activation codes';

  @override
  String get ewRequests => 'Written requests';

  @override
  String get ewTrialOver =>
      'The trial is over. Send a written request to activate the cameras.';

  @override
  String get ewStateActive => 'Active';

  @override
  String get ewStateTrial => 'Trial';

  @override
  String get ewStateInactive => 'Not activated';

  @override
  String get ewStateCp => 'Civil Protection device';

  @override
  String get ewInactiveNote => 'Keeps what it sees, alerts no one';

  @override
  String get ewNeverConnected => 'Bridge never connected';

  @override
  String get ewLicenseActive => 'Running';

  @override
  String get ewLicenseIssued => 'To enter';

  @override
  String get ewLicenseRevoked => 'Revoked';

  @override
  String get ewLicenseLapsed => 'Code expired';

  @override
  String get ewLicenseEnded => 'Ended';

  @override
  String get ewRequestPending => 'Under review';

  @override
  String get ewRequestApproved => 'Approved';

  @override
  String get ewRequestRejected => 'Rejected';

  @override
  String get ewRequestWithdrawn => 'Withdrawn';

  @override
  String get errorCameraNotLicensed =>
      'This camera is not covered by an activation. Send a request or enter a code.';

  @override
  String get errorSerialInUse => 'This serial number is already registered.';

  @override
  String get errorCodeNotFound => 'Wrong code.';

  @override
  String get errorCodeUsed => 'This code was already used.';

  @override
  String get errorDuplicateSerial => 'A serial number appears twice.';

  @override
  String get errorLetterInFuture => 'The letter is dated in the future.';

  @override
  String ewTrialAvailable(int months) {
    return 'After the bridge is paid, the first camera added works free for $months months.';
  }

  @override
  String ewTrialRunning(int days, String date) {
    return 'Trial: $days day(s) left (until $date).';
  }

  @override
  String ewUntil(String date) {
    return 'Active until $date';
  }

  @override
  String ewLastSeen(String date) {
    return 'Last seen $date';
  }

  @override
  String ewCodeUntil(String date) {
    return 'Enter it before $date';
  }

  @override
  String ewLine(int devices, int months) {
    return '$devices device(s), $months month(s)';
  }

  @override
  String ewRedeemed(int devices, int months) {
    return '$devices device(s) activated for $months month(s).';
  }

  @override
  String ewLetter(String reference, String date) {
    return 'Letter $reference of $date';
  }

  @override
  String get prealertReportedTitle => 'Civil Protection told';

  @override
  String get prealertReportedBody =>
      'No answer in time: the Civil Protection was told automatically. Follow the outcome in the app.';

  @override
  String get ewPushTitle => 'Early-warning cameras';

  @override
  String get ewPushBody =>
      'An update on your cameras\' activation. Open the app.';

  @override
  String get ewOrder => 'Order and pay online';

  @override
  String get ewOrderHelp =>
      'Choose the number of devices and the duration of each line. Serial numbers are optional: a device not named takes any free place. After payment, the activation codes arrive at the institution\'s address.';

  @override
  String get ewPriceList => 'Prices';

  @override
  String ewPriceTier(int devices, String price) {
    String _temp0 = intl.Intl.pluralLogic(
      devices,
      locale: localeName,
      other: '$devices devices, one year: $price',
      one: '1 device, one year: $price',
    );
    return '$_temp0';
  }

  @override
  String ewPriceExtra(String price) {
    return 'Each extra device, one year: $price';
  }

  @override
  String get ewPriceProRata => 'A shorter period is paid pro rata.';

  @override
  String get ewTrialOnce =>
      'The free trial is once per institution and per device: deleting the app or a new account does not renew it.';

  @override
  String get ewDevices => 'Number of devices';

  @override
  String get ewSerialsOptional => 'Serial numbers (optional)';

  @override
  String ewTotal(String amount) {
    return 'Total: $amount';
  }

  @override
  String ewPay(String amount) {
    return 'Pay $amount';
  }

  @override
  String get ewPayOpened =>
      'The payment page is open. When you come back the state updates; the codes arrive by e-mail once the payment is confirmed.';

  @override
  String get ewPayCannotOpen =>
      'The payment page could not be opened. Try again from the request.';

  @override
  String ewOnlineRequest(String amount) {
    return 'Online form · $amount';
  }

  @override
  String get ewRequestAwaitingPayment => 'Awaiting payment';

  @override
  String get ewRequestCancelled => 'Cancelled';

  @override
  String get ewPaymentFailed => 'Payment not completed: try again.';

  @override
  String get ewPayAgain => 'Pay';

  @override
  String get ewCancel => 'Cancel the request';

  @override
  String get ewTnd => 'TND';

  @override
  String get errorCameraTrialUsed =>
      'This device already had its trial. Send a request or enter a code.';

  @override
  String get errorCountBelowSerials =>
      'The number of devices is below the serial numbers listed.';

  @override
  String get errorOnlinePaymentOff =>
      'Online payment is not available: send a written request.';

  @override
  String get errorOrgWithoutEmail =>
      'Add an e-mail address to the institution to receive the codes.';

  @override
  String get errorPaymentProviderRefused =>
      'The payment provider refused the request. Try again later.';

  @override
  String ewTrialNeedsBridge(String price, int months) {
    return 'First buy the bridge ($price, once): your first thermal camera then works free for $months months.';
  }

  @override
  String ewBridgeLine(String price) {
    return 'Bridge (once, with the first purchase): $price';
  }

  @override
  String ewBridgeFree(int months) {
    return 'After the bridge is paid, your first thermal camera works free for $months months; then the price list applies.';
  }

  @override
  String ewAcceptTerms(int months) {
    return 'I have read and accept the purchase terms: the bridge is paid once with the first purchase, the first thermal camera is free for $months months after it is paid, then the price list applies. I know the bridge and the cameras are inside my institution and its responsibility, that their outages are reported to me alone, and that the Civil Protection is a partner of the warning, not an insurer.';
  }

  @override
  String get ewRequestBridge =>
      'This request includes the bridge (first purchase), paid with it.';

  @override
  String get ewRemoveLine => 'Remove this line';

  @override
  String get ewBridgeIncluded => 'Bridge included';

  @override
  String get errorBridgeNotPaid =>
      'The bridge is not paid yet: the first camera\'s free months start once it is paid.';

  @override
  String get errorTermsNotAccepted => 'Accept the purchase terms first.';

  @override
  String get errorLinesRequired => 'Add at least one line.';

  @override
  String get ewBridgeSilent =>
      'The bridge is offline: the camera does not warn. The bridge is inside your institution and its responsibility; check the computer, the power and the internet. The Civil Protection is not told.';

  @override
  String get ewBridgeStopped =>
      'The bridge was stopped (computer shut down or service stopped): the camera does not warn. The bridge is your institution\'s responsibility; the Civil Protection is not told.';

  @override
  String get ewBridgeOfflinePill => 'Bridge offline';

  @override
  String get staffKitTitle => 'Contents and expiry';

  @override
  String get staffKitComplete => 'complete';

  @override
  String get staffKitShort => 'short';

  @override
  String get staffKitEssentialShort => 'essential short';

  @override
  String get staffKitItemOk => 'OK';

  @override
  String get staffKitItemExpiring => 'Expiring';

  @override
  String get staffKitItemShort => 'Below minimum';

  @override
  String get staffKitCheckAsk =>
      'Does the vehicle\'s kit match what is recorded?';

  @override
  String get staffKitAsShown => 'As shown';

  @override
  String get staffKitDifferent => 'Different';

  @override
  String get staffKitNote => 'What did you find?';

  @override
  String get staffKitChecked => 'Kit confirmed at the start of the shift';

  @override
  String get staffKitCheckedDifferent => 'A difference in the kit was reported';

  @override
  String get staffKitFailed => 'Not saved: check the network and try again';

  @override
  String get staffKitNoStandard => 'No standard kit for this vehicle\'s type.';

  @override
  String get staffKitCorrect => 'Correct';

  @override
  String get staffKitRemove => 'Delete';

  @override
  String get staffKitReason => 'Reason (at least 5 characters)';

  @override
  String get staffKitQty => 'Quantity';

  @override
  String get staffKitAdd => 'Record a lot';

  @override
  String get staffKitBatch => 'Batch number';

  @override
  String get staffKitExpires => 'Expiry date';

  @override
  String get staffKitSave => 'Save';

  @override
  String get staffKitCancel => 'Cancel';

  @override
  String get staffKitExpired => 'expired';

  @override
  String staffKitInDays(int n) {
    return 'in $n d';
  }

  @override
  String staffKitHave(int qty, int min, int full, String unit) {
    return '$qty $unit on board · minimum $min · full $full';
  }

  @override
  String get staffKitUsedTitle => 'Other items used from the vehicle\'s kit';

  @override
  String get staffOdoTitle => 'Vehicle odometer';

  @override
  String get staffOdoStart => 'Odometer before the mission (km)';

  @override
  String get staffOdoEnd => 'Odometer after the mission (km)';

  @override
  String get staffOdoMissing =>
      'The distance is computed once both readings are in';

  @override
  String get staffOdoOrder => 'The reading after is below the reading before';

  @override
  String staffOdoDistance(int n) {
    return 'Distance travelled: $n km';
  }

  @override
  String get staffHoursTitle => 'Engine or pump hour meter';

  @override
  String get staffHoursStart => 'Meter before the mission (h)';

  @override
  String get staffHoursEnd => 'Meter after the mission (h)';

  @override
  String get staffHoursMissing =>
      'The hours are counted once both readings are in';

  @override
  String get staffHoursOrder => 'The reading after is below the reading before';

  @override
  String staffHoursWorked(String n) {
    return 'Hours worked: $n h';
  }

  @override
  String get staffRosterTitle => 'My shifts';

  @override
  String get staffRosterSub => 'Swaps, open shifts and check-in';

  @override
  String get staffRosterNotInRegister =>
      'Your account is not linked to the staff register; ask the room.';

  @override
  String get staffRosterDuties => 'My next duties';

  @override
  String get staffRosterNoDuty => 'No duty ahead.';

  @override
  String get staffRosterAsk => 'Ask for a swap';

  @override
  String get staffRosterIncoming => 'Asked of you';

  @override
  String get staffRosterMine => 'My requests';

  @override
  String get staffRosterOpen => 'Open shifts';

  @override
  String get staffRosterNoOpen => 'No open shift.';

  @override
  String get staffRosterAccept => 'Accept';

  @override
  String get staffRosterDecline => 'Decline';

  @override
  String get staffRosterCancel => 'Cancel the request';

  @override
  String get staffRosterSignup => 'Sign up';

  @override
  String get staffRosterWithdraw => 'Withdraw';

  @override
  String get staffRosterSigned => 'Signed up';

  @override
  String get staffRosterAnyAgent => 'Any eligible agent';

  @override
  String get staffRosterPickAgent => 'Who takes the duty?';

  @override
  String get staffRosterReason => 'Reason (optional)';

  @override
  String get staffRosterSend => 'Send the request';

  @override
  String get staffRosterFailed => 'Could not send. Try again.';

  @override
  String get staffRosterRule =>
      'The roster changes only when the head of the room approves.';

  @override
  String staffRosterFrom(String name) {
    return 'From $name';
  }

  @override
  String staffRosterTo(String name) {
    return 'To $name';
  }

  @override
  String get staffRosterStAsked => 'waiting for the agent';

  @override
  String get staffRosterStAccepted => 'waiting for approval';

  @override
  String get staffRosterStApproved => 'approved';

  @override
  String get staffRosterStRefused => 'refused';

  @override
  String get staffRosterStDeclined => 'declined';

  @override
  String get staffRosterStCancelled => 'cancelled';

  @override
  String get staffRosterStExpired => 'expired';

  @override
  String get staffRosterStOpen => 'open';

  @override
  String get staffRosterStFilled => 'filled';

  @override
  String get staffRosterStWithdrawn => 'withdrawn';

  @override
  String get staffRosterWhySpeciality => 'missing speciality';

  @override
  String get staffRosterWhyCertificate => 'certificate expired';

  @override
  String get staffRosterWhySameTime => 'on another duty';

  @override
  String get staffRosterWhyRest => 'rest too short';

  @override
  String get staffRosterWhyLeave => 'on leave';

  @override
  String get staffRosterWhyVolunteers => 'volunteers not admitted';

  @override
  String get staffRosterWhyUnavailable => 'unavailable';

  @override
  String get staffRosterWhyNotice => 'notice too short';

  @override
  String get staffRosterWhyStarted => 'duty started';

  @override
  String get staffRosterWhyCap => 'monthly cap reached';

  @override
  String get staffRosterWhyLive => 'a request is under way';

  @override
  String get staffPostLeader => 'Leader';

  @override
  String get staffPostDriver => 'Driver';

  @override
  String get staffPostMedic => 'Medic';

  @override
  String get staffPostFirefighter => 'Firefighter';

  @override
  String get staffPostDiver => 'Diver';

  @override
  String get staffPostOperator => 'Operator';

  @override
  String get staffPostOther => 'Other';

  @override
  String get staffCheckinTitle => 'Check in';

  @override
  String get staffCheckinAsk =>
      'Your duty starts: confirm you are at the station.';

  @override
  String get staffCheckinCode => 'Station code (on the poster)';

  @override
  String get staffCheckinByCode => 'Present, with the code';

  @override
  String get staffCheckinByPlace => 'Present, at the station';

  @override
  String get staffCheckinPrivacy =>
      'Your position is read once, when you tap, to check you are at the station; only the distance is kept. No tracking.';

  @override
  String get staffCheckinWrongCode => 'Wrong code.';

  @override
  String get staffCheckinTooFar => 'You are too far from the station.';

  @override
  String get staffCheckinNoPlace => 'Position unavailable: use the code.';

  @override
  String get staffCheckinPresent => 'present';

  @override
  String get staffCheckinLateIn => 'present, late';

  @override
  String get staffCheckinPending => 'not confirmed';

  @override
  String get staffCheckinLate => 'late';

  @override
  String get staffCheckinAbsent => 'absent';

  @override
  String get staffCheckinUpcoming => 'not started';

  @override
  String get staffCrewTitle => 'The crew of the duty';

  @override
  String get staffCrewConfirm => 'Confirm';

  @override
  String get staffCrewMarkAbsent => 'Absent';

  @override
  String get staffCrewNoDuty => 'No duty under way.';

  @override
  String get bldTitle => 'Building damage cards';

  @override
  String bldCardLine(String axis, int count, int waiting) {
    return 'Axis $axis · $count cards, $waiting waiting';
  }

  @override
  String bldIntro(String axis) {
    return 'This intervention is part of the disaster axis $axis: one card per building inspected. Green usable, yellow limited use, red no entry. The card is kept on the phone and sent when the network is back.';
  }

  @override
  String get bldNew => 'New building card';

  @override
  String bldAgain(String no) {
    return 'Assess $no again';
  }

  @override
  String get bldNearby => 'Buildings assessed near you';

  @override
  String bldNearbyLine(String colour, int metres) {
    return '$colour · $metres m away';
  }

  @override
  String bldMine(int count) {
    return 'My cards ($count)';
  }

  @override
  String get bldWaiting => 'Waiting for the network';

  @override
  String get bldNone => 'No card yet.';

  @override
  String get bldPlace => 'Where the building is';

  @override
  String get bldPinHint =>
      'Poor position: move the map to place the building by hand.';

  @override
  String get bldAddress => 'Address or description';

  @override
  String get bldSector => 'Neighbourhood';

  @override
  String get bldUse => 'Use';

  @override
  String get bldUseHome => 'Home';

  @override
  String get bldUseSchool => 'School';

  @override
  String get bldUseHealth => 'Health';

  @override
  String get bldUsePublic => 'Public';

  @override
  String get bldUseShop => 'Shop';

  @override
  String get bldUseWorship => 'Worship';

  @override
  String get bldUseIndustry => 'Industry';

  @override
  String get bldUseFarm => 'Farm';

  @override
  String get bldUseOther => 'Other';

  @override
  String get bldStoreys => 'Storeys';

  @override
  String get bldDwellings => 'Dwellings';

  @override
  String get bldSeen => 'What the team saw';

  @override
  String get bldNote => 'Note (typed or dictated)';

  @override
  String get bldRead => 'Read the note into criteria';

  @override
  String get bldReadDone => 'Criteria added: check them before saving.';

  @override
  String get bldReadOffline => 'Reading needs the network: tick by hand.';

  @override
  String get bldColour => 'Colour';

  @override
  String bldSuggested(String colour) {
    return 'The grid suggests: $colour';
  }

  @override
  String get bldRed => 'Red';

  @override
  String get bldYellow => 'Yellow';

  @override
  String get bldGreen => 'Green';

  @override
  String get bldReason => 'Why lighter than the grid?';

  @override
  String get bldRestriction => 'Restriction (e.g. ground floor only)';

  @override
  String get bldHabitable => 'People may sleep there tonight';

  @override
  String get bldTrapped => 'People trapped or missing';

  @override
  String bldPhotos(int count) {
    return 'Photos ($count)';
  }

  @override
  String get bldPhoto => 'Take a photo';

  @override
  String bldSave(String colour) {
    return 'Save the card ($colour)';
  }

  @override
  String get bldSaved => 'Card saved: it goes with the mission.';

  @override
  String get bldErrNotInAxis =>
      'This intervention is no longer in a disaster axis.';

  @override
  String get bldErrReason => 'Say why the colour is lighter.';

  @override
  String get bldErrPhoto => 'At least one photo for yellow and red.';

  @override
  String get bldErrPin => 'Place the building on the map.';

  @override
  String get bldErrRestriction => 'Write the restriction for yellow.';

  @override
  String get bldErrAddress => 'Write the address or a description.';

  @override
  String get bldErrBuilding => 'This building is not in the axis.';

  @override
  String get bldErrFailed => 'The card could not be saved.';

  @override
  String get staffSurveyTitle => 'Field survey';

  @override
  String staffSurveyLayers(int n) {
    return '$n layer(s) assigned';
  }

  @override
  String get staffSurveyIntro =>
      'Stand at the place, press “Add my position”, fill the card and confirm. The server merges and the administrator decides.';

  @override
  String staffSurveyWaiting(int n) {
    return '$n capture(s) waiting to be sent';
  }

  @override
  String get staffSurveyNone => 'No survey layer assigned.';

  @override
  String staffSurveyMine(int n) {
    return 'My captures: $n';
  }

  @override
  String staffSurveyVia(String via) {
    return 'Via: $via';
  }

  @override
  String staffSurveyConfirmTitle(String one) {
    return 'Confirm the capture: $one';
  }

  @override
  String staffSurveyAccuracy(int m) {
    return 'Accuracy: $m m';
  }

  @override
  String get staffSurveyCancel => 'Cancel';

  @override
  String get staffSurveyConfirm => 'Confirm';

  @override
  String get staffSurveyDelete => 'Delete';

  @override
  String get staffSurveyDeleteAsk => 'Delete this capture from the phone?';

  @override
  String get staffSurveyWithdrawAsk => 'Withdraw this capture from the server?';

  @override
  String get staffSurveyRetry => 'No connection, try again.';

  @override
  String get staffSurveyHere => 'My position';

  @override
  String get staffSurveyNoLocation => 'Location unavailable: turn location on.';

  @override
  String get staffSurveyLocating => 'Locating…';

  @override
  String get staffSurveyAddHere => 'Add my position';

  @override
  String get staffSurveyMineTitle => 'My captures';

  @override
  String get staffSurveyNoCapture => 'No capture yet.';

  @override
  String get staffSurveyApprovedTitle => 'Approved and up to date';

  @override
  String get staffSurveyApprovedHere =>
      'This point is approved and up to date: no need to capture it again.';

  @override
  String get staffSurveyPending => 'On the phone';

  @override
  String get staffSurveyReceived => 'Received';

  @override
  String get staffSurveyWeak => 'Weak accuracy';

  @override
  String get staffSurveyWithdrawn => 'Withdrawn';

  @override
  String get staffSurveyRefused => 'Not assigned to this layer';

  @override
  String get staffSurveyClosed => 'Campaign closed';

  @override
  String get staffSurveyYes => 'Yes';

  @override
  String get staffSurveyNo => 'No';

  @override
  String get staffSurveyPhotoLater => 'The photo is added from the dashboard.';

  @override
  String get staffSurveyNext => 'Next';

  @override
  String get unitLogTitle => 'Unit activity log';

  @override
  String get unitLogDraft => 'Fills itself during the mission';

  @override
  String get unitLogReview => 'Review it, then confirm and sign';

  @override
  String unitLogConfirmedAt(String time) {
    return 'Confirmed and signed at $time';
  }

  @override
  String get unitLogStateDraft => 'Automatic draft';

  @override
  String get unitLogStateReview => 'Waiting for you';

  @override
  String get unitLogStateConfirmed => 'Confirmed and signed';

  @override
  String get unitLogLeader => 'Unit leader';

  @override
  String get unitLogPeople => 'Personnel';

  @override
  String get unitLogVehicles => 'Vehicles and equipment';

  @override
  String get unitLogLines => 'Activity log';

  @override
  String get unitLogAddenda => 'Addenda after signing';

  @override
  String get unitLogAdd => 'Add a line';

  @override
  String get unitLogAddendum => 'Add an addendum';

  @override
  String get unitLogCorrect => 'Correct this line';

  @override
  String get unitLogCorrection => 'Correction';

  @override
  String get unitLogTime => 'Time';

  @override
  String get unitLogKind => 'What happened';

  @override
  String get unitLogAbout => 'About whom or what';

  @override
  String get unitLogText => 'In words';

  @override
  String get unitLogTextRequired => 'Say it in words';

  @override
  String get unitLogSend => 'Save the line';

  @override
  String get unitLogConfirm => 'Confirm and sign';

  @override
  String get unitLogStatement =>
      'I confirm this sheet is accurate and complete.';

  @override
  String get unitLogPrint => 'The sheet as a PDF';

  @override
  String get unitLogFailed => 'Not saved, try again';

  @override
  String get unitLogOutOfPeriod => 'This time is outside the mission';

  @override
  String get unitLogMissionOpen =>
      'You confirm it once the vehicle is released.';

  @override
  String get unitLogConfirmedNote =>
      'The sheet is confirmed: new lines are dated addenda.';

  @override
  String unitLogDigest(String digest) {
    return 'Digest $digest';
  }

  @override
  String get unitLogSourceVehicle => 'Vehicle status';

  @override
  String get unitLogSourceMission => 'Mission log';

  @override
  String get unitLogSourceSitrep => 'Situation report';

  @override
  String get unitLogSourcePar => 'Roll call';

  @override
  String get unitLogSourceLeader => 'Added by the leader';

  @override
  String get unitLogKindWaterFuel => 'Water or fuel';

  @override
  String get unitLogKindCrewChange => 'Crew change';

  @override
  String get unitLogKindInjury => 'Injured staff';

  @override
  String get unitLogKindEquipment => 'Equipment fault';

  @override
  String get unitLogKindCoordination => 'Coordination';

  @override
  String get unitLogKindRest => 'Team rest';

  @override
  String get unitLogKindOther => 'Other';

  @override
  String get mapZoomIn => 'Zoom in';

  @override
  String get mapZoomOut => 'Zoom out';

  @override
  String get mapHome => 'Back to the shown area';

  @override
  String get mapToStreet => 'Map';

  @override
  String get mapToSatellite => 'Satellite';

  @override
  String get mapSatelliteOffline =>
      'Satellite imagery needs an internet connection';

  @override
  String get mapNoInternet => 'Offline';

  @override
  String get mapPlaceNames => 'Place names';

  @override
  String get securingsTitle => 'Securings';

  @override
  String get securingsMine => 'My securings';

  @override
  String get securingPlanned => 'Planned';

  @override
  String get securingRunning => 'Running';

  @override
  String get securingMajor => 'Major event';

  @override
  String get securingResources => 'Resources and posts';

  @override
  String get securingOnPost => 'On post';

  @override
  String get securingDocuments => 'Documents';

  @override
  String get securingCases => 'Cases';

  @override
  String get securingNoCase => 'No case yet';

  @override
  String get securingTimeline => 'Commander\'s log';

  @override
  String get securingAddCase => 'Record a case';

  @override
  String get securingAddLine => 'Add to the log';

  @override
  String get securingLogArrival => 'Arrived';

  @override
  String get securingLogAway => 'Left the post';

  @override
  String get securingLogBack => 'Back on post';

  @override
  String get securingLogAttendance => 'Real attendance';

  @override
  String get securingLogIncident => 'Incident';

  @override
  String get securingLogSupport => 'Support request';

  @override
  String get securingLogPar => 'Personnel check';

  @override
  String get securingLogNote => 'Note';

  @override
  String get securingLogAlert => 'Alert';

  @override
  String get securingLogLevel => 'Level';

  @override
  String get securingLogStatus => 'Status';

  @override
  String get securingCaseMalaise => 'Malaise';

  @override
  String get securingCaseInjury => 'Injury';

  @override
  String get securingCaseFall => 'Fall';

  @override
  String get securingCaseBurn => 'Burn';

  @override
  String get securingCaseCrush => 'Crowd crush';

  @override
  String get securingCaseLostChild => 'Lost child';

  @override
  String get securingCaseOther => 'Other case';

  @override
  String get securingCount => 'Number';

  @override
  String get securingSeverity => 'Severity';

  @override
  String get securingPost => 'Post';

  @override
  String get securingOutcome => 'Outcome';

  @override
  String get securingOutcomeTreated => 'Treated on site';

  @override
  String get securingOutcomeEvacuated => 'Evacuated';

  @override
  String get securingOutcomeRefused => 'Refused care';

  @override
  String get securingConverted => 'Intervention';

  @override
  String get securingNote => 'Details';

  @override
  String get securingSend => 'Send';

  @override
  String get securingSendNow => 'Tap to send now';

  @override
  String get securingReport => 'Mission report';

  @override
  String get securingReportDraft => 'Draft';

  @override
  String get securingReportSigned => 'Signed, waiting for the room';

  @override
  String get securingReportReturned => 'Returned by the room';

  @override
  String get securingReportApproved => 'Approved by the room';

  @override
  String get securingNarrative => 'How the mission went';

  @override
  String get securingDifficulties => 'Difficulties';

  @override
  String get securingRecommendations => 'Recommendations';

  @override
  String get securingPhoto => 'Add a photo';

  @override
  String get securingSave => 'Save the draft';

  @override
  String get securingSaved => 'Draft saved';

  @override
  String get securingSign => 'Sign the report';

  @override
  String get securingStatement =>
      'I certify this report is true and complete to my knowledge';

  @override
  String get securingFrozen => 'The signed report can no longer be changed.';

  @override
  String get securingNarrativeRequired =>
      'Write at least 10 characters on how the mission went';

  @override
  String get securingGone => 'This securing is closed';

  @override
  String get securingFailed => 'Could not send, try again';

  @override
  String securingWaiting(int n) {
    return '$n waiting for the network';
  }

  @override
  String securingPhotos(int n) {
    return '$n photos';
  }

  @override
  String securingReturnedNote(String note) {
    return 'The room returned it: $note';
  }

  @override
  String get staffTrainingTitle => 'My training';

  @override
  String get staffTrainingSub => 'Lessons and quizzes offline';

  @override
  String staffTrainingOpen(int count) {
    return '$count lessons to do';
  }

  @override
  String get staffTrainingOfflineCopy => 'Copy kept on the phone';

  @override
  String staffTrainingWaiting(int count) {
    return '$count attempts waiting for the network';
  }

  @override
  String get staffTrainingAssigned => 'My assigned lessons';

  @override
  String get staffTrainingNoAssigned => 'No lessons assigned for now.';

  @override
  String get staffTrainingCertificates => 'My certificates';

  @override
  String staffTrainingLevel(int level) {
    return 'Level $level';
  }

  @override
  String staffTrainingCertUntil(String date) {
    return 'Valid until $date';
  }

  @override
  String get staffTrainingLibrary => 'Library by axis';

  @override
  String staffTrainingMinutes(int minutes) {
    return '$minutes min';
  }

  @override
  String staffTrainingDue(String date) {
    return 'Due $date';
  }

  @override
  String staffTrainingBest(int pct) {
    return 'Best score $pct%';
  }

  @override
  String get staffTrainingMedia => 'Videos and documents';

  @override
  String get staffTrainingVideo => 'Video (needs a network)';

  @override
  String get staffTrainingPdf => 'PDF document (needs a network)';

  @override
  String staffTrainingStartQuiz(int pct) {
    return 'Start the quiz (pass mark $pct%)';
  }

  @override
  String get staffTrainingQuizPaused =>
      'Quiz paused: some of its questions are being updated. The lesson still reads.';

  @override
  String get staffTrainingQuiz => 'Quiz';

  @override
  String staffTrainingQuestion(int n, int total) {
    return 'Question $n of $total';
  }

  @override
  String get staffTrainingSubmit => 'Submit answers';

  @override
  String staffTrainingPassed(int pct) {
    return 'Passed: $pct%';
  }

  @override
  String staffTrainingFailed(int pct, int pass) {
    return '$pct%, the pass mark is $pass%. Review the paragraphs and try again.';
  }

  @override
  String staffTrainingWhy(String text) {
    return 'Explanation: $text';
  }

  @override
  String get fieldMapTitle => 'Intervention field map';

  @override
  String get fieldMapHint =>
      'The symbols the commander and the room draw on this intervention.';

  @override
  String fieldMapCount(int count) {
    return '$count elements on the map';
  }

  @override
  String get fieldMapAlert =>
      'You are inside a hot zone and your team is not registered in the roll call.';

  @override
  String fieldMapAlertOther(String team) {
    return '$team is inside a hot zone without the roll call.';
  }

  @override
  String get fieldMapAlertAct => 'Register my team in the roll call';

  @override
  String get fieldMapFrozen => 'The intervention is closed: its map is frozen.';

  @override
  String get fieldMapDraw => 'Draw a symbol';

  @override
  String get fieldMapHintPoint => 'Tap the map to place it.';

  @override
  String get fieldMapHintLine => 'Tap two points or more.';

  @override
  String get fieldMapHintArea => 'Tap three points or more.';

  @override
  String get fieldMapText => 'Text';

  @override
  String get fieldMapNumber => 'Number';

  @override
  String get fieldMapSave => 'Save on the map';

  @override
  String get fieldMapUndo => 'Undo the last point';

  @override
  String get fieldMapCancel => 'Cancel';

  @override
  String get fieldMapWaiting => 'Waiting for the network';

  @override
  String get fieldMapSaved =>
      'Drawn. It reaches the room as soon as the network allows.';

  @override
  String get fieldMapFailed => 'The map could not be updated.';

  @override
  String get fieldMapElements => 'Elements of the map';

  @override
  String get fieldMapEmpty => 'Nothing drawn yet.';

  @override
  String get fieldMapDelete => 'Delete';

  @override
  String get fieldMapByRoom => 'Room';

  @override
  String get fieldMapByField => 'Field';

  @override
  String get fieldMapLate => 'Received after the closing';

  @override
  String fieldMapWarnings(int count) {
    return '$count dangerous addresses nearby';
  }

  @override
  String get fieldMapInsideZone => 'inside a drawn zone';

  @override
  String get listSearch => 'Search';

  @override
  String get listNoMatch => 'No result for this search.';

  @override
  String get bodyAppTitle => 'Partner body';

  @override
  String get bodyAppIntro =>
      'The directives of the crisis committee and the authorities for your body. Record their receipt and execution here.';

  @override
  String get bodyAppInactive =>
      'This account is not active: the system administrator suspended it or the body works by phone again.';

  @override
  String get bodyAppEmpty => 'No directive for your body.';

  @override
  String get bodyAppDecision => 'Decision';

  @override
  String get bodyAppRecommendation => 'Recommendation';

  @override
  String get bodyAppIssued => 'Issued';

  @override
  String get bodyAppReceived => 'Received';

  @override
  String get bodyAppInProgress => 'In progress';

  @override
  String get bodyAppDone => 'Done';

  @override
  String get bodyAppFailed => 'Not possible';

  @override
  String bodyAppSubUnit(String name) {
    return 'Sub-unit: $name';
  }

  @override
  String bodyAppRefused(String code) {
    return 'Not recorded ($code).';
  }

  @override
  String get bodyMembersOpen => 'Body members';

  @override
  String get bodyMembersTitle => 'Body members';

  @override
  String get bodyMembersIntro =>
      'As your body\'s accounts manager, you submit and keep its list of members. The system administrator accepts or refuses each account.';

  @override
  String get bodyMembersEmpty => 'No members on the list.';

  @override
  String get bodyMembersAdd => 'Add';

  @override
  String get bodyMembersEdit => 'Edit';

  @override
  String get bodyMembersArchive => 'Archive';

  @override
  String get bodyMembersArchiveReason => 'Reason for archiving';

  @override
  String get bodyMembersSave => 'Save';

  @override
  String get bodyMembersCancel => 'Cancel';

  @override
  String get bodyMembersName => 'Full name';

  @override
  String get bodyMembersUsername => 'Username';

  @override
  String get bodyMembersPhone => 'Phone';

  @override
  String get bodyMembersEmail => 'Email';

  @override
  String get bodyMembersJobTitle => 'Title';

  @override
  String get bodyMembersSubUnit => 'Sub-unit';

  @override
  String get bodyMembersManager => 'Accounts manager';

  @override
  String get bodyMembersPending => 'Awaiting the administrator';

  @override
  String get bodyMembersActive => 'Active';

  @override
  String get bodyMembersSuspended => 'Suspended';

  @override
  String get bodyMembersRefused => 'Refused or withdrawn';

  @override
  String get bodyMembersFull =>
      'The body has reached its accounts cap: the system administrator raises it.';

  @override
  String bodyMembersCap(int used, int cap) {
    return 'Accounts $used of $cap';
  }

  @override
  String bodyMembersRefusedCode(String code) {
    return 'Not saved ($code).';
  }

  @override
  String get bodySeatsOpen => 'My crisis committee representation';

  @override
  String get bodySeatsTitle => 'Crisis committee representation';

  @override
  String get bodySeatsIntro =>
      'Your body\'s representation on the open crisis: the reports routed to your field, and your updates on that field only.';

  @override
  String get bodySeatsEmpty => 'No representation open for you.';

  @override
  String get bodySeatsRouted => 'Reports routed to you';

  @override
  String get bodySeatsNoRouted => 'No report routed yet.';

  @override
  String get bodySeatsInfo => 'For information';

  @override
  String get bodySeatsRequest => 'Request to intervene';

  @override
  String get bodySeatsReceive => 'Received';

  @override
  String get bodySeatsReceived => 'Receipt recorded';

  @override
  String get bodySeatsUpdates => 'Updates';

  @override
  String get bodySeatsNoUpdates => 'No update yet.';

  @override
  String get bodySeatsPost => 'Post an update';

  @override
  String get bodySeatsDone => 'Done';

  @override
  String get bodySeatsNeeds => 'Needs';

  @override
  String get bodySeatsDifficulties => 'Difficulties';

  @override
  String get bodySeatsTally => 'Tally in your field';

  @override
  String get bodySeatsMeans => 'Means engaged';

  @override
  String get bodySeatsMeansPersonnel => 'Personnel';

  @override
  String get bodySeatsMeansVehicles => 'Vehicles';

  @override
  String get bodySeatsMeansAircraft => 'Aircraft';

  @override
  String get bodySeatsMeansBoats => 'Boats';

  @override
  String get bodySeatsMeansMachines => 'Machines';

  @override
  String get bodySeatsShared => 'Shared with the other bodies';

  @override
  String get bodySeatsCommittee => 'For the committee only';

  @override
  String get bodySeatsSend => 'Send';

  @override
  String get bodySeatsEmptyUpdate =>
      'Write at least one part or count one means.';

  @override
  String get bodyMemoryOpen => 'Closed axes memory';

  @override
  String get bodyMemoryIntro =>
      'The crisis axes the commander closed and opened to your body at its request, read-only: a national memory for reference.';

  @override
  String get bodyMemoryEmpty => 'No closed axis opened to your body yet.';

  @override
  String bodyMemoryFigures(
    int incidents,
    int deceased,
    int injured,
    int rescued,
    int evacuated,
  ) {
    return 'Interventions $incidents · Deaths $deceased · Injured $injured · Rescued $rescued · Evacuated $evacuated';
  }

  @override
  String bodyMemoryHours(String hours) {
    return 'Duration $hours h';
  }

  @override
  String get bodyMemoryPartial => 'Partially closed';

  @override
  String get bookletsTitle => 'Awareness booklets';

  @override
  String get bookletsIntro =>
      'Booklets to print and share: community participation in prevention and safety, and the facilitator\'s guide for awareness sessions.';

  @override
  String bookletsMeta(int pages, String size) {
    return '$pages pages · $size MB · PDF';
  }

  @override
  String get bookletsOpenFailed => 'The booklet could not be opened.';

  @override
  String get bookletsWord => 'Word';

  @override
  String get partnerAppTitle => 'e-Himaya Partner';

  @override
  String get partnerTabRequests => 'Requests';

  @override
  String get partnerTabMap => 'Map';

  @override
  String get partnerTabDirectives => 'Directives';

  @override
  String get partnerTabAccount => 'My account';

  @override
  String get partnerMapIntro =>
      'Only the interventions routed to your body. Team positions show only on a request addressed to your body.';

  @override
  String get partnerMapEmpty =>
      'No intervention routed to your body right now.';

  @override
  String get partnerOnlyTitle => 'This app is for partner bodies';

  @override
  String get partnerOnlyBody =>
      'Your account is not a partner body member\'s. Use the e-Himaya Field Response app.';

  @override
  String get partnerNoTabs =>
      'The system administrator has hidden every tab from your account.';

  @override
  String get partnerAccountBody => 'Body';

  @override
  String get partnerAccountMember => 'Member';

  @override
  String get bodyRequestsOpen => 'Body requests';

  @override
  String get bodyRequestsTitle => 'Requests';

  @override
  String get bodyRequestsIntro =>
      'The reports the room shared with your body, the requests another body asked of it, and your own. Answer step by step; the room follows every request.';

  @override
  String get bodyRequestsEmpty => 'No request right now.';

  @override
  String get bodyRequestsAdd => 'New request';

  @override
  String get bodyRequestIn => 'Incoming';

  @override
  String get bodyRequestOut => 'Outgoing';

  @override
  String get bodyRequestPending => 'Not received';

  @override
  String get bodyRequestReceived => 'Received';

  @override
  String get bodyRequestAccepted => 'Accepted';

  @override
  String get bodyRequestEnRoute => 'En route';

  @override
  String get bodyRequestOnScene => 'On scene';

  @override
  String get bodyRequestDeclined => 'Declined';

  @override
  String get bodyRequestRoomNew => 'Waiting for the room';

  @override
  String get bodyRequestRoomCreated => 'The room opened a report';

  @override
  String get bodyRequestRoomLinked => 'Linked by the room';

  @override
  String get bodyRequestClosed => 'Closed';

  @override
  String get bodyRequestTeams => 'Our teams on the report';

  @override
  String get bodyRequestMessageHint => 'Short message';

  @override
  String get bodyRequestSend => 'Send';

  @override
  String get bodyRequestTo => 'To';

  @override
  String get bodyRequestToRoom => 'The room';

  @override
  String get bodyRequestNature => 'Type';

  @override
  String get bodyRequestSupport => 'Support request';

  @override
  String get bodyRequestIncident => 'Incident report';

  @override
  String get bodyRequestTitleField => 'Subject';

  @override
  String get bodyRequestDescription => 'Details';

  @override
  String get bodyRequestAddress => 'Address';

  @override
  String get bodyRequestHere => 'Attach my position';

  @override
  String get bodyRequestMeansField => 'Means';

  @override
  String get bodyRequestEtaField => 'Arrival in (minutes)';

  @override
  String get bodyRequestReasonField => 'Reason';

  @override
  String bodyRequestFromTo(String from, String to) {
    return '$from → $to';
  }

  @override
  String bodyRequestMeans(String means) {
    return 'Means: $means';
  }

  @override
  String bodyRequestEta(String time) {
    return 'Expected arrival: $time';
  }

  @override
  String bodyRequestReason(String reason) {
    return 'Reason: $reason';
  }

  @override
  String get bodySmsTitle => 'Answer by short SMS';

  @override
  String bodySmsOffer(String code, String step) {
    return 'No internet connection. Your answer «$step» goes as a short code ($code) in a signed message to the platform\'s number; press Send in the messages app.';
  }

  @override
  String get bodySmsSend => 'Send by SMS';

  @override
  String get bodyHandoverOpen => 'Hand the mission over';

  @override
  String get bodyHandoverWhat => 'What is handed over';

  @override
  String get bodyHandoverSend => 'Hand over';

  @override
  String get bodyHandoverInjured => 'Injured handed over';

  @override
  String get bodyHandoverFire => 'Fire handed over';

  @override
  String get bodyHandoverScene => 'Scene handed over';

  @override
  String get bodyHandoverOther => 'Mission handed over';

  @override
  String bodyHandedTo(String to, String step) {
    return 'Handed over to $to: $step';
  }
}
