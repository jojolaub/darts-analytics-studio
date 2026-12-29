# Setup- & Installationsanleitung: Supabase + Flutter (Handy & Webapp)

Diese Anleitung beschreibt exakt, welche Schritte nach dem Aufbau von `supabase/` und `flutter_app/` noch einmalig durchzufuehren sind, um die Datenbank produktiv zu schalten, die Webapp zu starten und die App auf Android oder iOS zu installieren.

---

## 1. Supabase-Datenbasis einrichten (ca. 5 Minuten)

1. **Projekt anlegen:** Auf [supabase.com](https://supabase.com) ein neues Projekt erstellen (Region z. B. `eu-central-1`).
2. **Migrationen ausfuehren:**
   - **Variante A (Supabase Dashboard – ohne lokale CLI):** Im *SQL Editor* nacheinander folgende Dateien ausfuehren:
     1. `supabase/migrations/20261229000001_initial_schema.sql` (4-Stufen-Schema `players`, `matches`, `legs`, `visits`, `darts` + Realtime)
     2. `supabase/migrations/20261229000002_analytics_views_and_rpcs.sql` (`wilson_ci`, `v_player_advanced_stats`, `v_checkout_empirical_curve`, `rpc_record_visit`)
     3. `supabase/migrations/20261229000003_rls_policies.sql` (Row-Level Security)
     4. Optional: `supabase/seed.sql` (vorkalibrierte Bot-Profile)
   - **Variante B (Supabase CLI):**
     ```powershell
     supabase login
     supabase link --project-ref <DEINE_PROJECT_REF>
     supabase db push
     ```
3. **Anonymous Sign-In aktivieren:** In Supabase unter *Authentication -> Providers -> Anonymous Sign-Ins* aktivieren. Dadurch erhaelt jedes Geraet sofort eine echte `auth.uid()`-Session fuer die RLS-Policies (`owner_user_id = auth.uid()`), ohne Login-Zwang.
4. **API-Keys notieren:** Unter *Project Settings -> API* kopieren:
   - `SUPABASE_URL` (`https://<ref>.supabase.co`)
   - `SUPABASE_ANON_KEY` (fuer die Flutter App)
   - `SUPABASE_SERVICE_ROLE_KEY` (nur lokal/serverseitig fuer Python-Bulk-Sync, **niemals** im Client-Code!)

### Optional: Lokale DuckDB-Daten nach Supabase synchronisieren

```powershell
$env:SUPABASE_URL = "https://<ref>.supabase.co"
$env:SUPABASE_SERVICE_ROLE_KEY = "<service-role-key>"
uv run python -m darts_stats.supabase_sync
```

---

## 2. Flutter lokal einrichten (falls du lokal bauen willst)

Auf diesem Rechner ist das Flutter SDK aktuell noch nicht installiert.

```powershell
# 1. Flutter SDK via winget installieren (oder ZIP von docs.flutter.dev)
winget install Google.Flutter

# 2. Neues Terminal oeffnen und pruefen
flutter doctor

# 3. Plattform-Ordner (android/ios/web) einmalig ergaenzen (laesst lib/ & test/ unberuehrt)
cd flutter_app
flutter create . --platforms=android,ios,web --project-name darts_cockpit
flutter pub get
flutter test
```

---

## 3. Als Webapp starten & spielen

```powershell
cd flutter_app
flutter run -d chrome `
  --dart-define=SUPABASE_URL=https://<ref>.supabase.co `
  --dart-define=SUPABASE_ANON_KEY=<anon-key>
```

Fuer ein statisches Production-Web-Build (z. B. Hosting auf Vercel, Netlify, Cloudflare Pages oder GitHub Pages):

```powershell
flutter build web --release `
  --dart-define=SUPABASE_URL=https://<ref>.supabase.co `
  --dart-define=SUPABASE_ANON_KEY=<anon-key>
```

Der Output liegt in `flutter_app/build/web/`.

---

## 4. App auf dem Handy installieren

### Option A: Android (direkt per APK – einfachster Weg, auch ueber GitHub Actions!)

**Weg 1 – Ohne lokale Android-Toolchain ueber GitHub Actions (empfohlen):**
1. Im GitHub-Repo unter *Settings -> Secrets and variables -> Actions* zwei Secrets anlegen:
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`
2. Den Workflow `.github/workflows/flutter_web.yml` pushen oder manuell unter *Actions* ausloesen.
3. Im abgeschlossenen Run das Artifact **`darts-cockpit-android-apk`** herunterladen (`app-release.apk`).
4. `app-release.apk` aufs Android-Handy uebertragen, antippen und *"Installation aus unbekannten Quellen"* fuer den Dateimanager/Browser einmalig erlauben.

**Weg 2 – Lokal per USB:**
1. Auf dem Android-Handy *Entwickleroptionen -> USB-Debugging* aktivieren und per USB verbinden.
2. In `flutter_app/`:
   ```powershell
   flutter run --release `
     --dart-define=SUPABASE_URL=https://<ref>.supabase.co `
     --dart-define=SUPABASE_ANON_KEY=<anon-key>
   ```
   Oder als APK bauen:
   ```powershell
   flutter build apk --release `
     --dart-define=SUPABASE_URL=https://<ref>.supabase.co `
     --dart-define=SUPABASE_ANON_KEY=<anon-key>
   ```
   Die fertige APK liegt unter `flutter_app/build/app/outputs/flutter-apk/app-release.apk`.

### Option B: iOS (iPhone / iPad)

1. **Ohne Mac (sofort als PWA auf dem Home-Bildschirm):**
   - Die gebaute Webapp (z. B. ueber GitHub Pages / Vercel) in **Safari** oeffnen -> *Teilen* -> **"Zum Home-Bildschirm"**. Dank `web/manifest.json` und `apple-mobile-web-app-capable` laeuft sie im Vollbild wie eine native App.
2. **Nativ als iOS-App (erfordert macOS + Xcode):**
   - Auf einem Mac `flutter build ipa --release --dart-define=...` ausfuehren und via Xcode direkt aufs per USB verbundene iPhone installieren oder ueber TestFlight verteilen.
