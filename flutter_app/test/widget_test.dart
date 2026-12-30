import 'package:darts_cockpit/data/studio_filters.dart';
import 'package:darts_cockpit/data/studio_repository.dart';
import 'package:darts_cockpit/data/update_service.dart';
import 'package:darts_cockpit/main.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';

void main() {
  setUpAll(() {
    GoogleFonts.config.allowRuntimeFetching = false;
  });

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
          'matches_played': 45,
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
        {
          'player_name': 'Martin Schindler',
          'world_rank': 11,
          'matches_played': 42,
          'overall_avg': 90.53,
          'scoring_avg_gt170': 96.51,
          'functional_double_pct': 55.7,
          'clutch_func_dbl_pct': 57.47,
          'rating_scoring': 61.5,
          'rating_finishing': 64.3,
          'rating_clutch': 68.7,
          'rating_consistency': 43.1,
          'match_rating_v1': 61.9,
        },
      ],
      'opp_rank_slices': {
        'top8': {
          'match_rating_v1': [
            {
              'player_name': 'Luke Humphries',
              'world_rank': 4,
              'matches_played': 18,
              'overall_avg': 98.1,
              'match_rating_v1': 82.4,
            },
          ],
        },
      },
      'big_game_scores': [
        {
          'name': 'Clayton/Price (WAL)',
          'big_game_score': 92.0,
          'big_game_archetype': 'Unstoppable Elite',
          'tv_win_pct': 85.0,
          'tv_matches': 12,
          'ally_pally_boost_pp': 0.0,
        },
        {
          'name': 'Luke Littler',
          'big_game_score': 88.5,
          'big_game_archetype': 'Unstoppable Elite',
          'tv_win_pct': 78.0,
          'tv_matches': 60,
          'ally_pally_boost_pp': 6.4,
          'woe_vs_pit_top16_pp': 24.5,
          'banana_skin_shock_pct': 8.2,
        },
      ],
      'match_ranking': [
        {
          'player1_name': 'Martin Schindler',
          'player2_name': 'Krzysztof Ratajski',
          'player1_legs': 8,
          'player2_legs': 9,
          'tournament': 'European Championship',
          'stage': 'Quarter-Final',
          'match_date': '2026-01-31',
          'is_major': true,
          'is_televised': true,
          'parity_adj_avg': 92.69,
          'total_180s': 6,
          'match_score': 62.4,
          'score_pure_onboard': 60.7,
          'score_drama_krimi': 65.7,
          'score_multiplicative': 52.0,
          'pillar_suspense': 74.4,
          'pillar_leg_drama': 79.7,
          'pillar_quality': 44.2,
          'pillar_highlights': 8.0,
          'pillar_prestige': 72.0,
        },
      ],
    },
    lastUpdated: null,
  );

  test('UpdateService parses CI BUILD_NUMBER from release notes', () {
    expect(
      UpdateService.parseBuildNumber(
        'Direct Android APK\nBUILD_NUMBER: 42\nMore text',
      ),
      42,
    );
    expect(UpdateService.parseBuildNumber('No marker here'), isNull);
  });

  test('StudioFilters resolves opp_rank_slices and filters players/matches', () {
    const f = StudioFilters(
      maxDisplayRank: 8,
      maxOppRank: 8,
      tournamentScope: 'majors',
      minAvg: 95.0,
      minMatches: 10,
    );
    expect(f.activeCount, 5);

    final sliced = f.resolveOppSlice(sampleBundle, 'match_rating_v1');
    expect(sliced.length, 1);
    expect(sliced.first['player_name'], 'Luke Humphries');

    final filteredPlayers = f.filterPlayers(
      sampleBundle.listOf('match_rating_v1'),
      avgKey: 'overall_avg',
    );
    expect(filteredPlayers.length, 1);
    expect(filteredPlayers.first['player_name'], 'Luke Littler');

    final filteredMatches = f.filterMatches(
      sampleBundle.listOf('match_ranking'),
    );
    expect(filteredMatches.length, 1);
  });

  testWidgets(
      'Overview KPIs jump to workspaces, Big-Game excludes pair teams, and Formulas open',
      (WidgetTester tester) async {
    await tester.binding.setSurfaceSize(const Size(1280, 900));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    await tester.pumpWidget(
      const DartsAnalyticsStudioApp(initialBundle: sampleBundle),
    );
    expect(find.text('DARTS ANALYTICS STUDIO'), findsOneWidget);
    expect(find.text('Darts Analytics Studio – Übersicht'), findsOneWidget);

    // Pair team must NOT appear on Overview KPI card
    expect(find.text('Clayton/Price (WAL)'), findsNothing);

    // Tapping Big-Game KPI card navigates directly to Big-Game view
    final bgCard = find.text('BIG-GAME #1 (SOLO)');
    await tester.ensureVisible(bgCard);
    await tester.tap(bgCard);
    await tester.pumpAndSettle();
    expect(
      find.text('Big-Game Score (BGPS) & Giant-Slayer Quadrant'),
      findsOneWidget,
    );
    expect(find.text('Clayton/Price (WAL)'), findsNothing);
    expect(find.text('Luke Littler'), findsOneWidget);

    // Tapping Formeln opens the mathematical methodology bottom sheet
    final formelnBtn = find.text('Formeln');
    await tester.ensureVisible(formelnBtn);
    await tester.tap(formelnBtn);
    await tester.pumpAndSettle();
    expect(
      find.text('Mathematik & Methodik • Big-Game Intelligence'),
      findsOneWidget,
    );
  });
}
