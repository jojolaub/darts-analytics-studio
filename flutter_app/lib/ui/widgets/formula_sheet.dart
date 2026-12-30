/// Mathematical methodology modals for every workspace of Darts Analytics Studio.
///
/// Presents formal definitions, estimators, weighting vectors, and Bayesian
/// shrinkage priors tailored to a mathematical audience.
library;

import 'package:flutter/material.dart';

import '../theme.dart';

class FormulaEntry {
  const FormulaEntry({
    required this.title,
    required this.formula,
    required this.explanation,
  });

  final String title;
  final String formula;
  final String explanation;
}

Future<void> showFormulaSheet(
  BuildContext context, {
  required String title,
  required List<FormulaEntry> entries,
}) {
  return showModalBottomSheet<void>(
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
          return Column(
            children: [
              const SizedBox(height: 10),
              Container(
                width: 40,
                height: 4,
                decoration: BoxDecoration(
                  color: CockpitColors.borderSubtle,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(18, 14, 12, 10),
                child: Row(
                  children: [
                    const Icon(
                      Icons.functions_rounded,
                      color: CockpitColors.accentSky,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Mathematik & Methodik • $title',
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                    IconButton(
                      icon: const Icon(Icons.close_rounded),
                      onPressed: () => Navigator.of(context).pop(),
                    ),
                  ],
                ),
              ),
              const Divider(height: 1, color: CockpitColors.borderSubtle),
              Expanded(
                child: ListView.separated(
                  controller: scrollController,
                  padding: const EdgeInsets.all(16),
                  itemCount: entries.length,
                  separatorBuilder: (context, index) =>
                      const SizedBox(height: 12),
                  itemBuilder: (context, i) {
                    final e = entries[i];
                    return Container(
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: CockpitColors.bgSurface,
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: CockpitColors.borderSubtle),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            e.title,
                            style: const TextStyle(
                              fontSize: 13.5,
                              fontWeight: FontWeight.w700,
                              color: CockpitColors.accentSky,
                            ),
                          ),
                          const SizedBox(height: 8),
                          Container(
                            width: double.infinity,
                            padding: const EdgeInsets.symmetric(
                              horizontal: 10,
                              vertical: 8,
                            ),
                            decoration: BoxDecoration(
                              color: CockpitColors.bgDeep,
                              borderRadius: BorderRadius.circular(8),
                              border: Border.all(
                                color: CockpitColors.accentBlue
                                    .withValues(alpha: 0.35),
                              ),
                            ),
                            child: Text(
                              e.formula,
                              style: const TextStyle(
                                fontFamily: 'monospace',
                                fontSize: 12,
                                color: CockpitColors.textPrimary,
                                height: 1.4,
                              ),
                            ),
                          ),
                          const SizedBox(height: 8),
                          Text(
                            e.explanation,
                            style: const TextStyle(
                              fontSize: 12,
                              color: CockpitColors.textSecondary,
                              height: 1.45,
                            ),
                          ),
                        ],
                      ),
                    );
                  },
                ),
              ),
            ],
          );
        },
      );
    },
  );
}

class StudioFormulas {
  static const List<FormulaEntry> overview = [
    FormulaEntry(
      title: 'Match Rating v1 (4-Säulen-Komposit)',
      formula:
          'R = 0.40·S_scoring + 0.30·S_finishing + 0.20·S_clutch + 0.10·S_const',
      explanation:
          'Gewichtete Konvexkombination auf [0, 100]: Scoring >170 (lineare Normierung [75, 110]), Functional Double% ([30%, 70%]), Clutch-Functional-Double% unter Druck (<100 / Decider) und Konstanz (100+-Quote minus <45-Quote).',
    ),
    FormulaEntry(
      title: 'Match Entertainment & Quality Score (MEQS)',
      formula:
          'MEQS = 0.35·P_susp + 0.20·P_leg + 0.20·P_qual + 0.10·P_high + 0.15·P_prest',
      explanation:
          '5-Säulen-Qualitäts- und Spannungsindex auf [0, 100], normiert gegen Matchlänge (Markov-Win-Probability GEI) und Parity-Adjusted Average.',
    ),
    FormulaEntry(
      title: 'Big-Game Performance Score (BGPS)',
      formula:
          'BGPS = 0.40·WoE_Top16 + 0.25·(100 - BananaSkin) + 0.20·AllyPallyBoost + 0.15·TV_Win%',
      explanation:
          'Misst ausschließlich Solo-Turniere gegen Point-in-Time Top-16-Gegner mit Empirical-Bayes-Shrinkage gegen Small-Sample-Varianz.',
    ),
  ];

