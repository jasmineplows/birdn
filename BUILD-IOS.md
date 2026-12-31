# Building Birdn for iPhone

Birdn's iPhone app is a [Capacitor](https://capacitorjs.com) 9 wrapper around
the same `index.html` that Netlify serves. The app is free and has no in-app
purchases. `index.html` in the repo root stays the one source of truth: the
iOS app gets a copy of it at build time.

## What you need

- A Mac with **Xcode** (recent enough for Capacitor 9, from the Mac App Store), opened once so it can install its components
- **Node.js** 24 or newer (includes npm)

You don't need an Apple Developer account to run Birdn in the iOS Simulator.

## Build and run in the Simulator

From the repo root:

```sh
npm ci                 # installs Capacitor (also copies the game into www/)
npm run build:web      # copies index.html, audio/ and fonts/ -> www/
npx cap sync ios       # copies www/ into ios/App/App/public and updates the Xcode project
npx cap open ios       # opens ios/App/App.xcodeproj in Xcode
```

`npm run ios:sync` runs the copy and the sync in one step. The copy also runs
automatically before every `npx cap sync ios` / `npx cap copy ios` (through the
`capacitor:copy:before` hook in `package.json`), so the app always gets the
current `index.html`, `audio/` and `fonts/`. `www/` and `ios/App/App/public/` are generated and
gitignored, so don't edit them.

In Xcode:

1. Pick a simulator (for example **iPhone 16**) from the device menu in the toolbar.
2. Press **Run** (▶ or ⌘R). Birdn opens in the Simulator.

After you change `index.html`, run `npx cap sync ios` again and press Run.

## Signing, bundle id and devices

The project has **no signing team set on purpose**. Before building for a real
iPhone or uploading to TestFlight/App Store, the owner chooses these in Xcode
(App target → *Signing & Capabilities*):

- **Team**: the owner's Apple Developer team.
- **Bundle Identifier**: `app.birdn.game` is a placeholder. It can be changed
  before enrolling or registering the app. If you change it, also update
  `appId` in `capacitor.config.json` so the two match.

There's no cloud build pipeline. Builds are made locally in Xcode.

## What's in the iOS project

- `ios/App/App/Info.plist`: display name **Birdn**, portrait only on iPhone.
- `ios/App/App/PrivacyInfo.xcprivacy`: privacy manifest. No tracking and no
  collected data. It declares UserDefaults access (reason `CA92.1`) because the
  game saves progress in `localStorage` inside the web view.
- `ios/App/App/Assets.xcassets`: app icon (one 1024×1024 universal icon) and
  launch screen images. The sources are in `ios-assets/`, drawn from the game's
  own fantail art. To regenerate them, run
  `python3 ios-assets/make-art.py` (needs Playwright with Chrome and Pillow,
  the same setup as the tests).
