import 'package:flutter/material.dart';

import 'data/studio_repository.dart';
import 'ui/studio_shell.dart';
import 'ui/theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await StudioRepository.instance.initialize();
  runApp(const DartsAnalyticsStudioApp());
}

class DartsAnalyticsStudioApp extends StatelessWidget {
  const DartsAnalyticsStudioApp({super.key, this.initialBundle});
  final StudioBundle? initialBundle;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Darts Analytics Studio',
      debugShowCheckedModeBanner: false,
      theme: buildCockpitTheme(),
      home: StudioShell(initialBundle: initialBundle),
    );
  }
}
