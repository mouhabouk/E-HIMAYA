import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/logging/log.dart';
import '../core/push/push_messaging.dart' show firebaseOptionsFromEnvironment;
import '../core/push/push_notifications.dart'
    show alertSoundAndroid, alertVibrationPattern, alertLightColor;
import 'training.dart' show trainingPushes;

final _log = logger('staff.push');

/// The leader's mission channel (phase P4d, design §9.4): rings on the alarm stream and opens full
/// screen on a locked phone. Versioned like the citizen app's channels.
const staffMissionChannelId = 'ehimaya_staff_missions_v1';

/// The notification of the mission that rings (one at a time: the newest replaces it).
const _missionNotificationId = 4401;

/// OS3-1: the repositioning order, on the same channel; it does not replace a mission.
const _repositionNotificationId = 4402;

/// OS12: the room's reminder to review and sign the unit's activity sheet (an ordinary
/// notification, never the mission's alarm).
const _reminderNotificationId = 4403;
const _reminders = {'unit_log'};

/// Crisis management, phase 3b: a new directive of the crisis committee for a partner body's
/// member (an ordinary, high-priority notification; one per directive).
const bodyDirectivePushType = 'body_directive';
const _bodyDirectiveChannelId = 'ehimaya_body_directives_v1';
const _bodyDirectiveNotificationBase = 4500;

/// «ء-حماية شريك» phase 2: a request for the member's body (a shared report, another body's
/// request, an answer or a message): shown like a directive, and the requests reload.
const bodyRequestPushType = 'body_request';
const _bodyPushTypes = {bodyDirectivePushType, bodyRequestPushType};

/// A directive or request push received while the app is open: the body's screens reload.
final bodyDirectivePushes = StreamController<void>.broadcast();

/// The pushes the staff app shows and that refresh the missions (and the orders) at once.
const _ringing = {'mission', 'reposition'};

/// The mission push of the staff app. The server sends it data-only on Android (`type: mission`,
/// the assignment id, a generic title and text): the app shows it itself, full screen.
abstract class StaffPush {
  /// Starts push and returns the phone's token, or null on a build without push.
  Future<String?> start(String channelName);

  Stream<String> get onTokenRefresh;

  /// A mission push received while the app is open: the missions are fetched at once.
  Stream<void> get onMission;
}

class NoStaffPush implements StaffPush {
  const NoStaffPush();

  @override
  Future<String?> start(String channelName) async => null;
  @override
  Stream<String> get onTokenRefresh => const Stream.empty();
  @override
  Stream<void> get onMission => const Stream.empty();
}

AndroidNotificationDetails _missionDetails(String channelName) =>
    AndroidNotificationDetails(
      staffMissionChannelId,
      channelName,
      importance: Importance.max,
      priority: Priority.max,
      category: AndroidNotificationCategory.alarm,
      // A locked phone shows the mission full screen until the leader opens it.
      fullScreenIntent: true,
      visibility: NotificationVisibility.private,
      audioAttributesUsage: AudioAttributesUsage.alarm,
      sound: const RawResourceAndroidNotificationSound(alertSoundAndroid),
      vibrationPattern: alertVibrationPattern,
      enableLights: true,
      ledColor: alertLightColor,
      ledOnMs: 500,
      ledOffMs: 500,
      ongoing: true,
      autoCancel: true,
    );

Future<void> _showMission(
  FlutterLocalNotificationsPlugin local,
  Map<String, dynamic> data,
  String channelName,
) async {
  final title = data['title'];
  final body = data['body'];
  final reposition = data['type'] == 'reposition';
  await local.show(
    id: reposition ? _repositionNotificationId : _missionNotificationId,
    title: title is String ? title : null,
    body: body is String ? body : null,
    notificationDetails: NotificationDetails(
      android: _missionDetails(channelName),
      iOS: const DarwinNotificationDetails(
        presentAlert: true,
        presentSound: true,
        interruptionLevel: InterruptionLevel.timeSensitive,
      ),
    ),
    payload: reposition ? 'reposition' : 'mission',
  );
}

/// A data-only mission push while the app is in the background or killed (Android).
@pragma('vm:entry-point')
Future<void> staffBackgroundMessage(RemoteMessage m) async {
  final type = m.data['type'];
  if (m.notification != null ||
      !(_ringing.contains(type) ||
          _reminders.contains(type) ||
          _bodyPushTypes.contains(type))) {
    return;
  }
  final local = FlutterLocalNotificationsPlugin();
  await local.initialize(
    settings: const InitializationSettings(
      android: AndroidInitializationSettings('@mipmap/ic_launcher'),
      iOS: DarwinInitializationSettings(
        requestAlertPermission: false,
        requestBadgePermission: false,
        requestSoundPermission: false,
      ),
    ),
  );
  if (_reminders.contains(type)) return _showReminder(local, m.data);
  if (_bodyPushTypes.contains(type)) return _showBodyDirective(local, m.data);
  // The channel was created by the app; its name is the system's copy.
  await _showMission(local, m.data, 'e-Himaya');
}

