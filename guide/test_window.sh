#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
f='build/Guide Fixture.app/Contents'
mkdir -p "$f/MacOS"
cat > "$f/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict>
<key>CFBundleName</key><string>Guide Fixture</string>
<key>CFBundleExecutable</key><string>Fixture</string>
<key>CFBundleIdentifier</key><string>org.tuanzi.guide.fixture</string>
<key>CFBundlePackageType</key><string>APPL</string></dict></plist>
PLIST
swiftc -swift-version 5 guide/Fixture.swift -o "$f/MacOS/Fixture"
xattr -rd com.apple.FinderInfo "build/Guide Fixture.app" 2>/dev/null || true
codesign -fs - "build/Guide Fixture.app"
.venv/bin/python -u -m guide.test_window
