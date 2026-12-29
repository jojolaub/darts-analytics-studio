/// Responsive Match Setup screen for 2-Player Local or Solo vs. Stochastic Bot.
library;

import 'package:flutter/material.dart';
import 'package:uuid/uuid.dart';

import '../../data/supabase_service.dart';
import '../../domain/models.dart';
import '../match_controller.dart';
import '../theme.dart';
import 'analytics_screen.dart';
import 'live_ranking_screen.dart';
import 'scorer_screen.dart';

class SetupScreen extends StatefulWidget {
  const SetupScreen({super.key});

  @override
  State<SetupScreen> createState() => _SetupScreenState();
}

class _SetupScreenState extends State<SetupScreen> {
  final _p1Controller = TextEditingController(text: 'Spieler 1');
  final _p2Controller = TextEditingController(text: 'Spieler 2');
  GameMode _gameMode = GameMode.x501;
  OutRule _outRule = OutRule.doubleOut;
  int _targetLegs = 3;
  bool _vsBot = true;
  double _botAvg = 75.0;

  @override
  void dispose() {
    _p1Controller.dispose();
    _p2Controller.dispose();
    super.dispose();
  }

  void _startMatch() {
    const uuid = Uuid();
    final p1Name =
        _p1Controller.text.trim().isEmpty ? 'Spieler 1' : _p1Controller.text.trim();
    final p2Name = _vsBot
        ? 'Bot ${_botAvg.round()} (Stochastic)'
        : (_p2Controller.text.trim().isEmpty
            ? 'Spieler 2'
            : _p2Controller.text.trim());

    final config = MatchConfig(
      player1: PlayerProfile(
        id: 'player_${p1Name.toLowerCase().replaceAll(RegExp(r'\s+'), '_')}',
        name: p1Name,
      ),
      player2: PlayerProfile(
        id: _vsBot
            ? 'bot_avg_${_botAvg.round()}'
            : 'player_${p2Name.toLowerCase().replaceAll(RegExp(r'\s+'), '_')}_${uuid.v4().substring(0, 4)}',
        name: p2Name,
        isBot: _vsBot,
        botTargetAvg: _vsBot ? _botAvg : null,
      ),
      gameMode: _gameMode,
      outRule: _outRule,
      targetLegs: _targetLegs,
    );

    final controller = MatchController(config: config);
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => ScorerScreen(controller: controller),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final supabase = SupabaseDartsService.instance;
    final bool connected = supabase.isConnected;

    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            Container(
              width: 30,
              height: 30,
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(8),
                gradient: const LinearGradient(
                  colors: [CockpitColors.accentBlue, CockpitColors.accentSky],
                ),
              ),
              alignment: Alignment.center,
              child: const Text(
                'D',
                style: TextStyle(fontWeight: FontWeight.w800, fontSize: 15),
              ),
            ),
            const SizedBox(width: 10),
            const Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('DARTS COCKPIT', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700)),
                Text(
                  'MOBILE • WEB • SUPABASE • MARKOV WPA',
                  style: TextStyle(fontSize: 10, color: CockpitColors.accentSky, letterSpacing: 1.1),
                ),
              ],
            ),
          ],
        ),
        actions: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 8),
            child: Chip(
              avatar: Icon(
                connected ? Icons.cloud_done_outlined : Icons.offline_bolt_outlined,
                size: 16,
                color: connected ? CockpitColors.accentEmerald : CockpitColors.accentAmber,
              ),
              label: Text(
                connected ? 'Supabase Live' : 'Local Mode',
                style: const TextStyle(fontSize: 12),
              ),
              backgroundColor: CockpitColors.bgSurface,
              side: BorderSide(
                color: connected ? CockpitColors.accentEmerald : CockpitColors.accentAmber,
              ),
            ),
          ),
          IconButton(
            tooltip: 'Live-Spiele & Matchranking (MEQS)',
            icon: const Icon(Icons.live_tv_rounded, color: CockpitColors.accentEmerald),
            onPressed: () {
              Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => const LiveRankingScreen(),
                ),
              );
            },
          ),
          IconButton(
            tooltip: 'Global Supabase Analytics',
            icon: const Icon(Icons.analytics_outlined),
            onPressed: () {
              Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => const AnalyticsScreen(),
                ),
              );
            },
          ),
        ],
      ),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 640),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.all(22),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Text(
                      'Neues Match starten',
                      style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 6),
                    const Text(
                      'Stufe-3 Dart-by-Dart & Stufe-2 Quick-Scoring mit Live-Markov-Gewinnwahrscheinlichkeit P(Win) und ΔWPA.',
                      style: TextStyle(color: CockpitColors.textSecondary, fontSize: 13),
                    ),
                    const SizedBox(height: 22),

                    // Game Mode & Out Rule
                    Row(
                      children: [
                        Expanded(
                          child: _SectionLabel(
                            title: 'Modus',
                            child: SegmentedButton<GameMode>(
                              segments: const [
                                ButtonSegment(value: GameMode.x501, label: Text('501')),
                                ButtonSegment(value: GameMode.x301, label: Text('301')),
                              ],
                              selected: {_gameMode},
                              onSelectionChanged: (s) => setState(() => _gameMode = s.first),
                            ),
                          ),
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: _SectionLabel(
                            title: 'Checkout-Regel',
                            child: SegmentedButton<OutRule>(
                              segments: const [
                                ButtonSegment(value: OutRule.doubleOut, label: Text('Double')),
                                ButtonSegment(value: OutRule.straightOut, label: Text('Straight')),
                              ],
                              selected: {_outRule},
                              onSelectionChanged: (s) => setState(() => _outRule = s.first),
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 18),

                    // Target Legs
                    _SectionLabel(
                      title: 'Format: First to $_targetLegs Legs (Best of ${2 * _targetLegs - 1})',
                      child: Slider(
                        min: 1,
                        max: 11,
                        divisions: 10,
                        value: _targetLegs.toDouble(),
                        label: '$_targetLegs Legs',
                        onChanged: (v) => setState(() => _targetLegs = v.round()),
                      ),
                    ),
                    const SizedBox(height: 14),

                    // Player 1
                    TextField(
                      controller: _p1Controller,
                      decoration: const InputDecoration(
                        labelText: 'Spieler 1',
                        border: OutlineInputBorder(),
                        prefixIcon: Icon(Icons.person_outline),
                      ),
                    ),
                    const SizedBox(height: 14),

                    // Opponent Type
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Gegen kalibrierten Stochastic-Bot spielen'),
                      subtitle: const Text(
                        'Simuliert realistische Scoring-Varianz & PDC-kalibrierte Checkout-Quoten',
                        style: TextStyle(fontSize: 12, color: CockpitColors.textSecondary),
                      ),
                      value: _vsBot,
                      onChanged: (v) => setState(() => _vsBot = v),
                    ),
                    const SizedBox(height: 10),

                    if (_vsBot) ...[
                      _SectionLabel(
                        title: 'Bot Ziel-Average: μ = ${_botAvg.round()} (p_D ≈ ${(6 + 0.33 * _botAvg).toStringAsFixed(1)}%)',
                        child: Slider(
                          min: 40,
                          max: 110,
                          divisions: 14,
                          value: _botAvg,
                          label: '${_botAvg.round()} Avg',
                          onChanged: (v) => setState(() => _botAvg = v),
                        ),
                      ),
                    ] else ...[
                      TextField(
                        controller: _p2Controller,
                        decoration: const InputDecoration(
                          labelText: 'Spieler 2',
                          border: OutlineInputBorder(),
                          prefixIcon: Icon(Icons.person_outline),
                        ),
                      ),
                    ],
                    const SizedBox(height: 24),

                    FilledButton.icon(
                      style: FilledButton.styleFrom(
                        backgroundColor: CockpitColors.accentBlue,
                        foregroundColor: Colors.white,
                        padding: const EdgeInsets.symmetric(vertical: 16),
                      ),
                      onPressed: _startMatch,
                      icon: const Icon(Icons.play_arrow_rounded),
                      label: const Text(
                        'Match starten',
                        style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _SectionLabel extends StatelessWidget {
  const _SectionLabel({required this.title, required this.child});
  final String title;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          title,
          style: const TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w600,
            color: CockpitColors.textSecondary,
          ),
        ),
        const SizedBox(height: 6),
        child,
      ],
    );
  }
}
