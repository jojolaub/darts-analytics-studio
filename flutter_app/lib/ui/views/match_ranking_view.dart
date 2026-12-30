/// Workspace 5: Match-Ranking (MEQS 0-100) with 4 score architectures,
/// click-based Filter Popup (Turnier, Jahr, Runde, Spieler), Top-10 bar chart,
/// and clickable Match Detail sheets with full 5-pillar breakdowns.
library;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../data/studio_filters.dart';
import '../../data/studio_repository.dart';
import '../theme.dart';
import '../widgets/cockpit_widgets.dart';
import '../widgets/formula_sheet.dart';

class MatchRankingView extends StatefulWidget {
  const MatchRankingView({
    super.key,
    required this.bundle,
    required this.filters,
  });

  final StudioBundle bundle;
  final StudioFilters filters;

  @override
  State<MatchRankingView> createState() => _MatchRankingViewState();
}

class _MatchRankingViewState extends State<MatchRankingView> {
  String _scoreKey = 'match_score';
  String? _selectedTournament;
  String? _selectedYear;
  String? _selectedStage;
  String? _selectedPlayer;

  static const Map<String, String> _scoreModes = {
    'match_score': 'Balanced MEQS',
    'score_pure_onboard': 'Pure On-Board',
    'score_drama_krimi': 'Drama / GEI',
    'score_multiplicative': 'Multiplicative',
  };

  int get _localFilterCount {
    int c = 0;
    if (_selectedTournament != null) c++;
    if (_selectedYear != null) c++;
    if (_selectedStage != null) c++;
    if (_selectedPlayer != null) c++;
    return c;
  }

  String _yearOf(Map<String, dynamic> m) {
    final d = StudioBundle.asStr(m['match_date'], '');
    return d.length >= 4 ? d.substring(0, 4) : '';
  }

