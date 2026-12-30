import 'package:darts_cockpit/data/studio_repository.dart';
import 'package:darts_cockpit/main.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';

void main() {
  setUpAll(() {
    GoogleFonts.config.allowRuntimeFetching = false;
  });

  testWidgets('DartsAnalyticsStudioApp renders all workspaces without playing UI',
      (WidgetTester tester) async {
    const sampleBundle = StudioBundle(
      datasets: {
        'global_tour_kpis': {
          'est_win_avg': 84.72,
          'matches_est': 218500,
          'dbl_pct': 37.43,
        },
        'match_rating_v1': [
          {
            'player_name': 'Luke Littler',
            'world_rank': 1,
            'overall_avg': 96.25,
            'scoring_avg_gt170': 107.16,
            'functional_double_pct': 56.95,
            'clutch_func_dbl_pct': 59.85,
            'rating_scoring': 91.9,
            'rating_finishing': 67.4,
            'rating_clutch': 74.6,
            'rating_consistency': 73.4,
            'match_rating_v1': 79.2,
          },
        ],
        'match_ranking': [
          {
            'player1_name': 'Luke Humphries',
            'player2_name': 'Joe Cullen',
            'player1_legs': 11,
            'player2_legs': 10,
            'tournament': 'World Championship',
            'stage': 'Last 16',
            'match_date': '2023-12-30',
            'parity_adj_avg': 98.89,
            'total_180s': 7,
            'match_score': 83.3,
          },
        ],
      },
      lastUpdated: null,
    );

    await tester.pumpWidget(
      const DartsAnalyticsStudioApp(initialBundle: sampleBundle),
    );
    expect(find.text('DARTS ANALYTICS STUDIO'), findsOneWidget);
    expect(find.text('Darts Analytics Studio – Übersicht'), findsOneWidget);
    expect(find.text('Luke Littler'), findsOneWidget);
  });
}
