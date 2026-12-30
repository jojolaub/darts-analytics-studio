/// Global and workspace filter model for Darts Analytics Studio.
///
/// Mirrors the Streamlit sidebar filters (`maxDisplayRank`, `maxOppRank`,
/// `tournamentScope`, `minAvg`, `minMatches`) and resolves exact precomputed
/// opponent-rank slices (`top8`, `top16`, `top32`) from Supabase snapshots.
library;

import 'studio_repository.dart';

class StudioFilters {
  const StudioFilters({
    this.maxDisplayRank,
    this.maxOppRank,
    this.tournamentScope = 'all',
    this.minAvg = 0.0,
    this.minMatches = 0,
  });

  /// Maximum PDC Order of Merit rank to display (e.g. 8, 16, 20, 32, 64).
  final int? maxDisplayRank;

  /// Opponent rank filter for Druck/Gegner/Rating (`null`, 8, 16, 32).
  final int? maxOppRank;

  /// Tournament filter: `'all'`, `'majors'`, `'tv'`, or `'floor'`.
  final String tournamentScope;

  /// Minimum 3-Dart-Average filter (0.0 disables).
  final double minAvg;

  /// Minimum match count filter (0 disables).
  final int minMatches;

  static const StudioFilters defaults = StudioFilters();

  bool get hasActiveFilters => activeCount > 0;

  int get activeCount {
    int count = 0;
    if (maxDisplayRank != null) count++;
    if (maxOppRank != null) count++;
    if (tournamentScope != 'all') count++;
    if (minAvg > 0) count++;
    if (minMatches > 0) count++;
    return count;
  }

  List<String> get activeLabels {
    final List<String> labels = [];
    if (maxDisplayRank != null) labels.add('Spieler: Top $maxDisplayRank');
    if (maxOppRank != null) labels.add('Gegner: Top $maxOppRank');
    if (tournamentScope == 'majors') labels.add('Nur Majors');
    if (tournamentScope == 'tv') labels.add('Nur TV');
    if (tournamentScope == 'floor') labels.add('Nur Floor');
    if (minAvg > 0) labels.add('Avg ≥ ${minAvg.toStringAsFixed(0)}');
    if (minMatches > 0) labels.add('≥ $minMatches Matches');
    return labels;
  }

  StudioFilters copyWith({
    int? maxDisplayRank,
    bool clearDisplayRank = false,
    int? maxOppRank,
    bool clearOppRank = false,
    String? tournamentScope,
    double? minAvg,
    int? minMatches,
  }) {
    return StudioFilters(
      maxDisplayRank:
          clearDisplayRank ? null : (maxDisplayRank ?? this.maxDisplayRank),
      maxOppRank: clearOppRank ? null : (maxOppRank ?? this.maxOppRank),
      tournamentScope: tournamentScope ?? this.tournamentScope,
      minAvg: minAvg ?? this.minAvg,
      minMatches: minMatches ?? this.minMatches,
    );
  }

  /// Resolves a dataset from `opp_rank_slices` when `maxOppRank` is active
  /// (`top8`, `top16`, `top32`), falling back to the full dataset.
  List<Map<String, dynamic>> resolveOppSlice(
    StudioBundle bundle,
    String datasetKey,
  ) {
    if (maxOppRank != null) {
      final slices = bundle.mapOf('opp_rank_slices');
      final sliceKey = 'top$maxOppRank';
      final rawSlice = slices[sliceKey];
      if (rawSlice is Map) {
        final rawList = rawSlice[datasetKey];
        if (rawList is List) {
          return rawList
              .map((e) => Map<String, dynamic>.from(e as Map))
              .toList();
        }
      }
    }
    return bundle.listOf(datasetKey);
  }

  /// Applies `maxDisplayRank`, `minMatches`, and optional `minAvg` to player rows.
  List<Map<String, dynamic>> filterPlayers(
    List<Map<String, dynamic>> rows, {
    String rankKey = 'world_rank',
    String matchesKey = 'matches_played',
    String? avgKey,
  }) {
    return rows.where((r) {
      if (maxDisplayRank != null) {
        final rank = StudioBundle.asInt(r[rankKey], 999);
        if (rank <= 0 || rank > maxDisplayRank!) return false;
      }
      if (minMatches > 0) {
        final m = StudioBundle.asInt(r[matchesKey], 0);
        if (m < minMatches) return false;
      }
      if (avgKey != null && minAvg > 0) {
        final avg = StudioBundle.asDouble(r[avgKey], 0.0);
        if (avg < minAvg) return false;
      }
      return true;
    }).toList();
  }

  /// Applies `tournamentScope` to match rows.
  List<Map<String, dynamic>> filterMatches(List<Map<String, dynamic>> rows) {
    if (tournamentScope == 'all') return rows;
    return rows.where((m) {
      final isMajor = m['is_major'] == true;
      final isTv = m['is_televised'] == true;
      return switch (tournamentScope) {
        'majors' => isMajor,
        'tv' => isTv,
        'floor' => !isTv,
        _ => true,
      };
    }).toList();
  }
}
