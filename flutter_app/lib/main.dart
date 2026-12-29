import 'package:flutter/material.dart';

import 'data/supabase_service.dart';
import 'ui/screens/setup_screen.dart';
import 'ui/theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await SupabaseDartsService.instance.initialize();
  runApp(const DartsCockpitApp());
}

class DartsCockpitApp extends StatelessWidget {
  const DartsCockpitApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Darts Cockpit',
      debugShowCheckedModeBanner: false,
      theme: buildCockpitTheme(),
      home: const SetupScreen(),
    );
  }
}
