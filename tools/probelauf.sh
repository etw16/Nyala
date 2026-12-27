#!/usr/bin/env bash
# Läuft auf GitHub im Emulator: installieren, starten, Bilder machen, auf Abstürze prüfen
set -u
A=de.nyala.app.test
mkdir -p probelauf
bild(){ adb exec-out screencap -p > "probelauf/$1.png"; }
adb logcat -c
adb install -r Nyala-Test.apk || exit 1
adb shell am start -W -n "$A/de.nyala.app.MainActivity"
sleep 1; bild 1-start-nach-1s
sleep 12; bild 2-startseite
B=$(adb shell wm size | grep -o '[0-9]*x[0-9]*' | tail -1); X=$((${B%x*} / 2)); Y=$((${B#*x} * 91 / 100))
adb shell input tap "$X" "$Y"; sleep 3; bild 3-ambiente
adb shell input keyevent KEYCODE_BACK; sleep 2; bild 4-nach-zurueck
adb shell settings put system font_scale 2.0; sleep 1
adb shell am force-stop "$A"; adb shell am start -W -n "$A/de.nyala.app.MainActivity"; sleep 8; bild 5-schrift-200-prozent
adb shell settings put system font_scale 1.0
adb shell dumpsys package "$A" | grep -A20 "requested permissions" > probelauf/rechte.txt
adb logcat -d > probelauf/protokoll.txt
if grep -E "FATAL EXCEPTION|ANR in $A" probelauf/protokoll.txt; then echo "Nyala ist abgestürzt"; exit 1; fi
adb shell pidof "$A" > /dev/null || { echo "Nyala läuft nicht mehr"; exit 1; }
echo "Probelauf ohne Absturz"
