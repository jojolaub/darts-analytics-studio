/// Advanced Statistical Analytics screen: Functional Double%, Empirical-Bayes
/// Beta-Binomial shrinkage, 95% Wilson CIs, Pressure & Punish splits, and
/// global Supabase `v_player_advanced_stats` view.
library;

import 'package:flutter/material.dart';

import '../../data/supabase_service.dart';
import '../../domain/markov_engine.dart';
import '../../domain/models.dart';
import '../theme.dart';

class AnalyticsScreen extends StatefulWidget {
  const AnalyticsScreen({
    super.key,
    this.sessionVisits,
    this.player1,
    this.player2,
  });

  final List<VisitEntry>? sessionVisits;
  final PlayerProfile? player1;
  final PlayerProfile? player2;

  @override
  State<AnalyticsScreen> createState() => _AnalyticsScreenState();
}

class _AnalyticsScreenState extends State<AnalyticsScreen> {
  late Future<List<Map<String, dynamic>>> _globalFuture;

  @override
  void initState() {
    super.initState();
    _globalFuture = SupabaseDartsService.instance.fetchGlobalPlayerStats();
  }

  String _pct(num? v) => v == null ? '—' : '${(v.toDouble() * 100).toStringAsFixed(1)}%';
  String _num(num? v, [int digits = 1]) =>
      v == null ? '—' : v.toDouble().toStringAsFixed(digits);

  @override
  Widget build(BuildContext context) {
    final visits = widget.sessionVisits;
    final p1 = widget.player1;
    final p2 = widget.player2;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Advanced Darts Analytics'),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (visits != null && p1 != null && p2 != null) ...[
            const Text(
              'Aktuelle Match-Telemetrie',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 10),
            _SessionStatsCard(
              summary: computePlayerAnalytics(
                playerId: p1.id,
                playerName: p1.name,
                allVisits: visits,
              ),
            ),
            const SizedBox(height: 10),
            _SessionStatsCard(
              summary: computePlayerAnalytics(
                playerId: p2.id,
                playerName: p2.name,
                allVisits: visits,
              ),
            ),
            const SizedBox(height: 22),
          ],

          const Text(
            'Supabase Datenbank: v_player_advanced_stats',
            style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 6),
          const Text(
            'Empirical-Bayes Shrinkage (Beta(6, 9)) & exakte 95%-Wilson-Konfidenzintervalle direkt aus PostgreSQL.',
            style: TextStyle(fontSize: 12, color: CockpitColors.textSecondary),
          ),
          const SizedBox(height: 12),

          if (!SupabaseDartsService.instance.isConnected)
            const Card(
              child: Padding(
                padding: EdgeInsets.all(16),
                child: Text(
                  'Supabase ist noch nicht verbunden (Local Mode). Starte die App mit --dart-define=SUPABASE_URL=... und --dart-define=SUPABASE_ANON_KEY=..., um globale PostgreSQL-Analytics zu laden.',
                  style: TextStyle(color: CockpitColors.textSecondary),
                ),
              ),
            )
          else
            FutureBuilder<List<Map<String, dynamic>>>(
              future: _globalFuture,
              builder: (context, snapshot) {
                if (snapshot.connectionState == ConnectionState.waiting) {
                  return const Center(
                    child: Padding(
                      padding: EdgeInsets.all(24),
                      child: CircularProgressIndicator(),
                    ),
                  );
                }
                final rows = snapshot.data ?? const [];
                if (rows.isEmpty) {
                  return const Card(
                    child: Padding(
                      padding: EdgeInsets.all(16),
                      child: Text('Noch keine Spieler-Visits in Supabase gespeichert.'),
                    ),
                  );
                }
                return Column(
                  children: rows.map((r) {
                    return Card(
                      margin: const EdgeInsets.only(bottom: 10),
                      child: Padding(
                        padding: const EdgeInsets.all(14),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text(
                                  '${r['player_name']}',
                                  style: const TextStyle(
                                    fontSize: 15,
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                                Text(
                                  '3DA: ${_num(r['three_dart_avg'] as num?)}',
                                  style: const TextStyle(
                                    color: CockpitColors.accentSky,
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 8),
                            Wrap(
                              spacing: 12,
                              runSpacing: 6,
                              children: [
                                Text('First-9: ${_num(r['first_9_avg'] as num?)}'),
                                Text('Func D%: ${_pct(r['functional_double_pct'] as num?)}'),
                                Text('EB D%: ${_pct(r['functional_double_eb_pct'] as num?)}'),
                                Text(
                                  'Wilson 95%: [${_pct(r['functional_double_ci_low'] as num?)}, ${_pct(r['functional_double_ci_high'] as num?)}]',
                                ),
                                Text('Pressure (≤50): ${_pct(r['pressure_checkout_pct'] as num?)}'),
                                Text('Punish: ${_pct(r['punish_checkout_pct'] as num?)}'),
                              ],
                            ),
                          ],
                        ),
                      ),
                    );
                  }).toList(),
                );
              },
            ),
        ],
      ),
    );
  }
}

class _SessionStatsCard extends StatelessWidget {
  const _SessionStatsCard({required this.summary});
  final PlayerAnalyticsSummary summary;

  String _pct(double? v) => v == null ? '—' : '${(v * 100).toStringAsFixed(1)}%';
  String _num(double? v) => v == null ? '—' : v.toStringAsFixed(1);

  @override
  Widget build(BuildContext context) {
    final ci = summary.functionalDoubleCi;
    final ciText = ci == null
        ? '—'
        : '[${(ci.low * 100).toStringAsFixed(1)}%, ${(ci.high * 100).toStringAsFixed(1)}%]';

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  summary.playerName,
                  style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                ),
                Text(
                  '${summary.totalDarts} Darts',
                  style: const TextStyle(color: CockpitColors.textSecondary, fontSize: 12),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 14,
              runSpacing: 8,
              children: [
                _MetricPill('3-Dart Avg', _num(summary.threeDartAvg)),
                _MetricPill('First 9', _num(summary.first9Avg)),
                _MetricPill('Scoring (>170)', _num(summary.unpressuredScoringAvg)),
                _MetricPill('Classical D%', _pct(summary.classicalDoublePct)),
                _MetricPill(
                  'Functional D%',
                  '${_pct(summary.functionalDoublePct)} (${summary.functionalCheckouts}/${summary.functionalDoubleVisits})',
                ),
                _MetricPill('EB Functional D%', _pct(summary.functionalDoubleEbPct)),
                _MetricPill('Wilson 95% CI', ciText),
                _MetricPill('Pressure (≤50)', _pct(summary.pressureCheckoutPct)),
                _MetricPill('Punish Rate', _pct(summary.punishCheckoutPct)),
                _MetricPill(
                  'Mean ΔWPA',
                  summary.meanWpa == null
                      ? '—'
                      : '${summary.meanWpa! >= 0 ? '+' : ''}${(summary.meanWpa! * 100).toStringAsFixed(2)} pp',
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _MetricPill extends StatelessWidget {
  const _MetricPill(this.label, this.value);
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: CockpitColors.bgSurfaceElevated,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: CockpitColors.borderSubtle),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(label, style: const TextStyle(fontSize: 10, color: CockpitColors.textSecondary)),
          Text(value, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700)),
        ],
      ),
    );
  }
}
