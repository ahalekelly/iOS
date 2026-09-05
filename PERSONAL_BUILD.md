# Personal iPhone build

This build disables WebKit's `ScreenTimeEnabled` preference for the Home Assistant dashboard. It disables the webview's webpage blocking and usage integration, rather than exempting individual domains. It uses private APIs and is for personal sideloading. The preference was verified on iOS 26.6.1; the app stops with an error if WebKit does not expose it.

The app uses `app.capricorn4412.twilight9602` and shared storage group `group.7cd82ee047dd88f7.1`. It installs separately from URL Blocker and the App Store version of Home Assistant. A separate installation requires Home Assistant sign-in and its own Always Allowed entry.

The iPhone build excludes the Watch app. Its provisioning profile does not grant CarPlay, critical alerts, or the local push provider entitlement. Remote push delivery with this custom identity requires separate verification.

## Build and sign

Use Xcode with the pinned Swift packages and the committed personal configuration override. Keep vendor credentials outside the repository.

```sh
xcodebuild -project HomeAssistant.xcodeproj -scheme App-Debug -configuration Debug -destination 'generic/platform=iOS' -derivedDataPath /tmp/homeassistant-personal-build -clonedSourcePackagesDirPath /tmp/homeassistant-packages -disableAutomaticPackageResolution -jobs 4 CLANG_MODULE_CACHE_PATH=/tmp/ha-personal-module-cache CODE_SIGNING_ALLOWED=NO COMPILER_INDEX_STORE_ENABLE=NO ONLY_ACTIVE_ARCH=YES ARCHS=arm64 build
uv run Tools/sign_personal_build.py '/tmp/homeassistant-personal-build/Build/Products/Debug-iphoneos/Home Assistant Δ.app' "$HOME/Library/Application Support/homeassistant-personal/signing"
```

The signing script prints the verified app and IPA paths. It signs embedded libraries and extensions before the app, then restores the normal keychain search list and deletes its temporary signing keychain. Signed apps, provisioning profiles, certificates, and passwords must remain outside Git.
