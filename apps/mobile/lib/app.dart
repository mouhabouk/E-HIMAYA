import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/a11y/alert_cues.dart';
import 'core/routing/app_router.dart';
import 'core/settings/settings_controller.dart';
import 'core/ui/components.dart';
import 'core/ui/environment_strip.dart';
import 'core/ui/messenger.dart';
import 'core/ui/theme.dart';
import 'features/admin/app_features.dart';
import 'features/admin/data_sync.dart';
import 'l10n/app_localizations.dart';

class EHimayaApp extends ConsumerWidget {
  const EHimayaApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final settings = ref.watch(settingsProvider);
    final router = ref.watch(routerProvider);
    return MaterialApp.router(
      onGenerateTitle: (context) => AppLocalizations.of(context).appTitle,
      debugShowCheckedModeBanner: false,
      locale: settings.locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: AppLocalizations.localizationsDelegates,
      theme: buildTheme(Brightness.light, settings.palette),
      darkTheme: buildTheme(Brightness.dark, settings.palette),
      themeMode: settings.themeMode,
      routerConfig: router,
      builder: (context, child) => BrandFrame(
        palette: settings.palette,
        child: ScreenFlash(
          child: AppFeaturesRefresher(
            child: DataSyncFollower(
              child: EnvironmentStrip(child: child ?? const SizedBox.shrink()),
            ),
          ),
        ),
      ),
      scaffoldMessengerKey: rootMessengerKey,
    );
  }
}
