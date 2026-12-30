/// Workspace 2: WM 2027 Live & Session Ranking (Session scores, Top Matches,
/// and Upset badges from `wm_live_engine`).
library;

import 'package:flutter/material.dart';

import '../../data/studio_repository.dart';
import '../theme.dart';
import '../widgets/cockpit_widgets.dart';

class Wm2027View extends StatelessWidget {
  const Wm2027View({super.key, required this.bundle});
  final StudioBundle bundle;

  @override
  Widget build(BuildContext context) {
    final sessions = bundle.listOf('wm_2027_sessions');
    final matches = bundle.listOf('wm_2027_matches');

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const SectionHeader(
          kicker: 'Ally Pally • WM Live Engine',
          title: 'WM 2027 – Session- & Match-Ranking',
          subtitle:
              'Bewertet WM-Sessions und Einzelspiele nach Spannung, Decider-Sets, Upsets und Match-Score.',
        ),
        const SizedBox(height: 14),

        const Text(
          'Top WM-Sessions',
          style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: 8),
        for (final s in sessions.take(10))
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              dense: true,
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
              trailing: Chip(
                label: Text(
                  StudioBundle.asDouble(s['session_score']).toStringAsFixed(1),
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
          ),
        const SizedBox(height: 16),

        const Text(
          'Top WM-Matches',
          style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: 8),
        for (final m in matches.take(25))
          Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: ListTile(
              dense: true,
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
              trailing: Text(
                StudioBundle.asDouble(m['match_score']).toStringAsFixed(1),
                style: const TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w800,
                  color: CockpitColors.accentEmerald,
                ),
              ),
            ),
          ),
      ],
    );
  }
}
