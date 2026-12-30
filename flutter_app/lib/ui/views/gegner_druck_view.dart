/// Workspace 7: Gegner & Druck (Opponent Over-/Underperformance, Functional vs.
/// Classical Double%, Pressure Checkout Swing, and Punish Score 0–100) with
/// exact precomputed opponent-rank slices (Top 8 / Top 16 / Top 32) and math sheet.
library;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../data/studio_filters.dart';
import '../../data/studio_repository.dart';
import '../theme.dart';
import '../widgets/cockpit_widgets.dart';
import '../widgets/formula_sheet.dart';

class GegnerDruckView extends StatefulWidget {
  const GegnerDruckView({
    super.key,
    required this.bundle,
    required this.filters,
    this.initialTab = 0,
  });

  final StudioBundle bundle;
  final StudioFilters filters;
  final int initialTab;

  @override
  State<GegnerDruckView> createState() => _GegnerDruckViewState();
}

class _GegnerDruckViewState extends State<GegnerDruckView> {
  late int _tab;

  @override
  void initState() {
    super.initState();
    _tab = widget.initialTab;
  }

  @override
  void didUpdateWidget(covariant GegnerDruckView oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.initialTab != oldWidget.initialTab) {
      _tab = widget.initialTab;
    }
  }

  @override
  Widget build(BuildContext context) {
    final oppTag = widget.filters.maxOppRank != null
        ? ' • Gegner Top ${widget.filters.maxOppRank}'
        : '';

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        SectionHeader(
          kicker: 'Psychologie & Kontext-Metriken (Stufe 1 & 2)$oppTag',
          title: 'Gegner-Effekt, Functional Double, Druck & Punish',
          subtitle:
              'Nutze den Filter-Button oben rechts, um gezielt gegen Top-8-, Top-16- oder Top-32-Gegner auszuwerten.',
          onShowFormulas: () => showFormulaSheet(
            context,
            title: 'Gegner & Druck',
            entries: StudioFormulas.gegnerDruck,
          ),
        ),
        const SizedBox(height: 10),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            ChoiceChip(
              label: const Text('Gegner-Effekt'),
              selected: _tab == 0,
              onSelected: (_) => setState(() => _tab = 0),
            ),
            ChoiceChip(
              label: const Text('Functional Double'),
              selected: _tab == 1,
              onSelected: (_) => setState(() => _tab = 1),
            ),
            ChoiceChip(
              label: const Text('Druck-Swing'),
              selected: _tab == 2,
              onSelected: (_) => setState(() => _tab = 2),
            ),
            ChoiceChip(
              label: const Text('Punish-Score'),
              selected: _tab == 3,
              onSelected: (_) => setState(() => _tab = 3),
            ),
          ],
        ),
        const SizedBox(height: 14),
        if (_tab == 0) _buildOpponentEffect(),
        if (_tab == 1) _buildFunctionalDouble(),
        if (_tab == 2) _buildPressureCheckout(),
        if (_tab == 3) _buildPunishScore(),
      ],
    );
  }

  Widget _buildOpponentEffect() {
    final rows = widget.filters.filterPlayers(
      widget.filters.resolveOppSlice(widget.bundle, 'opponent_effect'),
    );
    final top10 = rows.take(10).toList();
    return Column(
      children: [
        if (top10.isNotEmpty)
          ChartCard(
            title: 'Gegner-Average-Delta gegen Spieler A (Top 10 Suppressors)',
            subtitle:
                'Negatives Delta = Gegner spielt unterhalb seiner eigenen Baseline (ohne Selbst-Leakage)',
            height: 210,
            child: BarChart(
              BarChartData(
                minY: -6,
                maxY: 6,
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
                      reservedSize: 28,
                      getTitlesWidget: (v, _) {
                        final i = v.toInt();
                        if (i < 0 || i >= top10.length) {
                          return const SizedBox.shrink();
                        }
                        final s = StudioBundle.asStr(top10[i]['player_name'])
                            .split(' ')
                            .last;
                        return Text(
                          s.length > 7 ? s.substring(0, 7) : s,
                          style: const TextStyle(
                            fontSize: 9,
                            color: CockpitColors.textSecondary,
                          ),
                        );
                      },
                    ),
                  ),
                ),
                barGroups: [
                  for (int i = 0; i < top10.length; i++)
                    BarChartGroupData(
                      x: i,
                      barRods: [
                        BarChartRodData(
                          toY: StudioBundle.asDouble(top10[i]['avg_delta_pts'])
                              .clamp(-6.0, 6.0),
                          width: 14,
                          color: StudioBundle.asDouble(
                                    top10[i]['avg_delta_pts'],
                                  ) <=
                                  0
                              ? CockpitColors.accentEmerald
                              : CockpitColors.accentRose,
                        ),
                      ],
                    ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 10),
        for (final r in rows)
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              dense: true,
              title: Text(
                '${StudioBundle.asStr(r['player_name'])} (#${r['world_rank']})',
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              subtitle: Text(
                'Gegner-Avg: ${StudioBundle.asDouble(r['opp_avg_vs_player']).toStringAsFixed(2)} vs Baseline ${StudioBundle.asDouble(r['opp_baseline_avg']).toStringAsFixed(2)} • Quotient ${StudioBundle.asDouble(r['over_under_quotient']).toStringAsFixed(4)}',
                style: const TextStyle(
                  fontSize: 11,
                  color: CockpitColors.textSecondary,
                ),
              ),
              trailing: Text(
                '${StudioBundle.asDouble(r['avg_delta_pts']) >= 0 ? '+' : ''}${StudioBundle.asDouble(r['avg_delta_pts']).toStringAsFixed(2)}',
                style: TextStyle(
                  fontWeight: FontWeight.w800,
                  color: StudioBundle.asDouble(r['avg_delta_pts']) <= 0
                      ? CockpitColors.accentEmerald
                      : CockpitColors.accentRose,
                ),
              ),
            ),
          ),
      ],
    );
  }

  Widget _buildFunctionalDouble() {
    final rows = widget.filters.filterPlayers(
      widget.filters.resolveOppSlice(widget.bundle, 'functional_double'),
    );
    final top8 = rows.take(8).toList();
    return Column(
      children: [
        if (top8.isNotEmpty)
          ChartCard(
            title: 'Functional Double% (Cyan) vs. Classical Double% (Blau)',
            subtitle:
                'Abschlussquote pro Aufnahme mit Doppelchance vs. pro geworfenem Doppel-Dart',
            height: 220,
            child: BarChart(
              BarChartData(
                maxY: 75,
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
                      reservedSize: 28,
                      getTitlesWidget: (v, _) {
                        final i = v.toInt();
                        if (i < 0 || i >= top8.length) {
                          return const SizedBox.shrink();
                        }
                        final s = StudioBundle.asStr(top8[i]['player_name'])
                            .split(' ')
                            .last;
                        return Text(
                          s.length > 7 ? s.substring(0, 7) : s,
                          style: const TextStyle(
                            fontSize: 9,
                            color: CockpitColors.textSecondary,
                          ),
                        );
                      },
                    ),
                  ),
                ),
                barGroups: [
                  for (int i = 0; i < top8.length; i++)
                    BarChartGroupData(
                      x: i,
                      barsSpace: 3,
                      barRods: [
                        BarChartRodData(
                          toY: StudioBundle.asDouble(
                            top8[i]['functional_double_pct'],
                          ),
                          width: 9,
                          color: CockpitColors.accentSky,
                        ),
                        BarChartRodData(
                          toY: StudioBundle.asDouble(
                            top8[i]['classic_double_pct'],
                          ),
                          width: 9,
                          color: CockpitColors.accentBlue,
                        ),
                      ],
                    ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 10),
        for (final r in rows)
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              dense: true,
              title: Text(
                '${StudioBundle.asStr(r['player_name'])} (#${r['world_rank']})',
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              subtitle: Text(
                'Classical: ${StudioBundle.asDouble(r['classic_double_pct']).toStringAsFixed(1)}% • Diff: +${StudioBundle.asDouble(r['functional_vs_classic_pp']).toStringAsFixed(1)} pp • ${r['checkouts']}/${r['double_visits']} Visits',
                style: const TextStyle(
                  fontSize: 11,
                  color: CockpitColors.textSecondary,
                ),
              ),
              trailing: Text(
                '${StudioBundle.asDouble(r['functional_double_pct']).toStringAsFixed(1)}%',
                style: const TextStyle(
                  fontWeight: FontWeight.w800,
                  color: CockpitColors.accentSky,
                ),
              ),
            ),
          ),
      ],
    );
  }

  Widget _buildPressureCheckout() {
    final rows = widget.filters.filterPlayers(
      widget.filters.resolveOppSlice(widget.bundle, 'pressure_checkout'),
    );
    return Column(
      children: [
        for (final r in rows)
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              dense: true,
              title: Text(
                '${StudioBundle.asStr(r['player_name'])} (#${r['world_rank']})',
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              subtitle: Text(
                'Unter Druck (<60): ${StudioBundle.asDouble(r['func_dbl_pressure_pct']).toStringAsFixed(1)}% • Ohne Druck: ${StudioBundle.asDouble(r['func_dbl_no_pressure_pct']).toStringAsFixed(1)}%',
                style: const TextStyle(
                  fontSize: 11,
                  color: CockpitColors.textSecondary,
                ),
              ),
              trailing: Text(
                '${StudioBundle.asDouble(r['pressure_swing_pp']) >= 0 ? '+' : ''}${StudioBundle.asDouble(r['pressure_swing_pp']).toStringAsFixed(1)} pp',
                style: TextStyle(
                  fontWeight: FontWeight.w800,
                  color: StudioBundle.asDouble(r['pressure_swing_pp']) >= 0
                      ? CockpitColors.accentEmerald
                      : CockpitColors.accentRose,
                ),
              ),
            ),
          ),
      ],
    );
  }

  Widget _buildPunishScore() {
    final rows = widget.filters.filterPlayers(
      widget.filters.resolveOppSlice(widget.bundle, 'punish_missed_double'),
    );
    return Column(
      children: [
        for (final r in rows)
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              dense: true,
              title: Text(
                '${StudioBundle.asStr(r['player_name'])} (#${r['world_rank']})',
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              subtitle: Text(
                'Punish CO: ${StudioBundle.asDouble(r['punish_finish_rate_pct']).toStringAsFixed(1)}% vs xCO ${StudioBundle.asDouble(r['expected_finish_rate_pct']).toStringAsFixed(1)}% (Δ ${StudioBundle.asDouble(r['punish_xco_delta_pp']) >= 0 ? '+' : ''}${StudioBundle.asDouble(r['punish_xco_delta_pp']).toStringAsFixed(1)} pp)',
                style: const TextStyle(
                  fontSize: 11,
                  color: CockpitColors.textSecondary,
                ),
              ),
              trailing: Chip(
                label: Text(
                  StudioBundle.asDouble(r['punish_score']).toStringAsFixed(1),
                  style: const TextStyle(
                    fontWeight: FontWeight.w800,
                    color: CockpitColors.accentAmber,
                  ),
                ),
                backgroundColor:
                    CockpitColors.accentAmber.withValues(alpha: 0.16),
                side: BorderSide.none,
              ),
            ),
          ),
      ],
    );
  }
}
