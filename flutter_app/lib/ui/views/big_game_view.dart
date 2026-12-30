/// Workspace 4: Big-Game Intelligence (Solo-Only BGPS, Giant-Slayer vs.
/// Banana-Skin Scatter Quadrant, and Ally Pally Boost).
library;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../data/studio_filters.dart';
import '../../data/studio_repository.dart';
import '../theme.dart';
import '../widgets/cockpit_widgets.dart';
import '../widgets/formula_sheet.dart';

class BigGameView extends StatelessWidget {
  const BigGameView({
    super.key,
    required this.bundle,
    required this.filters,
  });

  final StudioBundle bundle;
  final StudioFilters filters;

  Color _archetypeColor(String archetype) {
    if (archetype.contains('Unstoppable')) return CockpitColors.accentSky;
    if (archetype.contains('Giant-Slayer')) return CockpitColors.accentEmerald;
    if (archetype.contains('Flat-Track')) return CockpitColors.accentAmber;
    return CockpitColors.accentRose;
  }

  @override
  Widget build(BuildContext context) {
    // Strictly exclude pair / World Cup teams containing '/' (Solo-only).
    final rows = bundle
        .listOf('big_game_scores')
        .where((r) => !StudioBundle.asStr(r['name']).contains('/'))
        .where(
          (r) =>
              filters.minMatches <= 0 ||
              StudioBundle.asInt(r['tv_matches']) >= filters.minMatches,
        )
        .toList();

    final scatterRows = rows
        .where(
          (r) =>
              r['woe_vs_pit_top16_pp'] != null &&
              r['banana_skin_shock_pct'] != null,
        )
        .toList();

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        SectionHeader(
          kicker: 'Point-in-Time TV-Intelligenz (Solo-Only • 2015–2026)',
          title: 'Big-Game Score (BGPS) & Giant-Slayer Quadrant',
          subtitle:
              'Nur Einzelspieler (ohne World-Cup-Paare) • X: WoE vs. PiT Top-16 (pp) • Y: Banana-Skin-Schockrate (%).',
          onShowFormulas: () => showFormulaSheet(
            context,
            title: 'Big-Game Intelligence',
            entries: StudioFormulas.bigGame,
          ),
        ),
        const SizedBox(height: 14),

        if (scatterRows.isNotEmpty)
          ChartCard(
            title: 'Giant-Slayer vs. Banana-Skin Quadrant (${rows.length} Solo-Spieler)',
            subtitle:
                'Rechts unten = Elite (schlägt Top-16 & verliert kaum Favoriten-Spiele)',
            height: 260,
            child: ScatterChart(
              ScatterChartData(
                minX: -15,
                maxX: 50,
                minY: 0,
                maxY: 60,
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
                  bottomTitles: AxisTitles(
                    axisNameWidget: const Text(
                      'WoE vs. PiT Top-16 (pp)',
                      style: TextStyle(
                        fontSize: 10,
                        color: CockpitColors.textSecondary,
                      ),
                    ),
                    sideTitles: SideTitles(
                      showTitles: true,
                      interval: 15,
                      getTitlesWidget: (v, _) => Text(
                        '${v.toInt()}',
                        style: const TextStyle(
                          fontSize: 10,
                          color: CockpitColors.textMuted,
                        ),
                      ),
                    ),
                  ),
                  leftTitles: AxisTitles(
                    axisNameWidget: const Text(
                      'Banana-Skin %',
                      style: TextStyle(
                        fontSize: 10,
                        color: CockpitColors.textSecondary,
                      ),
                    ),
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 28,
                      interval: 20,
                      getTitlesWidget: (v, _) => Text(
                        '${v.toInt()}%',
                        style: const TextStyle(
                          fontSize: 10,
                          color: CockpitColors.textMuted,
                        ),
                      ),
                    ),
                  ),
                ),
                scatterSpots: [
                  for (final r in scatterRows)
                    ScatterSpot(
                      StudioBundle.asDouble(r['woe_vs_pit_top16_pp'])
                          .clamp(-14.0, 49.0),
                      StudioBundle.asDouble(r['banana_skin_shock_pct'])
                          .clamp(0.5, 59.0),
                      dotPainter: FlDotCirclePainter(
                        radius: (StudioBundle.asDouble(r['big_game_score']) /
                                15.0)
                            .clamp(4.0, 8.0),
                        color: _archetypeColor(
                          StudioBundle.asStr(r['big_game_archetype']),
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 10),

        const Wrap(
          spacing: 10,
          runSpacing: 6,
          children: [
            _LegendDot('Unstoppable Elite', CockpitColors.accentSky),
            _LegendDot('Giant-Slayer', CockpitColors.accentEmerald),
            _LegendDot('Flat-Track Bully', CockpitColors.accentAmber),
            _LegendDot('Upset-Anfällig', CockpitColors.accentRose),
          ],
        ),
        const SizedBox(height: 14),

        for (int i = 0; i < rows.length; i++)
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              dense: true,
              leading: CircleAvatar(
                radius: 15,
                backgroundColor: _archetypeColor(
                  StudioBundle.asStr(rows[i]['big_game_archetype']),
                ).withValues(alpha: 0.2),
                child: Text(
                  '${i + 1}',
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    color: _archetypeColor(
                      StudioBundle.asStr(rows[i]['big_game_archetype']),
                    ),
                  ),
                ),
              ),
              title: Text(
                StudioBundle.asStr(rows[i]['name']),
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              subtitle: Text(
                '${rows[i]['big_game_archetype']} • TV-Win ${StudioBundle.asDouble(rows[i]['tv_win_pct']).toStringAsFixed(1)}% (${rows[i]['tv_matches']} M) • Ally Pally: ${StudioBundle.asDouble(rows[i]['ally_pally_boost_pp']) >= 0 ? '+' : ''}${StudioBundle.asDouble(rows[i]['ally_pally_boost_pp']).toStringAsFixed(1)} pp',
                style: const TextStyle(
                  fontSize: 11,
                  color: CockpitColors.textSecondary,
                ),
              ),
              trailing: Text(
                StudioBundle.asDouble(rows[i]['big_game_score'])
                    .toStringAsFixed(1),
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w800,
                  color: _archetypeColor(
                    StudioBundle.asStr(rows[i]['big_game_archetype']),
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}

class _LegendDot extends StatelessWidget {
  const _LegendDot(this.label, this.color);
  final String label;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 9,
          height: 9,
          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
        ),
        const SizedBox(width: 5),
        Text(
          label,
          style:
              const TextStyle(fontSize: 11, color: CockpitColors.textSecondary),
        ),
      ],
    );
  }
}
