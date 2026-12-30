import 'package:darts_cockpit/data/studio_repository.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('StudioBundle safely parses lists, maps, and numeric coercions', () {
    final bundle = StudioBundle(
      datasets: {
        'global_tour_kpis': {'est_win_avg': 84.72, 'matches_est': 218500},
        'match_rating_v1': [
          {'player_name': 'Luke Littler', 'match_rating_v1': 79.2},
        ],
      },
      lastUpdated: DateTime(2026, 12, 30),
    );

    expect(bundle.datasetCount, equals(2));
    expect(
      StudioBundle.asDouble(bundle.mapOf('global_tour_kpis')['est_win_avg']),
      closeTo(84.72, 1e-6),
    );
    expect(
      StudioBundle.asInt(bundle.mapOf('global_tour_kpis')['matches_est']),
      equals(218500),
    );
    expect(bundle.listOf('match_rating_v1').first['player_name'], 'Luke Littler');
    expect(bundle.listOf('missing_key'), isEmpty);
  });

  test('StudioRepository resolves non-empty Supabase defaults', () {
    expect(StudioRepository.resolvedUrl, startsWith('https://'));
    expect(StudioRepository.resolvedKey, startsWith('sb_publishable_'));
  });
}
