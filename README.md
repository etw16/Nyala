# Nyala

Nyala ist eine Challenge-App für Android. Du nimmst dir für jede Woche bis zu fünf Dinge vor, und mit jedem Häkchen wird dein Ambiente heller. Kein Konto, keine Werbung, alle Daten bleiben auf dem Smartphone. Deutsch, Englisch, Französisch, Spanisch, Italienisch.

## Die App bekommen

1. Rechts auf **Releases** gehen und das neueste öffnen.
2. `Nyala-Test-….apk` laden, auf dem Smartphone öffnen und die Installation erlauben.

„Nyala Test“ steht neben der Fassung aus dem Play Store und teilt keine Daten mit ihr.

Jeder Lauf startet die App außerdem auf einem simulierten Smartphone. Bilder und Protokoll liegen unter „Probelauf“.

## Aufbau

| Ordner | Inhalt |
|---|---|
| `quelle/` | Die App selbst: `app.html`, Übersetzungen, Figuren, Rückblicke und die Brücke zu Android (`nativ.js`) |
| `tools/` | Baut daraus die fünf Sprachfassungen nach `www/` |
| `www/` | Bilder, Schriften und das Modell zum Freistellen. Der Rest wird gebaut |
| `tests/` | Prüft Wochenlogik, Sicherung und Erinnerungen in allen fünf Sprachen: `npm run pruefen` |
| `android/` | Android-Projekt (Capacitor). Eigener Teil: `MainActivity`, `NyalaPlugin`, `Erinnerung`, `Wecker` |

Selbst bauen: Node 22, Python 3, Java 21 und Android SDK 36, dann `npm ci`, `npm run android` und in `android/` `./gradlew assembleDebug`.

## Für den Play Store bauen

Der Schlüssel gehört nie in dieses Projekt. Es darf derselbe Upload-Schlüssel sein wie bei einer anderen eigenen App, solange Google den eigentlichen App-Schlüssel verwaltet. `probe.keystore` ist absichtlich öffentlich und nur für Test-Apps da.

1. Einmalig einen Schlüssel anlegen und sicher aufbewahren:
   `keytool -genkeypair -v -keystore nyala-store.jks -alias nyala -keyalg RSA -keysize 4096 -validity 10000`
2. Als Text umwandeln: `base64 -w0 nyala-store.jks`
3. Unter **Settings → Secrets and variables → Actions** anlegen: `SCHLUESSEL_BASE64`, `SCHLUESSEL_PASSWORT`, `SCHLUESSEL_NAME` (hier `nyala`).
4. **Actions → Nyala bauen → Run workflow**, Haken bei „Auch die Datei für den Play Store bauen“. Das Ergebnis heißt „Nyala-Play-Store“.

Sind alle Prüfungen grün, entsteht daraus automatisch ein Release mit der Store-Datei (`.aab`) und der Test-App. Die Adresse der Store-Seite setzt der Bau nur in der Store-Datei ein. In der Test-App bleibt „App-Link teilen“ deshalb gesperrt.

## Berechtigungen

| Berechtigung | Wofür |
|---|---|
| Kamera | Nur, solange die Aufnahmeansicht geöffnet ist |
| Benachrichtigungen | Nur, wenn du Erinnerungen einschaltest |
| Start nach Neustart | Damit Erinnerungen einen Neustart überstehen |
| Vibration, Biometrie | Haptisches Feedback und Schutz deiner Fotos |
| Internet | Braucht die interne Anzeige der App. Eine Sperre in `www/index.html` verhindert, dass Nyala etwas lädt oder sendet |

Fotos aus der Galerie kommen über die Fotoauswahl von Android. Dafür braucht Nyala keine Berechtigung.

Datenschutzerklärung: `docs/datenschutz.html`, veröffentlicht über GitHub Pages.

## Lizenz

Alle Rechte vorbehalten, siehe `LICENSE`. Der Code ist einsehbar, darf aber ohne schriftliche Zustimmung nicht verwendet, verändert oder verbreitet werden. Das gilt auch für Name, Logo, Texte und Bilder. Fremde Bausteine behalten ihre eigenen Lizenzen: Capacitor (MIT), AndroidX, Kotlin und Apache Cordova (Apache 2.0). Schriften: Montserrat und Hanken Grotesk (SIL OFL 1.1). Freistellen: MediaPipe Selfie Segmentation (Apache 2.0). Texte in `lizenzen/` und in der App unter „Mehr“, „Über Nyala“, „Lizenzen“.