  static const List<FormulaEntry> wm2027 = [
    FormulaEntry(
      title: 'WM-Match-Score (Set-Format, 5 Säulen)',
      formula:
          'S_WM = 0.35·P_susp + 0.20·P_leg + 0.20·P_qual + 0.10·P_high + 0.15·P_prest',
      explanation:
          'Berücksichtigt Set-Decider (2:2 im Satz), Match-Decider, Tie-Break-Verlängerungen (z. B. 6:5), Upset-Bonus bei Überraschungssiegen gegen gesetzte Top-Spieler sowie Runden-Prestige (R1 = 69, R2 = 73, R3 = 78, ...).',
    ),
    FormulaEntry(
      title: 'Session-Score (Aggregations-Metrik)',
      formula:
          'S_session = 0.55 · mean(S_matches) + 0.35 · max(S_matches) + 0.10 · Upset/Decider-Bonus',
      explanation:
          'Verbindet das Grundniveau der gesamten Session mit dem Peak-Match-Erlebnis, damit eine Session mit einem echten Klassiker höher rankt als eine gleichförmig mittelmäßige Session.',
    ),
  ];

  static const List<FormulaEntry> gesamtstats = [
    FormulaEntry(
      title: '3-Dart-Average & Hold/Break-Balance',
      formula: '3DA = 3 · (Σ Punkte) / (Σ geworfene Darts)\nHold% + Break% = 100%',
      explanation:
          'Alle Kennzahlen basieren direkt auf den echten PDC-Tour-Aufnahmen (7,6 Mio.+ Visits). Hold% misst gewonnene Anwurf-Legs, Break% gewonnene Gegner-Anwurf-Legs.',
    ),
    FormulaEntry(
      title: 'Empirische Leg-Längen-Dichte P(D = d)',
      formula: 'f(d) = #{gewonnene Legs mit exakt d Darts} / N_Legs',
      explanation:
          'Die TV-Verteilung ist rechtsschief mit Modalwert bei 15 Darts (~21,2 %) und lokalem Nebenmaximum bei 14/12 Darts (5. bzw. 4. Aufnahme nach 3-Dart-Taktung).',
    ),
  ];

  static const List<FormulaEntry> bigGame = [
    FormulaEntry(
      title: 'Wins over Expected vs. Point-in-Time Top-16 (WoE)',
      formula:
          'WoE_i = 100 · (Σ (y_m - E[y_m | ΔRank_m])) / (N_i + k_0)',
      explanation:
          'Vergleicht tatsächliche TV-Siege y_m ∈ {0, 1} gegen die aus der damaligen (Point-in-Time) Ranglistendifferenz erwartete Siegwahrscheinlichkeit. Empirical-Bayes-Prior k_0 schrumpft kleine Stichproben gegen 0.',
    ),
    FormulaEntry(
      title: 'Banana-Skin-Schockrate',
      formula:
          'BS_i = P(Niederlage | Spieler i ist klarer Favorit nach PiT-Rang)',
      explanation:
          'Misst die Upset-Anfälligkeit als klarer Favorit. Im Quadranten rechts unten (hohes WoE, niedrige BS-Rate) liegt die Unstoppable Elite.',
    ),
    FormulaEntry(
      title: 'Ally-Pally-Boost & Solo-Filter',
      formula: 'Boost_WM = Win%_WM - Win%_TV_sonstige  (nur Solo-Matches)',
      explanation:
          'Paar-/World-Cup-Teams (Einträge mit "/") sind strikt ausgeschlossen, sodass BGPS ausschließlich individuelle Big-Stage-Stärke misst.',
    ),
  ];

  static const List<FormulaEntry> matchRanking = [
    FormulaEntry(
      title: 'Normierter Win-Probability Game Excitement Index (GEI)',
      formula:
          'GEI_norm = (1 / √L) · Σ_{t=1}^{L} |WP(t) - WP(t-1)|',
      explanation:
          'Summe der absoluten Sprünge der exakten Markov-Siegwahrscheinlichkeit WP(t) über alle L Legs, mit 1/√L längenbereinigt (Random-Walk-Skalierung), damit kurze Best-of-11-Matches und lange WM-Matches fair vergleichbar sind.',
    ),
    FormulaEntry(
      title: 'Parity-Adjusted Average',
      formula: 'Avg_parity = 0.60 · min(Avg_1, Avg_2) + 0.40 · max(Avg_1, Avg_2)',
      explanation:
          'Gewichtet den schwächeren Spieler stärker als den stärkeren: Ein 100 vs. 99 schlägt ein einseitiges 110 vs. 85 trotz identischem arithmetischem Mittel.',
    ),
    FormulaEntry(
      title: '4 Score-Architekturen',
      formula:
          'Balanced: 0.35·S + 0.20·L + 0.20·Q + 0.10·H + 0.15·P\nPure On-Board: renormalisiert ohne Prestige P\nDrama/GEI: Übergewicht auf S & L\nMultiplicative: (S·L·Q)^(1/3) Gatekeeper',
      explanation:
          'Der geometrische Gatekeeper bestraft Matches, in denen eine Kernsäule (z. B. Spielqualität Q) einbricht, selbst bei maximaler Spannung.',
    ),
  ];

