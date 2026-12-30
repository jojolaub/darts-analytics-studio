/// Workspace 6: Spieler-DNA (Champion DNA 5-Pillar profile & Match Rating v1
/// 4-Pillar breakdown with interactive player selector, global opponent-rank
/// slices, and mathematical methodology modal).
library;

import 'package:flutter/material.dart';

import '../../data/studio_filters.dart';
import '../../data/studio_repository.dart';
import '../theme.dart';
import '../widgets/cockpit_widgets.dart';
import '../widgets/formula_sheet.dart';

class SpielerDnaView extends StatefulWidget {
  const SpielerDnaView({
    super.key,
    required this.bundle,
    required this.filters,
  });

  final StudioBundle bundle;
  final StudioFilters filters;

  @override
  State<SpielerDnaView> createState() => _SpielerDnaViewState();
}

class _SpielerDnaViewState extends State<SpielerDnaView> {
  String? _selectedPlayer;

  @override
  Widget build(BuildContext context) {
    final ratings = widget.filters.filterPlayers(
      widget.filters.resolveOppSlice(widget.bundle, 'match_rating_v1'),
      avgKey: 'overall_avg',
    );
    final dnaList = widget.bundle.listOf('champion_dna');

    final names = ratings
        .map((r) => StudioBundle.asStr(r['player_name']))
        .toList();
    final selected = (_selectedPlayer != null && names.contains(_selectedPlayer))
        ? _selectedPlayer!
        : (names.isNotEmpty ? names.first : '');

    final ratingMatches = ratings
        .where((r) => StudioBundle.asStr(r['player_name']) == selected)
        .toList();
    final ratingRow = ratingMatches.isNotEmpty ? ratingMatches.first : null;
    final dnaMatches = dnaList
        .where((r) => StudioBundle.asStr(r['name']) == selected)
        .toList();
    final dnaRow = dnaMatches.isNotEmpty ? dnaMatches.first : null;
    final oppTag = widget.filters.maxOppRank != null
        ? ' • Gegner Top ${widget.filters.maxOppRank}'
        : '';

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        SectionHeader(
          kicker: 'Spieler-Profil • 4-Säulen Match Rating & Champion DNA$oppTag',
          title: 'Spieler-DNA & Stärkenprofil',
          subtitle:
              'Wähle einen Spieler für das vollständige 4-Säulen-Rating (Scoring, Finishing, Clutch, Konstanz) und die 5-Säulen Champion DNA.',
          onShowFormulas: () => showFormulaSheet(
            context,
            title: 'Spieler-DNA & Match Rating',
            entries: StudioFormulas.spielerDna,
          ),
        ),
        const SizedBox(height: 12),

        if (names.isEmpty)
          const Card(
            child: Padding(
              padding: EdgeInsets.all(20),
              child: Text(
                'Keine Spieler für die aktuellen Filter gefunden.',
                style: TextStyle(color: CockpitColors.textSecondary),
              ),
            ),
          )
        else
          DropdownButtonFormField<String>(
            value: selected,
            decoration: const InputDecoration(
              labelText: 'Spieler auswählen',
              border: OutlineInputBorder(),
              isDense: true,
            ),
            items: names
                .map((n) => DropdownMenuItem(value: n, child: Text(n)))
                .toList(),
            onChanged: (v) => setState(() => _selectedPlayer = v),
          ),
        const SizedBox(height: 14),

        if (ratingRow != null)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Expanded(
                        child: Text(
                          '${ratingRow['player_name']} (#${ratingRow['world_rank']})',
                          style: const TextStyle(
                            fontSize: 17,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                      Chip(
                        label: Text(
                          'Rating ${StudioBundle.asDouble(ratingRow['match_rating_v1']).toStringAsFixed(1)}',
                          style: const TextStyle(
                            fontWeight: FontWeight.w800,
                            color: CockpitColors.accentEmerald,
                          ),
                        ),
                        backgroundColor:
                            CockpitColors.accentEmerald.withValues(alpha: 0.16),
                        side: BorderSide.none,
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 14,
                    runSpacing: 6,
                    children: [
                      Text(
                        '3DA: ${StudioBundle.asDouble(ratingRow['overall_avg']).toStringAsFixed(2)}',
                      ),
                      Text(
                        'Scoring >170: ${StudioBundle.asDouble(ratingRow['scoring_avg_gt170']).toStringAsFixed(1)}',
                      ),
                      Text(
                        'Func D%: ${StudioBundle.asDouble(ratingRow['functional_double_pct']).toStringAsFixed(1)}%',
                      ),
                      Text(
                        'Clutch D%: ${StudioBundle.asDouble(ratingRow['clutch_func_dbl_pct']).toStringAsFixed(1)}%',
                      ),
                      Text(
                        'Matches: ${ratingRow['matches_played'] ?? '—'}',
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  PillarBar(
                    label: 'Scoring >170 (40%)',
                    value: StudioBundle.asDouble(ratingRow['rating_scoring']),
                    color: CockpitColors.accentSky,
                  ),
                  PillarBar(
                    label: 'Finishing / Functional Double (30%)',
                    value: StudioBundle.asDouble(ratingRow['rating_finishing']),
                    color: CockpitColors.accentEmerald,
                  ),
                  PillarBar(
                    label: 'Clutch (<100 / Decider) (20%)',
                    value: StudioBundle.asDouble(ratingRow['rating_clutch']),
                    color: CockpitColors.accentAmber,
                  ),
                  PillarBar(
                    label: 'Konstanz (100+ minus <45) (10%)',
                    value:
                        StudioBundle.asDouble(ratingRow['rating_consistency']),
                    color: CockpitColors.accentBlue,
                  ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 12),

        if (dnaRow != null)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Expanded(
                        child: Text(
                          'Champion DNA • ${dnaRow['player_archetype']}',
                          style: const TextStyle(
                            fontSize: 15,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                      Text(
                        StudioBundle.asDouble(dnaRow['champion_dna_score'])
                            .toStringAsFixed(1),
                        style: const TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.w800,
                          color: CockpitColors.accentSky,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  PillarBar(
                    label:
                        'Top-10 Win% (${StudioBundle.asDouble(dnaRow['win_pct_vs_top10']).toStringAsFixed(1)}%)',
                    value: StudioBundle.asDouble(dnaRow['pillar_top10']),
                  ),
                  PillarBar(
                    label:
                        'TV Hold+Break (${StudioBundle.asDouble(dnaRow['tv_hold_break']).toStringAsFixed(1)})',
                    value: StudioBundle.asDouble(dnaRow['pillar_tv_control']),
                    color: CockpitColors.accentEmerald,
                  ),
                  PillarBar(
                    label:
                        '12-Dart Ceiling (${StudioBundle.asDouble(dnaRow['legs_12_pct']).toStringAsFixed(1)}%)',
                    value: StudioBundle.asDouble(dnaRow['pillar_ceiling_12']),
                    color: CockpitColors.accentAmber,
                  ),
                  PillarBar(
                    label:
                        'TV Clutch WoE (${StudioBundle.asDouble(dnaRow['tv_woe_pct']).toStringAsFixed(1)}%)',
                    value: StudioBundle.asDouble(dnaRow['pillar_tv_clutch']),
                    color: CockpitColors.accentRose,
                  ),
                  PillarBar(
                    label: 'Timing & Konstanz',
                    value: StudioBundle.asDouble(
                      dnaRow['pillar_timing_consistency'],
                    ),
                    color: CockpitColors.accentBlue,
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}
