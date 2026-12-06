/// An awareness booklet (Yamen 2026-12-06): a printed PDF, and its Word edition built from the
/// same source, that the emergency centre offers for download (`GET /api/v1/booklets`). The server leaves out the booklets the system administrator
/// hid for the caller.
class Booklet {
  const Booklet({
    required this.key,
    required this.title,
    required this.summary,
    required this.audience,
    required this.pages,
    required this.sizeBytes,
    required this.url,
    this.wordSizeBytes = 0,
    this.wordUrl,
  });

  final String key;
  final Map<String, String> title;
  final Map<String, String> summary;
  final Map<String, String> audience;
  final int pages;
  final int sizeBytes;

  /// Relative to the API (`/api/v1/booklets/<key>`).
  final String url;

  /// The Word edition (`/api/v1/booklets/<key>?format=docx`), absent from an older server.
  final String? wordUrl;
  final int wordSizeBytes;

  static Map<String, String> _texts(Object? j) => {
    if (j is Map)
      for (final e in j.entries)
        if (e.value is String) e.key as String: e.value as String,
  };

  static String _in(Map<String, String> t, String lang) =>
      (t[lang]?.trim().isNotEmpty ?? false) ? t[lang]! : (t['ar'] ?? '');

  String titleFor(String lang) => _in(title, lang);
  String summaryFor(String lang) => _in(summary, lang);
  String audienceFor(String lang) => _in(audience, lang);

  /// Size in megabytes with one decimal (0.6).
  String get sizeMb => (sizeBytes / (1024 * 1024)).toStringAsFixed(1);
  String get wordSizeMb => (wordSizeBytes / (1024 * 1024)).toStringAsFixed(1);

  static Booklet fromJson(Map<String, Object?> j) => Booklet(
    key: j['key']! as String,
    title: _texts(j['title']),
    summary: _texts(j['summary']),
    audience: _texts(j['audience']),
    pages: (j['pages'] as num?)?.toInt() ?? 0,
    sizeBytes: (j['size_bytes'] as num?)?.toInt() ?? 0,
    url: j['url']! as String,
    wordUrl: j['word_url'] as String?,
    wordSizeBytes: (j['word_size_bytes'] as num?)?.toInt() ?? 0,
  );
}
