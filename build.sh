#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
SDK="${ANDROID_HOME:-/opt/android-sdk}"
BT="$SDK/build-tools/35.0.0"
PLATFORM="$SDK/platforms/android-35/android.jar"
BUILD="$PROJECT_DIR/build"
OUT_APK="$PROJECT_DIR/radio-studio-android.apk"
KEYSTORE="$PROJECT_DIR/debug.keystore"

rm -rf "$BUILD"
mkdir -p "$BUILD/gen" "$BUILD/obj" "$BUILD/compiled_res" "$BUILD/apk"

echo "[1/6] Compiling resources with aapt2..."
"$BT/aapt2" compile --dir "$PROJECT_DIR/res" -o "$BUILD/compiled_res/res.zip"

echo "[2/6] Linking APK resources and manifest..."
"$BT/aapt2" link \
  -I "$PLATFORM" \
  --manifest "$PROJECT_DIR/AndroidManifest.xml" \
  -A "$PROJECT_DIR/assets" \
  --java "$BUILD/gen" \
  -o "$BUILD/unsigned.apk" \
  "$BUILD/compiled_res/res.zip" \
  --auto-add-overlay

echo "[3/6] Compiling Java sources..."
javac -source 11 -target 11 \
  -cp "$PLATFORM" \
  -d "$BUILD/obj" \
  $(find "$PROJECT_DIR/src" "$BUILD/gen" -name '*.java')

echo "[4/6] Converting bytecode to DEX with d8..."
"$BT/d8" --lib "$PLATFORM" --output "$BUILD/apk" $(find "$BUILD/obj" -name '*.class')

echo "[5/6] Packaging and aligning APK..."
cp "$BUILD/unsigned.apk" "$BUILD/with_dex.apk"
(cd "$BUILD/apk" && zip -q -u "$BUILD/with_dex.apk" classes.dex)
"$BT/zipalign" -f -p 4 "$BUILD/with_dex.apk" "$BUILD/aligned.apk"

echo "[6/6] Signing APK with debug keystore..."
if [[ ! -f "$KEYSTORE" ]]; then
  keytool -genkeypair -v \
    -keystore "$KEYSTORE" \
    -storepass android \
    -keypass android \
    -alias androiddebugkey \
    -keyalg RSA \
    -keysize 2048 \
    -validity 10000 \
    -dname "CN=RadioStudio,O=Local,C=DZ" >/dev/null 2>&1
fi

"$BT/apksigner" sign \
  --ks "$KEYSTORE" \
  --ks-pass pass:android \
  --key-pass pass:android \
  --out "$OUT_APK" \
  "$BUILD/aligned.apk"

"$BT/apksigner" verify "$OUT_APK"
echo "SUCCESS: $OUT_APK"
ls -lh "$OUT_APK"
