/// Workspace 8: PDC Open Data (Empirical Checkout Curve 2–170 LineChart &
/// PDC Order of Merit Top 64).
library;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../data/studio_filters.dart';
import '../../data/studio_repository.dart';
import '../theme.dart';
import '../widgets/cockpit_widgets.dart';
import '../widgets/formula_sheet.dart';

class PdcOpenView extends StatelessWidget {
  const PdcOpenView({
    super.key,
    required this.bundle,
    required this.filters,
  });

  final StudioBundle bundle;
  final StudioFilters filters;

  @override
  Widget build(BuildContext context) {
    final curve = bundle.listOf('open_checkout_curve');
    final oomAll = bundle.listOf('open_order_of_merit');
    final oom = filters.maxDisplayRank == null
        ? oomAll
        : oomAll
            .where((p) => StudioBundle.asInt(p['rank'], 999) <= filters.maxDisplayRank!)
            .toList();

    final spots = curve
        .map(
          (r) => FlSpot(
            StudioBundle.asDouble(r['score']),
            StudioBundle.asDouble(r['checkout_pct']),
          ),
        )
        .toList();

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        SectionHeader(
          kicker: 'PDC Open Data • Empirische Wahrscheinlichkeiten',
          title: 'Empirische Checkout-Kurve (2–170) & Order of Merit',
          subtitle:
              'Echte PDC-Abschlusswahrscheinlichkeit je Restscore (inkl. Zacken bei D16/D20/D8 und Nullstellen an den 7 Bogey-Zahlen).',
          onShowFormulas: () => showFormulaSheet(
            context,
            title: 'PDC Open Data',
            entries: StudioFormulas.pdcOpen,
          ),
        ),
        const SizedBox(height: 14),

        if (spots.isNotEmpty)
          ChartCard(
            title: 'Empirische Checkout-Quote (%) nach Restscore (2–170)',
            subtitle:
                'D16 (32): 68,2% • D20 (40): 66,1% • 170 (Big Fish): 2,11%',
            height: 250,
            child: LineChart(
              LineChartData(
                minX: 2,
                maxX: 170,
                minY: 0,
                maxY: 75,
                gridData: const FlGridData(show: true),
                borderData: FlBorderData(
                  show: true,
                  border: Border.all(color: CockpitColors.borderSubtle),
                ),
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
                      interval: 30,
                      getTitlesWidget: (v, _) => Text(
                        '${v.toInt()}',
                        style: const TextStyle(
                          fontSize: 10,
                          color: CockpitColors.textMuted,
                        ),
                      ),
                    ),
                  ),
                ),
                lineBarsData: [
                  LineChartBarData(
                    spots: spots,
                    isCurved: false,
                    barWidth: 2,
                    color: CockpitColors.accentSky,
                    dotData: const FlDotData(show: false),
                    belowBarData: BarAreaData(
                      show: true,
                      color: CockpitColors.accentSky.withValues(alpha: 0.14),
                    ),
                  ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 14),

        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'PDC Order of Merit (Top 64)',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 8),
                for (final p in oom)
                  ListTile(
                    dense: true,
                    contentPadding: EdgeInsets.zero,
                    leading: CircleAvatar(
                      radius: 14,
                      backgroundColor:
                          CockpitColors.bgSurfaceElevated,
                      child: Text(
                        '${p['rank']}',
                        style: const TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                    title: Text(
                      StudioBundle.asStr(p['name']),
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                    trailing: Text(
                      '£${StudioBundle.asInt(p['prize_money'])}',
                      style: const TextStyle(
                        fontWeight: FontWeight.w700,
                        color: CockpitColors.accentAmber,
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
