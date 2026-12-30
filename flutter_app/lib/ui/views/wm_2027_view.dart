/// Workspace 2: WM 2027 Live & Session Ranking with clickable Sessions
/// (showing all matches in that session), clickable Match Details (5 pillars),
/// and round click-filters.
library;

import 'package:flutter/material.dart';

import '../../data/studio_repository.dart';
import '../theme.dart';
import '../widgets/cockpit_widgets.dart';
import '../widgets/formula_sheet.dart';

class Wm2027View extends StatefulWidget {
  const Wm2027View({super.key, required this.bundle});
  final StudioBundle bundle;

  @override
  State<Wm2027View> createState() => _Wm2027ViewState();
}

class _Wm2027ViewState extends State<Wm2027View> {
  String? _selectedRound;

  void _showWmMatchDetail(Map<String, dynamic> m) {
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
          initialChildSize: 0.68,
          minChildSize: 0.45,
          maxChildSize: 0.90,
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
                  '${m['session_name'] ?? m['round']} • ${m['date']}',
                  style: const TextStyle(
                    fontSize: 11.5,
                    color: CockpitColors.accentSky,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 4),
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        '${m['player1']} ${m['sets_p1']}:${m['sets_p2']} ${m['player2']}',
                        style: const TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    ),
                    Chip(
                      label: Text(
                        StudioBundle.asDouble(m['match_score'])
                            .toStringAsFixed(1),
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
                if (m['set_scores_str'] != null &&
                    '${m['set_scores_str']}'.isNotEmpty) ...[
                  const SizedBox(height: 6),
                  Text(
                    'Satzverlauf: ${m['set_scores_str']}',
                    style: const TextStyle(
                      fontSize: 12.5,
                      color: CockpitColors.accentAmber,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
                const SizedBox(height: 12),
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
                      Text('Runde: ${m['round']}'),
                      Text('Legs: ${m['total_legs']}'),
                      Text('Set-Decider: ${m['set_deciders'] ?? 0}'),
                      Text(
                        'Parity-Avg: ${StudioBundle.asDouble(m['parity_avg']).toStringAsFixed(1)}',
                      ),
                      if (m['upset'] == true)
                        const Text(
                          'UPSET-BONUS',
                          style: TextStyle(
                            color: CockpitColors.accentRose,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                const Text(
                  '5-Säulen-Aufschlüsselung (WM Set-MEQS)',
                  style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 10),
                PillarBar(
                  label: '1. Spannung & Match-Verlauf (35%)',
                  value: StudioBundle.asDouble(m['pillar_suspense']),
                  color: CockpitColors.accentSky,
                ),
                PillarBar(
                  label: '2. Leg- & Set-Decider-Drama (20%)',
                  value: StudioBundle.asDouble(m['pillar_leg_drama']),
                  color: CockpitColors.accentEmerald,
                ),
                PillarBar(
                  label: '3. Spielniveau & Parity (20%)',
                  value: StudioBundle.asDouble(m['pillar_quality']),
                  color: CockpitColors.accentBlue,
                ),
                PillarBar(
                  label: '4. Highlights & Upset-Faktor (10%)',
                  value: StudioBundle.asDouble(m['pillar_highlights']),
                  color: CockpitColors.accentAmber,
                ),
                PillarBar(
                  label: '5. WM-Runden-Prestige (15%)',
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

  void _showSessionDetail(
    Map<String, dynamic> session,
    List<Map<String, dynamic>> allMatches,
  ) {
    final sid = StudioBundle.asStr(session['session_id'], '');
    final sname = StudioBundle.asStr(session['session_name'], '');
    final sessionMatches = allMatches.where((m) {
      if (sid.isNotEmpty && StudioBundle.asStr(m['session_id'], '') == sid) {
        return true;
      }
      return sname.isNotEmpty &&
          StudioBundle.asStr(m['session_name'], '') == sname;
    }).toList();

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
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        sname,
                        style: const TextStyle(
                          fontSize: 17,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    ),
                    Chip(
                      label: Text(
                        StudioBundle.asDouble(session['session_score'])
                            .toStringAsFixed(1),
                        style: const TextStyle(
                          fontWeight: FontWeight.w800,
                          color: CockpitColors.accentSky,
                        ),
                      ),
                      backgroundColor:
                          CockpitColors.accentSky.withValues(alpha: 0.16),
                      side: BorderSide.none,
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                Text(
                  '${sessionMatches.length} Spiele • ${session['total_legs']} Legs • ${session['decider_sets']} Decider-Sets • Upsets: ${session['upsets'] ?? 0}',
                  style: const TextStyle(
                    fontSize: 12,
                    color: CockpitColors.textSecondary,
                  ),
                ),
                const SizedBox(height: 14),
                const Text(
                  'Alle Spiele dieser Session (antippen für 5-Säulen-Details)',
                  style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 8),
                if (sessionMatches.isEmpty)
                  const Text(
                    'Keine zugeordneten Einzelspiele gefunden.',
                    style: TextStyle(color: CockpitColors.textSecondary),
                  ),
                for (final m in sessionMatches)
                  Card(
                    margin: const EdgeInsets.only(bottom: 8),
                    child: ListTile(
                      dense: true,
                      onTap: () {
                        Navigator.of(context).pop();
                        _showWmMatchDetail(m);
                      },
                      title: Text(
                        '${m['player1']} ${m['sets_p1']}:${m['sets_p2']} ${m['player2']}',
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                      subtitle: Text(
                        'Sätze: ${m['set_scores_str'] ?? '—'} • ${m['total_legs']} Legs',
                        style: const TextStyle(
                          fontSize: 11,
                          color: CockpitColors.textSecondary,
                        ),
                      ),
                      trailing: Text(
                        StudioBundle.asDouble(m['match_score'])
                            .toStringAsFixed(1),
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w800,
                          color: CockpitColors.accentEmerald,
                        ),
                      ),
                    ),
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
    final sessions = widget.bundle.listOf('wm_2027_sessions');
    final allMatches = widget.bundle.listOf('wm_2027_matches');
    final rounds = allMatches
        .map((m) => StudioBundle.asStr(m['round'], ''))
        .where((s) => s.isNotEmpty)
        .toSet()
        .toList()
      ..sort();

    final matches = _selectedRound == null
        ? allMatches
        : allMatches
            .where((m) => StudioBundle.asStr(m['round']) == _selectedRound)
            .toList();

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        SectionHeader(
          kicker: 'Ally Pally • WM Live Engine',
          title: 'WM 2027 – Session- & Match-Ranking',
          subtitle:
              'Tippe auf eine Session für alle zugehörigen Spiele oder auf ein Match für Satzverlauf & 5-Säulen-Details.',
          onShowFormulas: () => showFormulaSheet(
            context,
            title: 'WM 2027 Ranking',
            entries: StudioFormulas.wm2027,
          ),
        ),
        const SizedBox(height: 14),

        const Text(
          'Top WM-Sessions (antippen für Spiele)',
          style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: 8),
        for (final s in sessions.take(12))
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              dense: true,
              onTap: () => _showSessionDetail(s, allMatches),
              title: Text(
                StudioBundle.asStr(s['session_name']),
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              subtitle: Text(
                'Bestes Spiel: ${s['best_match']} (${StudioBundle.asDouble(s['best_match_score']).toStringAsFixed(1)}) • ${s['total_legs']} Legs • ${s['decider_sets']} Decider',
                style: const TextStyle(
                  fontSize: 11,
                  color: CockpitColors.textSecondary,
                ),
              ),
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Chip(
                    label: Text(
                      StudioBundle.asDouble(s['session_score'])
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
                  const Icon(
                    Icons.chevron_right_rounded,
                    size: 18,
                    color: CockpitColors.textMuted,
                  ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 16),

        const Text(
          'WM-Matches (antippen für Details)',
          style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 6,
          children: [
            ChoiceChip(
              label: Text('Alle (${allMatches.length})'),
              selected: _selectedRound == null,
              onSelected: (_) => setState(() => _selectedRound = null),
            ),
            for (final r in rounds)
              ChoiceChip(
                label: Text(r),
                selected: _selectedRound == r,
                onSelected: (_) => setState(() => _selectedRound = r),
              ),
          ],
        ),
        const SizedBox(height: 10),

        for (final m in matches)
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              dense: true,
              onTap: () => _showWmMatchDetail(m),
              title: Row(
                children: [
                  Expanded(
                    child: Text(
                      '${m['player1']} ${m['sets_p1']}:${m['sets_p2']} ${m['player2']}',
                      style: const TextStyle(fontWeight: FontWeight.w700),
                    ),
                  ),
                  if (m['upset'] == true)
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 6,
                        vertical: 2,
                      ),
                      decoration: BoxDecoration(
                        color: CockpitColors.accentRose.withValues(alpha: 0.2),
                        borderRadius: BorderRadius.circular(5),
                      ),
                      child: const Text(
                        'UPSET',
                        style: TextStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.w800,
                          color: CockpitColors.accentRose,
                        ),
                      ),
                    ),
                ],
              ),
              subtitle: Text(
                '${m['round']} • ${m['date']} • ${m['total_legs']} Legs • Parity-Avg ${StudioBundle.asDouble(m['parity_avg']).toStringAsFixed(1)}',
                style: const TextStyle(
                  fontSize: 11,
                  color: CockpitColors.textSecondary,
                ),
              ),
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    StudioBundle.asDouble(m['match_score']).toStringAsFixed(1),
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w800,
                      color: CockpitColors.accentEmerald,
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