  static const List<FormulaEntry> spielerDna = [
    FormulaEntry(
      title: 'Match Rating v1 (4 Säulen, 0–100)',
      formula:
          'R_v1 = 0.40·Scoring(>170) + 0.30·FuncDbl + 0.20·ClutchDbl + 0.10·Konstanz',
      explanation:
          'Trennt reines Power-Scoring (Aufnahmen bei Rest > 170) sauber vom Checkout-Spiel. Bei aktivem Gegner-Filter (Top 8 / Top 16 / Top 32) werden alle 4 Säulen exakt auf den jeweiligen Gegner-Slice neu berechnet.',
    ),
    FormulaEntry(
      title: 'Champion DNA (5 Säulen)',
      formula:
          'DNA = w_1·Top10Win + w_2·TV_HoldBreak + w_3·Ceiling12 + w_4·TV_WoE + w_5·Timing',
      explanation:
          'Kombiniert Spitzenspiel-Bilanz, Anwurf-/Break-Kontrolle auf TV-Bühnen, 12-Dart-Explosivität und Timing-Konstanz zu einem Gesamtprofil.',
    ),
  ];

  static const List<FormulaEntry> gegnerDruck = [
    FormulaEntry(
      title: 'Gegner-Effekt (Leave-One-Out Baseline ohne Selbst-Leakage)',
      formula:
          'Δ_A = E[Avg_B | vs A] - E[Avg_B | vs ≠ A]\nQ_A = E[Avg_B | vs A] / E[Avg_B | vs ≠ A]',
      explanation:
          'Die Baseline jedes Gegners B wird strikt ohne die Partien gegen Spieler A berechnet (Leave-One-Out). Δ_A < 0 bzw. Q_A < 1 bedeutet: Gegner spielen gegen A systematisch schwächer als üblich.',
    ),
    FormulaEntry(
      title: 'Functional Double% vs. Classical Double%',
      formula:
          'FuncDbl% = Checkouts / #{Aufnahmen mit ≥1 Doppel-Dart}\nClassDbl% = Checkouts / #{geworfene Doppel-Darts}',
      explanation:
          'Functional Double% misst die tatsächliche Wahrscheinlichkeit, ein Leg in einer Doppel-Aufnahme zu schließen (unabhängig davon, ob der 1., 2. oder 3. Dart sitzt).',
    ),
    FormulaEntry(
      title: 'Druck-Swing (Pressure Checkout)',
      formula:
          'Swing = FuncDbl%(Gegner-Rest ≤ 60) - FuncDbl%(Gegner-Rest > 170)',
      explanation:
          'Positiver Swing (> 0 pp) kennzeichnet Clutch-Finisher, die ihre Abschlussquote unter unmittelbarem Gegnerdruck sogar steigern.',
    ),
    FormulaEntry(
      title: 'Punish-Score & Expected Checkout Delta (xCO)',
      formula:
          'Δ_xCO = Actual_Finish% - E[Finish% | Restscore]\nPunish_Score ∈ [0, 100] (skaliertes Δ_xCO nach gegnerischem Fehl-Doppel)',
      explanation:
          'Bewertet ausschließlich Aufnahmen unmittelbar nach einem vergebenen Doppel-Dart des Gegners, bereinigt um die empirische Schwierigkeit des eigenen Restscores (PDC xCO-Kurve).',
    ),
  ];

  static const List<FormulaEntry> pdcOpen = [
    FormulaEntry(
      title: 'Empirische Checkout-Wahrscheinlichkeit xCO(s)',
      formula: 'xCO(s) = #{erfolgreiche Checkouts von s} / #{Visits bei Rest s}',
      explanation:
          'Diskrete, nicht-monotone Funktion für s ∈ {2, …, 170}: Lokale Maxima bei 2er-Potenzen (32 = 68,2 %, 40 = 66,1 %, 16, 8) wegen optimaler Halbier-Pfade bei Single-Fehlwürfen; exakte Nullstellen an den 7 Bogey-Zahlen {159, 162, 163, 165, 166, 168, 169}.',
    ),
  ];
}
