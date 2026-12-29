import 'package:darts_cockpit/main.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('DartsCockpitApp renders setup screen', (WidgetTester tester) async {
    await tester.pumpWidget(const DartsCockpitApp());
    expect(find.text('DARTS COCKPIT'), findsOneWidget);
    expect(find.text('Match starten'), findsOneWidget);
  });
}
