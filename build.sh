#!/bin/bash
# Builds and signs paddles.apk.  Needs: clang, python3, Java 17, Android build tools 35 and platform 35.
# JAVA_HOME=... BUILD_TOOLS=... PLATFORM=... KEY=key.pem CERT=cert.pem ./build.sh     (keep KEY outside the project)
set -eu -o pipefail; cd "$(dirname "$0")"; export PATH="$JAVA_HOME/bin:$PATH"; O=$(mktemp -d); trap 'rm -rf "$O"' EXIT
clang -target aarch64-linux-gnu -mcmodel=tiny -fno-pic -O2 -Wall -Wno-empty-body -ffreestanding -fno-builtin -fno-stack-protector -fno-asynchronous-unwind-tables -c native/tool.c -o "$O/tool.o"
mkdir -p "$O/classes" "$O/lib/arm64-v8a"; python3 -I tools/link.py "$O/tool.o" "$O/lib/arm64-v8a/libtool.so"; cp root/paddles.sh "$O/lib/arm64-v8a/libpaddles.so"
javac -Xlint:all,-options --release 11 -classpath "$PLATFORM/android.jar" -d "$O/classes" app/src/local/paddles/cz/*.java
"$BUILD_TOOLS/d8" --release --min-api 31 --lib "$PLATFORM/android.jar" --output "$O" "$O"/classes/local/paddles/cz/*.class
"$BUILD_TOOLS/aapt2" link -I "$PLATFORM/android.jar" --manifest app/AndroidManifest.xml -o "$O/a.apk"
(cd "$O" && find classes.dex lib -exec touch -t 200801010000 {} + && zip -qX a.apk classes.dex lib/arm64-v8a/libpaddles.so lib/arm64-v8a/libtool.so)
"$BUILD_TOOLS/zipalign" -f 4 "$O/a.apk" "$O/b.apk"
openssl pkcs8 -topk8 -nocrypt -outform DER -in "$KEY" -out "$O/key.pk8"
"$BUILD_TOOLS/apksigner" sign --key "$O/key.pk8" --cert "$CERT" --min-sdk-version 31 --v4-signing-enabled false --out paddles.apk "$O/b.apk"
"$BUILD_TOOLS/apksigner" verify --min-sdk-version 31 paddles.apk; shasum -a 256 paddles.apk