Future<void> _showReminder(
  FlutterLocalNotificationsPlugin local,
  Map<String, dynamic> data,
) async {
  final title = data['title'];
  final body = data['body'];
  await local.show(
    id: _reminderNotificationId,
    title: title is String ? title : null,
    body: body is String ? body : null,
    notificationDetails: const NotificationDetails(
      android: AndroidNotificationDetails(
        'ehimaya_staff_reminders_v1',
        'e-Himaya',
        importance: Importance.high,
        priority: Priority.high,
      ),
      iOS: DarwinNotificationDetails(presentAlert: true, presentSound: true),
    ),
    payload: data['type'] is String ? data['type'] as String : null,
  );
}

Future<void> _showBodyDirective(
  FlutterLocalNotificationsPlugin local,
  Map<String, dynamic> data,
) async {
  final title = data['title'];
  final body = data['body'];
  final directive = data['directive_id'] ?? data['request_id'];
  await local.show(
    // One notification per directive: a second directive does not hide the first.
    id:
        _bodyDirectiveNotificationBase +
        (directive is String ? directive.hashCode.abs() % 1000 : 0),
    title: title is String ? title : null,
    body: body is String ? body : null,
    notificationDetails: NotificationDetails(
      android: AndroidNotificationDetails(
        _bodyDirectiveChannelId,
        'e-Himaya',
        importance: Importance.high,
        priority: Priority.high,
        category: AndroidNotificationCategory.message,
        visibility: NotificationVisibility.private,
        styleInformation: BigTextStyleInformation(body is String ? body : ''),
      ),
      iOS: const DarwinNotificationDetails(
        presentAlert: true,
        presentSound: true,
        interruptionLevel: InterruptionLevel.timeSensitive,
      ),
    ),
    payload: data['type'] is String
        ? data['type'] as String
        : bodyDirectivePushType,
  );
}

class FirebaseStaffPush implements StaffPush {
  FirebaseStaffPush({FirebaseOptions? options})
    : _options = options ?? firebaseOptionsFromEnvironment();

  final FirebaseOptions? _options;
  final _local = FlutterLocalNotificationsPlugin();
  final _missions = StreamController<void>.broadcast();
  FirebaseMessaging? _messaging;

  @override
  Future<String?> start(String channelName) async {
    try {
      if (_messaging == null) {
        if (Firebase.apps.isEmpty) {
          final options = _options;
          if (options == null && defaultTargetPlatform != TargetPlatform.iOS) {
            _log.info('push not configured on this build');
            return null;
          }
          await Firebase.initializeApp(options: options);
        }
        FirebaseMessaging.onBackgroundMessage(staffBackgroundMessage);
        await _local.initialize(
          settings: const InitializationSettings(
            android: AndroidInitializationSettings('@mipmap/ic_launcher'),
            iOS: DarwinInitializationSettings(),
          ),
        );
        final android = _local
            .resolvePlatformSpecificImplementation<
              AndroidFlutterLocalNotificationsPlugin
            >();
        await android?.createNotificationChannel(
          AndroidNotificationChannel(
            staffMissionChannelId,
            channelName,
            importance: Importance.max,
            sound: const RawResourceAndroidNotificationSound(alertSoundAndroid),
            vibrationPattern: alertVibrationPattern,
            enableLights: true,
            ledColor: alertLightColor,
            audioAttributesUsage: AudioAttributesUsage.alarm,
          ),
        );
        await android?.requestFullScreenIntentPermission();
        final messaging = FirebaseMessaging.instance;
        await messaging.requestPermission();
        FirebaseMessaging.onMessage.listen((m) {
          if (_ringing.contains(m.data['type'])) _missions.add(null);
          // OS16: the library changed (silent): «تكويني» refreshes.
          if (m.data['type'] == 'training') trainingPushes.add(null);
          if (_reminders.contains(m.data['type'])) {
            unawaited(_showReminder(_local, m.data));
          }
          // Phase 3b: a new directive for the member's body: shown, and the window reloads.
          if (_bodyPushTypes.contains(m.data['type'])) {
            bodyDirectivePushes.add(null);
            unawaited(_showBodyDirective(_local, m.data));
          }
        });
        _messaging = messaging;
      }
      // Kept with the citizen app's getToken() until the API sends to Installation IDs.
      // ignore: deprecated_member_use
      return await _messaging?.getToken();
    } on Object catch (e, st) {
      _log.warning('staff push unavailable', e, st);
      return null;
    }
  }

  @override
  Stream<String> get onTokenRefresh =>
      // ignore: deprecated_member_use
      _messaging?.onTokenRefresh ?? const Stream.empty();

  @override
  Stream<void> get onMission => _missions.stream;
}

final staffPushProvider = Provider<StaffPush>(
  (ref) => kIsWeb ? const NoStaffPush() : FirebaseStaffPush(),
);
