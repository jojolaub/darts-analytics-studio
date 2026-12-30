/// Workspace 5: Match-Ranking (MEQS 0-100) with 4 score architectures,
/// interactive search, Top-10 bar chart, and expandable 5-pillar breakdowns.
library;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../data/studio_repository.dart';
import '../theme.dart';
import '../widgets/cockpit_widgets.dart';

class MatchRankingView extends StatefulWidget {
  const MatchRankingView({super.key, required this.bundle});
  final StudioBundle bundle;

  @override
  State<MatchRankingView> createState() => _MatchRankingViewState();
}

class _MatchRankingViewState extends State<MatchRankingView> {
  String _scoreKey = 'match_score';
  String _search = '';

  static const Map<String, String> _scoreModes = {
    'match_score': 'Balanced MEQS',
    'score_pure_onboard': 'Pure On-Board',
    'score_drama_krimi': 'Drama / GEI',
    'score_multiplicative': 'Multiplicative',
  };

  @override
  Widget build(BuildContext context) {
    final all = widget.bundle.listOf('match_ranking');
    final filtered = all.where((m) {
      if (_search.trim().isEmpty) return true;
      final q = _search.toLowerCase();
      return StudioBundle.asStr(m['player1_name']).toLowerCase().contains(q) ||
          StudioBundle.asStr(m['player2_name']).toLowerCase().contains(q) ||
          StudioBundle.asStr(m['tournament']).toLowerCase().contains(q);
    }).toList()
      ..sort(
        (a, b) => StudioBundle.asDouble(b[_scoreKey])
            .compareTo(StudioBundle.asDouble(a[_scoreKey])),
      );

    final top10 = filtered.take(10).toList();

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const SectionHeader(
          kicker: 'Match Entertainment & Quality Score (MEQS 0–100)',
          title: 'Match-Ranking & 5-Säulen-Analyse',
          subtitle:
              'Vergleicht 4 Score-Architekturen: 5-Säulen-Hybrid, Pure On-Board (ohne Prestige), GEI-Drama und Geometrischen Gatekeeper.',
        ),
        const SizedBox(height: 12),

        // Score Mode Selector + Search
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final e in _scoreModes.entries)
              ChoiceChip(
                label: Text(e.value),
                selected: _scoreKey == e.key,
                onSelected: (_) => setState(() => _scoreKey = e.key),
              ),
          ],
        ),
        const SizedBox(height: 10),
        TextField(
          decoration: const InputDecoration(
            hintText: 'Suche nach Spieler oder Turnier...',
            prefixIcon: Icon(Icons.search),
            border: OutlineInputBorder(),
            isDense: true,
          ),
          onChanged: (v) => setState(() => _search = v),
        ),
        const SizedBox(height: 14),

        if (top10.isNotEmpty)
          ChartCard(
            title: 'Top 10 Matches – ${_scoreModes[_scoreKey]}',
            height: 210,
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
                      reservedSize: 28,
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
                      getTitlesWidget: (v, _) => Text(
                        '#${v.toInt() + 1}',
                        style: const TextStyle(
                          fontSize: 10,
                          color: CockpitColors.textSecondary,
                        ),
                      ),
                    ),
                  ),
                ),
                barGroups: [
                  for (int i = 0; i < top10.length; i++)
                    BarChartGroupData(
                      x: i,
                      barRods: [
                        BarChartRodData(
                          toY: StudioBundle.asDouble(top10[i][_scoreKey]),
                          width: 16,
                          borderRadius: const BorderRadius.vertical(
                            top: Radius.circular(5),
                          ),
                          color: i == 0
                              ? CockpitColors.accentAmber
                              : CockpitColors.accentSky,
                        ),
                      ],
                    ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 12),

        // Expandable Match Cards with 5-Pillar breakdown
        for (int i = 0; i < filtered.length; i++)
          Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: ExpansionTile(
              tilePadding:
                  const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
              childrenPadding: const EdgeInsets.fromLTRB(14, 0, 14, 14),
              leading: CircleAvatar(
                radius: 16,
                backgroundColor:
                    CockpitColors.accentBlue.withValues(alpha: 0.25),
                child: Text(
                  '${i + 1}',
                  style: const TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                    color: CockpitColors.accentSky,
                  ),
                ),
              ),
              title: Text(
                '${filtered[i]['player1_name']} ${filtered[i]['player1_legs']}:${filtered[i]['player2_legs']} ${filtered[i]['player2_name']}',
                style:
                    const TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
              ),
              subtitle: Text(
                '${filtered[i]['tournament']} • ${filtered[i]['stage']} • ${filtered[i]['match_date']}',
                style: const TextStyle(
                  fontSize: 11,
                  color: CockpitColors.textSecondary,
                ),
              ),
              trailing: Text(
                StudioBundle.asDouble(filtered[i][_scoreKey])
                    .toStringAsFixed(1),
                style: const TextStyle(
                  fontSize: 17,
                  fontWeight: FontWeight.w800,
                  color: CockpitColors.accentSky,
                ),
              ),
              children: [
                Wrap(
                  spacing: 12,
                  runSpacing: 6,
                  children: [
                    Text(
                      'Avg: ${StudioBundle.asDouble(filtered[i]['player1_avg']).toStringAsFixed(1)} vs ${StudioBundle.asDouble(filtered[i]['player2_avg']).toStringAsFixed(1)}',
                      style: const TextStyle(fontSize: 12),
                    ),
                    Text(
                      'Parity-Avg: ${StudioBundle.asDouble(filtered[i]['parity_adj_avg']).toStringAsFixed(1)}',
                      style: const TextStyle(
                        fontSize: 12,
                        color: CockpitColors.accentSky,
                      ),
                    ),
                    Text(
                      'GEI: ${StudioBundle.asDouble(filtered[i]['norm_wp_gei']).toStringAsFixed(2)}',
                      style: const TextStyle(
                        fontSize: 12,
                        color: CockpitColors.accentAmber,
                      ),
                    ),
                    Text(
                      '180s: ${filtered[i]['total_180s'] ?? 0}',
                      style: const TextStyle(fontSize: 12),
                    ),
                    Text(
                      'High CO: ${filtered[i]['highest_checkout'] ?? '—'}',
                      style: const TextStyle(fontSize: 12),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                PillarBar(
                  label: '1. Spannung & Match-Verlauf (35%)',
                  value: StudioBundle.asDouble(filtered[i]['pillar_suspense']),
                  color: CockpitColors.accentSky,
                ),
                PillarBar(
                  label: '2. Leg-zu-Leg-Intensität (20%)',
                  value: StudioBundle.asDouble(filtered[i]['pillar_leg_drama']),
                  color: CockpitColors.accentEmerald,
                ),
                PillarBar(
                  label: '3. Spielniveau & Parity (20%)',
                  value: StudioBundle.asDouble(filtered[i]['pillar_quality']),
                  color: CockpitColors.accentBlue,
                ),
                PillarBar(
                  label: '4. Highlights & Clutch-Finishes (10%)',
                  value:
                      StudioBundle.asDouble(filtered[i]['pillar_highlights']),
                  color: CockpitColors.accentAmber,
                ),
                PillarBar(
                  label: '5. Bühnen-Prestige (15%)',
                  value: StudioBundle.asDouble(filtered[i]['pillar_prestige']),
                  color: CockpitColors.accentRose,
                ),
              ],
            ),
          ),
      ],
    );
  }
}
