#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
sdk=${ANDROID_HOME:?}
tools="$sdk/build-tools/35.0.0"
jar="$sdk/platforms/android-35/android.jar"
mkdir -p out/classes out/dex
"$tools/aapt2" compile --dir res -o out/res.zip
"$tools/aapt2" link -I "$jar" -o out/base.apk --manifest AndroidManifest.xml out/res.zip
javac -source 8 -target 8 -bootclasspath "$jar" -d out/classes MainActivity.java
"$tools/d8" --min-api 24 --lib "$jar" --output out/dex out/classes/chat/ritmgram/android/*.class
zip -j -q out/base.apk out/dex/classes.dex
"$tools/zipalign" -f -p 4 out/base.apk out/unsigned.apk
"$tools/aapt" dump badging out/unsigned.apk | head -15
sha256sum out/unsigned.apk
