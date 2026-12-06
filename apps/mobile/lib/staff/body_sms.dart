import 'dart:convert';

import 'package:crypto/crypto.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/storage/secure_store.dart';
import '../features/report/sms_fallback.dart' show normalizeSmsNumber;
import 'partner_body_models.dart';
import 'staff_controller.dart' show staffApiProvider, staffConfigProvider;

/// «ء-حماية شريك» (Yamen 2026-12-06): a body member answers a request by short SMS when there is
/// no internet. One letter per step, the short codes of the idea: R received, A accepted (with the
/// minutes to arrive), E en route, S on scene, D declined. The message goes to the platform's SMS
/// number and is signed with the member's own key
/// (services/api/app/modules/liaison/body_sms.py):
///
/// `EH4 <member> <request> <code> <eta> <unix time> <signature>`
const bodySmsCodes = {
  'received': 'R',
  'accepted': 'A',
  'en_route': 'E',
  'on_scene': 'S',
  'declined': 'D',
};

/// The short code the member reads before sending: «A 9», «S».
String bodySmsShort(String step, int? eta) {
  final code = bodySmsCodes[step] ?? '?';
  return step == 'accepted' && (eta ?? 0) > 0 ? '$code $eta' : code;
}

String eh4Body({
  required String key,
  required String memberId,
  required String requestId,
  required String step,
  int? eta,
  required DateTime at,
}) {
  String hex(String uuid) => uuid.replaceAll('-', '').toLowerCase();
  final parts = [
    hex(memberId),
    hex(requestId),
    bodySmsCodes[step]!,
    '${step == 'accepted' ? (eta ?? 0) : 0}',
    '${at.millisecondsSinceEpoch ~/ 1000}',
  ];
  final mac = Hmac(
    sha256,
    utf8.encode(key),
  ).convert(utf8.encode(['EH4', ...parts].join('|')));
  return ['EH4', ...parts, mac.toString().substring(0, 16)].join(' ');
}

const _storeKey = 'body_sms_key_v1';

/// The platform's SMS number for the signed messages, null when none is configured.
final bodySmsNumberProvider = Provider<String?>(
  (ref) => normalizeSmsNumber(ref.watch(staffConfigProvider).smsNumber),
);

/// The member's key, asked once while online and kept in the phone's keystore.
final bodySmsKeyProvider = FutureProvider<BodySmsKey?>((ref) async {
  final store = ref.read(secureStoreProvider);
  final kept = await store.read(_storeKey);
  if (kept != null) {
    final parts = kept.split(' ');
    if (parts.length == 2) return BodySmsKey(parts[0], parts[1]);
  }
  try {
    final fresh = await ref.read(staffApiProvider).bodySmsKey();
    await store.write(_storeKey, '${fresh.key} ${fresh.memberId}');
    return fresh;
  } on Object {
    return null;
  }
}, retry: (_, _) => null);
