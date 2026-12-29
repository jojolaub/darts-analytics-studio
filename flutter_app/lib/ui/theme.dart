/// Editorial Dark-Blue Broadcast Cockpit Theme aligned with the Streamlit dashboard.
library;

import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

class CockpitColors {
  static const Color bgVoid = Color(0xFF040710);
  static const Color bgDeep = Color(0xFF091022);
  static const Color bgSurface = Color(0xFF0D1529);
  static const Color bgSurfaceElevated = Color(0xFF13203D);
  static const Color borderSubtle = Color(0x2E60A5FA);
  static const Color borderGlow = Color(0x6638BDF8);
  static const Color accentSky = Color(0xFF38BDF8);
  static const Color accentBlue = Color(0xFF3B82F6);
  static const Color accentEmerald = Color(0xFF10B981);
  static const Color accentRose = Color(0xFFF43F5E);
  static const Color accentAmber = Color(0xFFF59E0B);
  static const Color textPrimary = Color(0xFFF8FAFC);
  static const Color textSecondary = Color(0xFF94A3B8);
  static const Color textMuted = Color(0xFF64748B);
}

ThemeData buildCockpitTheme() {
  final baseText = GoogleFonts.interTextTheme(ThemeData.dark().textTheme);
  final displayFont = GoogleFonts.spaceGrotesk();

  return ThemeData(
    useMaterial3: true,
    brightness: Brightness.dark,
    scaffoldBackgroundColor: CockpitColors.bgVoid,
    colorScheme: const ColorScheme.dark(
      primary: CockpitColors.accentSky,
      secondary: CockpitColors.accentBlue,
      tertiary: CockpitColors.accentEmerald,
      error: CockpitColors.accentRose,
      surface: CockpitColors.bgSurface,
      onSurface: CockpitColors.textPrimary,
    ),
    textTheme: baseText.copyWith(
      displayLarge: displayFont.copyWith(
        color: CockpitColors.textPrimary,
        fontWeight: FontWeight.w700,
      ),
      headlineMedium: displayFont.copyWith(
        color: CockpitColors.textPrimary,
        fontWeight: FontWeight.w700,
      ),
      titleLarge: displayFont.copyWith(
        color: CockpitColors.textPrimary,
        fontWeight: FontWeight.w600,
      ),
    ),
    cardTheme: CardThemeData(
      color: CockpitColors.bgSurface,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: const BorderSide(color: CockpitColors.borderSubtle),
      ),
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: CockpitColors.bgDeep,
      foregroundColor: CockpitColors.textPrimary,
      elevation: 0,
      centerTitle: false,
    ),
  );
}
