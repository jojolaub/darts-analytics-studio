/// Workspace 3: Gesamtstats (Tour-wide Doubles Hit% BarChart, Leg-Length
/// Distribution TV vs. Floor BarChart, Season Trends, and High Checkouts 100+).
library;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../data/studio_repository.dart';
import '../theme.dart';
import '../widgets/cockpit_widgets.dart';
import '../widgets/formula_sheet.dart';

class GesamtstatsView extends StatelessWidget {
  const GesamtstatsView({super.key, required this.bundle});
  final StudioBundle bundle;

  @override
  Widget build(BuildContext context) {
    final kpis = bundle.mapOf('global_tour_kpis');
    final doubles = bundle.listOf('global_doubles');
    final legLengths = bundle.listOf('global_leg_lengths');
    final checkouts = bundle.listOf('global_checkouts');

    final top10Doubles = doubles.take(10).toList();
    final tvLegs = legLengths.where((r) => r['stage'] == 'tv').toList();

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        SectionHeader(
          kicker: '100 % Echte PDC-Tourdaten',
          title: 'Gesamtstats: Doppelfelder, Leg-Längen & High-Checkouts',
          subtitle:
              'Tourweite Auswertung über 7,6 Mio.+ Aufnahmen – Doppelfelder, TV-Leg-Längenverteilung und 100+-Finishes.',
          onShowFormulas: () => showFormulaSheet(
            context,
            title: 'Gesamtstats',
            entries: StudioFormulas.gesamtstats,
          ),
        ),
        const SizedBox(height: 12),

        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            SizedBox(
              width: 165,
              child: HeroKpiCard(
                label: 'Hold / Break',
                value:
                    '${StudioBundle.asDouble(kpis['hold_pct']).toStringAsFixed(1)}%',
                subtitle:
                    'Break: ${StudioBundle.asDouble(kpis['break_pct']).toStringAsFixed(1)}%',
              ),
            ),
            SizedBox(
              width: 165,
              child: HeroKpiCard(
                label: '180er-Rate',
                value:
                    '${StudioBundle.asDouble(kpis['rate_180_pct']).toStringAsFixed(2)}%',
                subtitle:
                    '140+: ${StudioBundle.asDouble(kpis['rate_140_plus_pct']).toStringAsFixed(1)}%',
                accentColor: CockpitColors.accentAmber,
              ),
            ),
            SizedBox(
              width: 165,
              child: HeroKpiCard(
                label: '≤12-Darter',
                value:
                    '${StudioBundle.asDouble(kpis['legs_12_pct']).toStringAsFixed(2)}%',
                subtitle:
                    '≤15-Darter: ${StudioBundle.asDouble(kpis['legs_15_pct']).toStringAsFixed(1)}%',
                accentColor: CockpitColors.accentEmerald,
              ),
            ),
          ],
        ),
        const SizedBox(height: 14),

        if (top10Doubles.isNotEmpty)
          ChartCard(
            title: 'Top 10 Doppelfelder nach Trefferquote (%)',
            subtitle: 'Echte PDC-Trefferquoten je Zielfeld (D8, D4, D16, D20 ...)',
            height: 220,
            child: BarChart(
              BarChartData(
                maxY: 50,
                gridData: const FlGridData(show: true, drawVerticalLine: false),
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
                      reservedSize: 30,
                      getTitlesWidget: (v, _) => Text(
                        '${v.toInt()}%',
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
                      getTitlesWidget: (v, _) {
                        final i = v.toInt();
                        if (i < 0 || i >= top10Doubles.length) {
                          return const SizedBox.shrink();
                        }
                        return Text(
                          StudioBundle.asStr(top10Doubles[i]['target']),
                          style: const TextStyle(
                            fontSize: 10,
                            fontWeight: FontWeight.w700,
                            color: CockpitColors.textSecondary,
                          ),
                        );
                      },
                    ),
                  ),
                ),
                barGroups: [
                  for (int i = 0; i < top10Doubles.length; i++)
                    BarChartGroupData(
                      x: i,
                      barRods: [
                        BarChartRodData(
                          toY: StudioBundle.asDouble(top10Doubles[i]['hit_pct']),
                          width: 16,
                          borderRadius: const BorderRadius.vertical(
                            top: Radius.circular(5),
                          ),
                          color: CockpitColors.accentEmerald,
                        ),
                      ],
                    ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 12),

        if (tvLegs.isNotEmpty)
          ChartCard(
            title: 'TV-Bühne: Leg-Längen-Verteilung (9–23 Darts, Anteil in %)',
            subtitle: 'Peak bei 15 Darts (~21,2%) und 14 Darts (~14,9%)',
            height: 210,
            child: BarChart(
              BarChartData(
                maxY: 25,
                gridData: const FlGridData(show: true, drawVerticalLine: false),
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
                      reservedSize: 30,
                      getTitlesWidget: (v, _) => Text(
                        '${v.toInt()}%',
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
                      getTitlesWidget: (v, _) {
                        final i = v.toInt();
                        if (i < 0 || i >= tvLegs.length || i.isOdd) {
                          return const SizedBox.shrink();
                        }
                        return Text(
                          StudioBundle.asStr(tvLegs[i]['darts_label']),
                          style: const TextStyle(
                            fontSize: 10,
                            color: CockpitColors.textSecondary,
                          ),
                        );
                      },
                    ),
                  ),
                ),
                barGroups: [
                  for (int i = 0; i < tvLegs.length; i++)
                    BarChartGroupData(
                      x: i,
                      barRods: [
                        BarChartRodData(
                          toY: StudioBundle.asDouble(tvLegs[i]['share_pct']),
                          width: 11,
                          borderRadius: const BorderRadius.vertical(
                            top: Radius.circular(4),
                          ),
                          color: CockpitColors.accentSky,
                        ),
                      ],
                    ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 12),

        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'High-Checkouts (100+) – Erfolgsquoten & Standardwege',
                  style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 8),
                for (final c in checkouts.take(15))
                  ListTile(
                    dense: true,
                    contentPadding: EdgeInsets.zero,
                    leading: CircleAvatar(
                      radius: 16,
                      backgroundColor:
                          CockpitColors.accentBlue.withValues(alpha: 0.25),
                      child: Text(
                        '${c['score_left']}',
                        style: const TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w800,
                          color: CockpitColors.accentSky,
                        ),
                      ),
                    ),
                    title: Text(
                      StudioBundle.asStr(c['standard_route']),
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                    subtitle: Text(
                      '${c['checked_out']} / ${c['visits']} Visits',
                      style: const TextStyle(
                        fontSize: 11,
                        color: CockpitColors.textSecondary,
                      ),
                    ),
                    trailing: Text(
                      '${StudioBundle.asDouble(c['checkout_pct']).toStringAsFixed(2)}%',
                      style: const TextStyle(
                        fontWeight: FontWeight.w800,
                        color: CockpitColors.accentEmerald,
                      ),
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
