import 'package:darts_cockpit/main.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';

void main() {
  setUpAll(() {
    GoogleFonts.config.allowRuntimeFetching = false;
  });

  testWidgets('DartsCockpitApp renders setup screen', (WidgetTester tester) async {
    await tester.pumpWidget(const DartsCockpitApp());
    expect(find.text('DARTS COCKPIT'), findsOneWidget);
    expect(find.text('Match starten'), findsOneWidget);
  });
}