  Future<void> _openLocalFilterSheet(List<Map<String, dynamic>> base) async {
    final tournaments = base
        .map((m) => StudioBundle.asStr(m['tournament'], ''))
        .where((s) => s.isNotEmpty)
        .toSet()
        .toList()
      ..sort();
    final years = base
        .map(_yearOf)
        .where((s) => s.isNotEmpty)
        .toSet()
        .toList()
      ..sort((a, b) => b.compareTo(a));
    final stages = base
        .map((m) => StudioBundle.asStr(m['stage'], ''))
        .where((s) => s.isNotEmpty)
        .toSet()
        .toList()
      ..sort();
    final players = <String>{
      for (final m in base) ...[
        StudioBundle.asStr(m['player1_name'], ''),
        StudioBundle.asStr(m['player2_name'], ''),
      ],
    }.where((s) => s.isNotEmpty).toList()
      ..sort();

    String? draftTournament = _selectedTournament;
    String? draftYear = _selectedYear;
    String? draftStage = _selectedStage;
    String? draftPlayer = _selectedPlayer;

    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: CockpitColors.bgDeep,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) {
        return StatefulBuilder(
          builder: (context, setModalState) {
            return SafeArea(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(18, 14, 18, 18),
                child: SingleChildScrollView(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const Icon(
                            Icons.filter_list_rounded,
                            color: CockpitColors.accentSky,
                          ),
                          const SizedBox(width: 8),
                          const Expanded(
                            child: Text(
                              'Match-Filter (Per Klick)',
                              style: TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                          TextButton(
                            onPressed: () {
                              setModalState(() {
                                draftTournament = null;
                                draftYear = null;
                                draftStage = null;
                                draftPlayer = null;
                              });
                            },
                            child: const Text('Alle löschen'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 12),

                      // Jahr Chips
                      const Text(
                        'Jahr',
                        style: TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Wrap(
                        spacing: 8,
                        runSpacing: 6,
                        children: [
                          ChoiceChip(
                            label: const Text('Alle Jahre'),
                            selected: draftYear == null,
                            onSelected: (_) =>
                                setModalState(() => draftYear = null),
                          ),
                          for (final y in years)
                            ChoiceChip(
                              label: Text(y),
                              selected: draftYear == y,
                              onSelected: (_) =>
                                  setModalState(() => draftYear = y),
                            ),
                        ],
                      ),
                      const SizedBox(height: 12),

                      // Turnier Dropdown
                      DropdownButtonFormField<String?>(
                        value: tournaments.contains(draftTournament)
                            ? draftTournament
                            : null,
                        decoration: const InputDecoration(
                          labelText: 'Turnier auswählen',
                          border: OutlineInputBorder(),
                          isDense: true,
                        ),
                        items: [
                          const DropdownMenuItem<String?>(
                            value: null,
                            child: Text('Alle Turniere'),
                          ),
                          for (final t in tournaments)
                            DropdownMenuItem<String?>(
                              value: t,
                              child: Text(t, overflow: TextOverflow.ellipsis),
                            ),
                        ],
                        onChanged: (v) =>
                            setModalState(() => draftTournament = v),
                      ),
                      const SizedBox(height: 12),

                      // Runde / Stage Chips
                      const Text(
                        'Runde / Stage',
                        style: TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Wrap(
                        spacing: 8,
                        runSpacing: 6,
                        children: [
                          ChoiceChip(
                            label: const Text('Alle Runden'),
                            selected: draftStage == null,
                            onSelected: (_) =>
                                setModalState(() => draftStage = null),
                          ),
                          for (final s in stages)
                            ChoiceChip(
                              label: Text(s),
                              selected: draftStage == s,
                              onSelected: (_) =>
                                  setModalState(() => draftStage = s),
                            ),
                        ],
                      ),
                      const SizedBox(height: 12),

                      // Spieler Dropdown
                      DropdownButtonFormField<String?>(
                        value: players.contains(draftPlayer)
                            ? draftPlayer
                            : null,
                        decoration: const InputDecoration(
                          labelText: 'Spieler auswählen',
                          border: OutlineInputBorder(),
                          isDense: true,
                        ),
                        items: [
                          const DropdownMenuItem<String?>(
                            value: null,
                            child: Text('Alle Spieler'),
                          ),
                          for (final p in players)
                            DropdownMenuItem<String?>(
                              value: p,
                              child: Text(p),
                            ),
                        ],
                        onChanged: (v) =>
                            setModalState(() => draftPlayer = v),
                      ),
                      const SizedBox(height: 16),

                      SizedBox(
                        width: double.infinity,
                        child: FilledButton.icon(
                          onPressed: () {
                            setState(() {
                              _selectedTournament = draftTournament;
                              _selectedYear = draftYear;
                              _selectedStage = draftStage;
                              _selectedPlayer = draftPlayer;
                            });
                            Navigator.of(context).pop();
                          },
                          icon: const Icon(Icons.check_rounded),
                          label: const Text('Filter anwenden'),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            );
          },
        );
      },
    );
  }

  void _showMatchDetail(Map<String, dynamic> m) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: CockpitColors.bgDeep,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) {
        return DraggableScrollableSheet(
          expand: false,
          initialChildSize: 0.72,
          minChildSize: 0.45,
          maxChildSize: 0.92,
          builder: (context, scrollController) {
            return ListView(
              controller: scrollController,
              padding: const EdgeInsets.all(18),
              children: [
                Center(
                  child: Container(
                    width: 40,
                    height: 4,
                    decoration: BoxDecoration(
                      color: CockpitColors.borderSubtle,
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
                const SizedBox(height: 14),
                Text(
                  '${m['tournament']} • ${m['stage']} • ${m['match_date']}',
                  style: const TextStyle(
                    fontSize: 11.5,
                    color: CockpitColors.accentSky,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  '${m['player1_name']} ${m['player1_legs']}:${m['player2_legs']} ${m['player2_name']}',
                  style: const TextStyle(
                    fontSize: 19,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 14),

                // 4 Score Architectures
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    _MiniScoreChip(
                      'Balanced',
                      StudioBundle.asDouble(m['match_score']),
                      CockpitColors.accentSky,
                    ),
                    _MiniScoreChip(
                      'Pure On-Board',
                      StudioBundle.asDouble(m['score_pure_onboard']),
                      CockpitColors.accentEmerald,
                    ),
                    _MiniScoreChip(
                      'Drama / GEI',
                      StudioBundle.asDouble(m['score_drama_krimi']),
                      CockpitColors.accentAmber,
                    ),
                    _MiniScoreChip(
                      'Multiplicative',
                      StudioBundle.asDouble(m['score_multiplicative']),
                      CockpitColors.accentRose,
                    ),
                  ],
                ),
                const SizedBox(height: 14),

                // Match Telemetry Stats
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: CockpitColors.bgSurface,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: CockpitColors.borderSubtle),
                  ),
                  child: Wrap(
                    spacing: 16,
                    runSpacing: 8,
                    children: [
                      Text(
                        'Avg: ${StudioBundle.asDouble(m['player1_avg']).toStringAsFixed(2)} vs ${StudioBundle.asDouble(m['player2_avg']).toStringAsFixed(2)}',
                        style: const TextStyle(fontSize: 12.5),
                      ),
                      Text(
                        'Parity-Avg: ${StudioBundle.asDouble(m['parity_adj_avg']).toStringAsFixed(2)}',
                        style: const TextStyle(
                          fontSize: 12.5,
                          color: CockpitColors.accentSky,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      Text(
                        'Norm-GEI: ${StudioBundle.asDouble(m['norm_wp_gei']).toStringAsFixed(2)}',
                        style: const TextStyle(
                          fontSize: 12.5,
                          color: CockpitColors.accentAmber,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      Text(
                        '180er: ${m['total_180s'] ?? 0}',
                        style: const TextStyle(fontSize: 12.5),
                      ),
                      Text(
                        '100+ CO: ${m['ton_plus_checkouts'] ?? 0}',
                        style: const TextStyle(fontSize: 12.5),
                      ),
                      Text(
                        'High CO: ${m['highest_checkout'] ?? '—'}',
                        style: const TextStyle(fontSize: 12.5),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),

                const Text(
                  '5-Säulen-Aufschlüsselung (MEQS)',
                  style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 10),
                PillarBar(
                  label: '1. Spannung & Match-Verlauf (35%)',
                  value: StudioBundle.asDouble(m['pillar_suspense']),
                  color: CockpitColors.accentSky,
                ),
                PillarBar(
                  label: '2. Leg-zu-Leg-Intensität (20%)',
                  value: StudioBundle.asDouble(m['pillar_leg_drama']),
                  color: CockpitColors.accentEmerald,
                ),
                PillarBar(
                  label: '3. Spielniveau & Parity (20%)',
                  value: StudioBundle.asDouble(m['pillar_quality']),
                  color: CockpitColors.accentBlue,
                ),
                PillarBar(
                  label: '4. Highlights & Clutch-Finishes (10%)',
                  value: StudioBundle.asDouble(m['pillar_highlights']),
                  color: CockpitColors.accentAmber,
                ),
                PillarBar(
                  label: '5. Bühnen-Prestige (15%)',
                  value: StudioBundle.asDouble(m['pillar_prestige']),
                  color: CockpitColors.accentRose,
                ),
              ],
            );
          },
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final base = widget.filters.filterMatches(
      widget.bundle.listOf('match_ranking'),
    );
    final filtered = base.where((m) {
      if (_selectedTournament != null &&
          StudioBundle.asStr(m['tournament']) != _selectedTournament) {
        return false;
      }
      if (_selectedYear != null && _yearOf(m) != _selectedYear) {
        return false;
      }
      if (_selectedStage != null &&
          StudioBundle.asStr(m['stage']) != _selectedStage) {
        return false;
      }
      if (_selectedPlayer != null &&
          StudioBundle.asStr(m['player1_name']) != _selectedPlayer &&
          StudioBundle.asStr(m['player2_name']) != _selectedPlayer) {
        return false;
      }
      return true;
    }).toList()
      ..sort(
        (a, b) => StudioBundle.asDouble(b[_scoreKey])
            .compareTo(StudioBundle.asDouble(a[_scoreKey])),
      );

    final top10 = filtered.take(10).toList();

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        SectionHeader(
          kicker: 'Match Entertainment & Quality Score (MEQS 0–100)',
          title: 'Match-Ranking & 5-Säulen-Analyse',
          subtitle:
              'Tippe auf ein Spiel für alle 4 MEQS-Scores & 5 Säulen. Nutze die Klick-Filter für Turnier, Jahr, Runde & Spieler.',
          onShowFormulas: () => showFormulaSheet(
            context,
            title: 'Match-Ranking (MEQS)',
            entries: StudioFormulas.matchRanking,
          ),
        ),
        const SizedBox(height: 12),

        // Score Mode Selector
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

        // Click-based Filter Button + Active Local Filter Pills
        Wrap(
          spacing: 8,
          runSpacing: 6,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            FilledButton.tonalIcon(
              onPressed: () => _openLocalFilterSheet(base),
              icon: const Icon(Icons.filter_list_rounded, size: 17),
              label: Text(
                _localFilterCount == 0
                    ? 'Turnier / Jahr / Spieler filtern'
                    : 'Filter aktiv ($_localFilterCount)',
              ),
            ),
            if (_selectedTournament != null)
              InputChip(
                label: Text(_selectedTournament!),
                onDeleted: () => setState(() => _selectedTournament = null),
              ),
            if (_selectedYear != null)
              InputChip(
                label: Text(_selectedYear!),
                onDeleted: () => setState(() => _selectedYear = null),
              ),
            if (_selectedStage != null)
              InputChip(
                label: Text(_selectedStage!),
                onDeleted: () => setState(() => _selectedStage = null),
              ),
            if (_selectedPlayer != null)
              InputChip(
                label: Text(_selectedPlayer!),
                onDeleted: () => setState(() => _selectedPlayer = null),
              ),
            Text(
              '${filtered.length} Matches',
              style: const TextStyle(
                fontSize: 12,
                color: CockpitColors.textSecondary,
              ),
            ),
          ],
        ),
        const SizedBox(height: 14),

        if (top10.isNotEmpty)
          ChartCard(
            title: 'Top 10 Matches – ${_scoreModes[_scoreKey]}',
            height: 200,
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

        if (filtered.isEmpty)
          const Card(
            child: Padding(
              padding: EdgeInsets.all(20),
              child: Text(
                'Keine Matches für die aktuelle Filterkombination gefunden.',
                style: TextStyle(color: CockpitColors.textSecondary),
              ),
            ),
          ),

        for (int i = 0; i < filtered.length; i++)
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              onTap: () => _showMatchDetail(filtered[i]),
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
                '${filtered[i]['tournament']} • ${filtered[i]['stage']} • ${filtered[i]['match_date']} • Parity-Avg ${StudioBundle.asDouble(filtered[i]['parity_adj_avg']).toStringAsFixed(1)}',
                style: const TextStyle(
                  fontSize: 11,
                  color: CockpitColors.textSecondary,
                ),
              ),
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    StudioBundle.asDouble(filtered[i][_scoreKey])
                        .toStringAsFixed(1),
                    style: const TextStyle(
                      fontSize: 17,
                      fontWeight: FontWeight.w800,
                      color: CockpitColors.accentSky,
                    ),
                  ),
                  const SizedBox(width: 4),
                  const Icon(
                    Icons.chevron_right_rounded,
                    size: 18,
                    color: CockpitColors.textMuted,
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}

class _MiniScoreChip extends StatelessWidget {
  const _MiniScoreChip(this.label, this.value, this.color);
  final String label;
  final double value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.14),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: color.withValues(alpha: 0.4)),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            label,
            style: const TextStyle(
              fontSize: 10,
              color: CockpitColors.textSecondary,
            ),
          ),
          Text(
            value.toStringAsFixed(1),
            style: TextStyle(
              fontSize: 15,
              fontWeight: FontWeight.w800,
              color: color,
            ),
          ),
        ],
      ),
    );
  }
}
