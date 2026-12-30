/// Workspace 1: Uebersicht (Command Center) with clickable Hero KPIs,
/// Top Match Rating v1 bar chart, Top MEQS Matches, and mathematical formulas.
library;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../data/studio_filters.dart';
import '../../data/studio_repository.dart';
import '../theme.dart';
import '../widgets/cockpit_widgets.dart';
import '../widgets/formula_sheet.dart';

class OverviewView extends StatelessWidget {
  const OverviewView({
    super.key,
    required this.bundle,
    required this.filters,
    required this.onJumpToWorkspace,
  });

  final StudioBundle bundle;
  final StudioFilters filters;
  final void Function(int index, {int? subTab}) onJumpToWorkspace;

  @override
  Widget build(BuildContext context) {
    final tour = bundle.mapOf('global_tour_kpis');
    final ratings = filters.filterPlayers(
      filters.resolveOppSlice(bundle, 'match_rating_v1'),
      avgKey: 'overall_avg',
    );
    final matches = filters.filterMatches(bundle.listOf('match_ranking'));
    final bigGame = bundle
        .listOf('big_game_scores')
        .where((r) => !StudioBundle.asStr(r['name']).contains('/'))
        .where(
          (r) =>
              filters.minMatches <= 0 ||
              StudioBundle.asInt(r['tv_matches']) >= filters.minMatches,
        )
        .toList();
    final punish = filters.filterPlayers(
      filters.resolveOppSlice(bundle, 'punish_missed_double'),
    );

    final topRating = ratings.isNotEmpty ? ratings.first : null;
    final topMatch = matches.isNotEmpty ? matches.first : null;
    final topBg = bigGame.isNotEmpty ? bigGame.first : null;
    final punishEligible = punish
        .where((r) => StudioBundle.asInt(r['matches_played']) >= 10)
        .toList();
    final topPunish = punishEligible.isNotEmpty
        ? punishEligible.first
        : (punish.isNotEmpty ? punish.first : null);

    final top8Ratings = ratings.take(8).toList();
    final oppLabel =
        filters.maxOppRank != null ? ' • Gegner Top ${filters.maxOppRank}' : '';

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        SectionHeader(
          kicker: 'Ebene 1 • Broadcast Telemetry Cockpit',
          title: 'Darts Analytics Studio – Übersicht',
          subtitle:
              'Tippe auf eine KPI-Karte, um direkt in den jeweiligen Analyse-Bereich zu springen.',
          onShowFormulas: () => showFormulaSheet(
            context,
            title: 'Übersicht',
            entries: StudioFormulas.overview,
          ),
        ),
        const SizedBox(height: 14),

        // Clickable Hero KPI Grid
        LayoutBuilder(
          builder: (context, constraints) {
            final int cols = constraints.maxWidth >= 900
                ? 5
                : (constraints.maxWidth >= 560 ? 3 : 2);
            return GridView.count(
              crossAxisCount: cols,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              mainAxisSpacing: 10,
              crossAxisSpacing: 10,
              childAspectRatio: 1.50,
              children: [
                HeroKpiCard(
                  label: 'PDC Tour Avg',
                  value: StudioBundle.asDouble(tour['est_win_avg'])
                      .toStringAsFixed(2),
                  subtitle:
                      '${StudioBundle.asInt(tour['matches_est'])} Matches • D% ${StudioBundle.asDouble(tour['dbl_pct']).toStringAsFixed(1)}%',
                  onTap: () => onJumpToWorkspace(2),
                ),
                HeroKpiCard(
                  label: 'Top Match Rating v1',
                  value: topRating == null
                      ? '—'
                      : StudioBundle.asDouble(topRating['match_rating_v1'])
                          .toStringAsFixed(1),
                  subtitle: topRating == null
                      ? null
                      : StudioBundle.asStr(topRating['player_name']),
                  accentColor: CockpitColors.accentEmerald,
                  onTap: () => onJumpToWorkspace(5),
                ),
                HeroKpiCard(
                  label: 'Top MEQS Match',
                  value: topMatch == null
                      ? '—'
                      : StudioBundle.asDouble(topMatch['match_score'])
                          .toStringAsFixed(1),
                  subtitle: topMatch == null
                      ? null
                      : '${topMatch['player1_name']} vs ${topMatch['player2_name']}',
                  accentColor: CockpitColors.accentAmber,
                  onTap: () => onJumpToWorkspace(4),
                ),
                HeroKpiCard(
                  label: 'Big-Game #1 (Solo)',
                  value: topBg == null
                      ? '—'
                      : StudioBundle.asDouble(topBg['big_game_score'])
                          .toStringAsFixed(1),
                  subtitle:
                      topBg == null ? null : StudioBundle.asStr(topBg['name']),
                  onTap: () => onJumpToWorkspace(3),
                ),
                HeroKpiCard(
                  label: 'Top Punish-Score',
                  value: topPunish == null
                      ? '—'
                      : StudioBundle.asDouble(topPunish['punish_score'])
                          .toStringAsFixed(1),
                  subtitle: topPunish == null
                      ? null
                      : StudioBundle.asStr(topPunish['player_name']),
                  accentColor: CockpitColors.accentRose,
                  onTap: () => onJumpToWorkspace(6, subTab: 3),
                ),
              ],
            );
          },
        ),
        const SizedBox(height: 16),

        // Top 8 Match Rating Bar Chart
        if (top8Ratings.isNotEmpty)
          ChartCard(
            title: 'Top 8 Spieler – Match Rating v1 (0–100)$oppLabel',
            subtitle:
                '4 gewichtete Säulen: 40% Scoring (>170) • 30% Functional Double • 20% Clutch • 10% Konstanz',
            height: 230,
            child: BarChart(
              BarChartData(
                maxY: 100,
                gridData: const FlGridData(
                  show: true,
                  drawVerticalLine: false,
                  horizontalInterval: 25,
                ),
                borderData: FlBorderData(show: false),
                titlesData: FlTitlesData(
                  topTitles: const AxisTitles(
                    sideTitles: SideTitles(showTitles: false),
                  ),
                  rightTitles: const AxisTitles(
                    sideTitles: SideTitles(showTitles: false),
                  ),
                  leftTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 32,
                      interval: 25,
                      getTitlesWidget: (v, _) => Text(
                        '${v.toInt()}',
                        style: const TextStyle(
                          fontSize: 10,
                          color: CockpitColors.textMuted,
                        ),
                      ),
                    ),
                  ),
                  bottomTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 32,
                      getTitlesWidget: (v, _) {
                        final idx = v.toInt();
                        if (idx < 0 || idx >= top8Ratings.length) {
                          return const SizedBox.shrink();
                        }
                        final full = StudioBundle.asStr(
                          top8Ratings[idx]['player_name'],
                        );
                        final short = full.split(' ').last;
                        return Padding(
                          padding: const EdgeInsets.only(top: 6),
                          child: Text(
                            short.length > 9 ? short.substring(0, 9) : short,
                            style: const TextStyle(
                              fontSize: 10,
                              color: CockpitColors.textSecondary,
                            ),
                          ),
                        );
                      },
                    ),
                  ),
                ),
                barGroups: [
                  for (int i = 0; i < top8Ratings.length; i++)
                    BarChartGroupData(
                      x: i,
                      barRods: [
                        BarChartRodData(
                          toY: StudioBundle.asDouble(
                            top8Ratings[i]['match_rating_v1'],
                          ),
                          width: 18,
                          borderRadius: const BorderRadius.vertical(
                            top: Radius.circular(6),
                          ),
                          gradient: const LinearGradient(
                            begin: Alignment.bottomCenter,
                            end: Alignment.topCenter,
                            colors: [
                              CockpitColors.accentBlue,
                              CockpitColors.accentSky,
                            ],
                          ),
                        ),
                      ],
                    ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 14),

        // Quick-Jump Top 5 MEQS Matches
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text(
                      'Top 5 Matches (MEQS 0–100)',
                      style:
                          TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
                    ),
                    TextButton(
                      onPressed: () => onJumpToWorkspace(4),
                      child: const Text('Alle Matches →'),
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                for (final m in matches.take(5))
                  ListTile(
                    dense: true,
                    contentPadding: EdgeInsets.zero,
                    onTap: () => onJumpToWorkspace(4),
                    title: Text(
                      '${m['player1_name']} ${m['player1_legs']}:${m['player2_legs']} ${m['player2_name']}',
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                    subtitle: Text(
                      '${m['tournament']} (${m['stage']}) • Parity-Avg ${StudioBundle.asDouble(m['parity_adj_avg']).toStringAsFixed(1)} • 180s: ${m['total_180s'] ?? 0}',
                      style: const TextStyle(
                        fontSize: 11,
                        color: CockpitColors.textSecondary,
                      ),
                    ),
                    trailing: Chip(
                      label: Text(
                        StudioBundle.asDouble(m['match_score'])
                            .toStringAsFixed(1),
                        style: const TextStyle(
                          fontWeight: FontWeight.w800,
                          color: CockpitColors.accentSky,
                        ),
                      ),
                      backgroundColor:
                          CockpitColors.accentSky.withValues(alpha: 0.14),
                      side: BorderSide.none,
                    ),
                  ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
