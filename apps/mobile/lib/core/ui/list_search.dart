import 'package:flutter/material.dart';

import '../../l10n/app_localizations.dart';

/// قاعدة الأزرار (Yamen 2026-11-19): the search box of a list, the same on every screen: labelled
/// «بحث», first above the list, held by the page's `<page>.search` catalogue key (the caller hides
/// it when the system administrator withholds the key).
class ListSearchField extends StatelessWidget {
  const ListSearchField({super.key, required this.onChanged});

  final ValueChanged<String> onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: TextField(
        key: const Key('list-search'),
        textInputAction: TextInputAction.search,
        maxLength: 200,
        decoration: InputDecoration(
          labelText: l10n.listSearch,
          prefixIcon: const Icon(Icons.search),
          counterText: '',
        ),
        onChanged: onChanged,
      ),
    );
  }
}

final _marks = RegExp('[̀-ًͯ-ْ]');

String _fold(String s) {
  const plain = {
    'à': 'a',
    'â': 'a',
    'ç': 'c',
    'é': 'e',
    'è': 'e',
    'ê': 'e',
    'ë': 'e',
    'î': 'i',
    'ï': 'i',
    'ô': 'o',
    'ù': 'u',
    'û': 'u',
    'ü': 'u',
  };
  final lower = s.toLowerCase().replaceAll(_marks, '');
  return lower.split('').map((c) => plain[c] ?? c).join();
}

/// True when every word of [query] is found in one of [values] (case and accents aside); an empty
/// query matches everything.
bool matchesQuery(String query, Iterable<String?> values) {
  final words = _fold(query).split(RegExp(r'\s+')).where((w) => w.isNotEmpty);
  if (words.isEmpty) return true;
  final text = _fold(values.whereType<String>().join(' '));
  return words.every(text.contains);
}
