# Personal iPhone build

This build disables WebKit's `ScreenTimeEnabled` preference for the Home Assistant dashboard, so the dashboard loads during Screen Time Downtime when the app is in Always Allowed. It disables the webview's webpage blocking and usage integration, rather than exempting individual domains. It uses private APIs and is for personal installs only. The preference was verified on iOS 26.6.1; the app stops with an error if WebKit does not expose it.

The build signs with Adrian's team (`T3TBGN4UX7`). `Configuration/HomeAssistant.overrides.xcconfig` sets the bundle ID prefix to `com.akelly`, so the app is `com.akelly.HomeAssistant` with app group `group.com.akelly.homeassistant`. It installs separately from the App Store version, with its own sign-in and Always Allowed entry. Entitlements Apple grants only to Home Assistant's team (CarPlay, critical alerts, local push, device name, Thread credentials) are off.

## Build and install

Build the Release configuration. Debug builds get the `.dev` bundle ID, the developer icon, and a sign-in that fails with "Invalid redirect URI".

Xcode must be signed in to the team's Apple ID (Xcode > Settings > Accounts): automatic signing registers the App IDs and attaches the app group, which an App Store Connect API key cannot do. Over SSH, run `security unlock-keychain` in the same session first, or codesign fails with `errSecInternalComponent`.

```sh
xcodebuild -project HomeAssistant.xcodeproj -scheme App-Release -configuration Release \
  -destination generic/platform=iOS -derivedDataPath /tmp/homeassistant-personal-build \
  -allowProvisioningUpdates DEVELOPMENT_TEAM=T3TBGN4UX7 CODE_SIGN_STYLE=Automatic \
  CODE_SIGN_IDENTITY="Apple Development" PROVISIONING_PROFILE_SPECIFIER= build
xcrun devicectl device install app --device <device> '/tmp/homeassistant-personal-build/Build/Products/Release-iphoneos/Home Assistant.app'
```
