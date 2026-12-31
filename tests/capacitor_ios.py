#!/usr/bin/env python3
"""Acceptance check for the Capacitor iOS scaffold (job/capacitor-ios)."""
import hashlib, json, pathlib, plistlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = ROOT / 'ios' / 'App' / 'App'
DEFAULT_ICON = '0ac741c9e1701ee14dd05ea131f7cfd8'
DEFAULT_SPLASH = '958532b95c3e7d4997327dc977b80600'
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f' ({detail})' if detail and not ok else ''))

def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True).stdout

def md5(p):
    return hashlib.md5(p.read_bytes()).hexdigest()

def load_plist(p):
    try:
        return plistlib.loads(p.read_bytes())
    except Exception:
        return None

check('no netlify.toml added', not (ROOT / 'netlify.toml').exists())

pkg = json.loads((ROOT / 'package.json').read_text()) if (ROOT / 'package.json').exists() else {}
deps = {**pkg.get('dependencies', {}), **pkg.get('devDependencies', {})}
check('Capacitor 9 packages in package.json', all(k in deps for k in ('@capacitor/core', '@capacitor/ios', '@capacitor/cli')), str(sorted(deps)))
check('package-lock.json committed', (ROOT / 'package-lock.json').exists())
tracked = git('ls-files').split()
check('node_modules, .job-logs, .netlify not tracked', not any(t.startswith(('node_modules/', '.job-logs/', '.netlify/')) for t in tracked))

cfg = {}
for name in ('capacitor.config.json',):
    if (ROOT / name).exists():
        cfg = json.loads((ROOT / name).read_text())
check('capacitor.config.json present', bool(cfg))
check('appId app.birdn.game', cfg.get('appId') == 'app.birdn.game', str(cfg.get('appId')))
check('appName Birdn', cfg.get('appName') == 'Birdn', str(cfg.get('appName')))
webdir = cfg.get('webDir', '')
check('webDir is not the repo root', webdir not in ('', '.', './'), repr(webdir))

if not (ROOT / 'node_modules' / '@capacitor' / 'cli').exists():
    subprocess.run(['npm', 'ci', '--no-audit', '--no-fund'], cwd=ROOT, capture_output=True, text=True)
sync = subprocess.run(['npx', 'cap', 'sync', 'ios'], cwd=ROOT, capture_output=True, text=True)
check('npx cap sync ios succeeds', sync.returncode == 0, (sync.stderr or sync.stdout)[-300:])

bundled = APP / 'public' / 'index.html'
check('bundled web dir has index.html identical to the game', bundled.exists() and bundled.read_bytes() == (ROOT / 'index.html').read_bytes())
if webdir:
    w = ROOT / webdir / 'index.html'
    check('web dir copy matches index.html', w.exists() and w.read_bytes() == (ROOT / 'index.html').read_bytes())

audio = sorted(p for p in (ROOT / 'audio').rglob('*') if p.is_file())
missing = [str(p.relative_to(ROOT)) for p in audio if not (APP / 'public' / p.relative_to(ROOT)).is_file()
           or (APP / 'public' / p.relative_to(ROOT)).read_bytes() != p.read_bytes()]
check('every audio file is bundled identically in the app', not missing, str(missing))

fonts = sorted(p for p in (ROOT / 'fonts').rglob('*') if p.is_file()) if (ROOT / 'fonts').is_dir() else []
missing_fonts = [str(p.relative_to(ROOT)) for p in fonts for dest in (ROOT / webdir, APP / 'public')
                 if not (dest / p.relative_to(ROOT)).is_file()
                 or (dest / p.relative_to(ROOT)).read_bytes() != p.read_bytes()]
check('every font and licence file is bundled identically in the app', bool(fonts) and not missing_fonts, str(missing_fonts))

info = load_plist(APP / 'Info.plist') or {}
check('Info.plist display name Birdn', info.get('CFBundleDisplayName') == 'Birdn', str(info.get('CFBundleDisplayName')))
pbx = (ROOT / 'ios' / 'App' / 'App.xcodeproj' / 'project.pbxproj')
pbx_text = pbx.read_text() if pbx.exists() else ''
check('bundle id app.birdn.game in Xcode project', 'PRODUCT_BUNDLE_IDENTIFIER = app.birdn.game;' in pbx_text and 'com.getcapacitor.App' not in pbx_text)
check('no signing team set', 'DEVELOPMENT_TEAM' not in pbx_text)

icon_dir = APP / 'Assets.xcassets' / 'AppIcon.appiconset'
icons = sorted(icon_dir.glob('*.png')) if icon_dir.exists() else []
try:
    from PIL import Image
    sizes = [Image.open(p) for p in icons]
    big = [im for im in sizes if im.size == (1024, 1024)]
    check('1024x1024 app icon present', bool(big))
    check('app icon has no alpha (App Store requirement)', bool(big) and all(im.mode == 'RGB' for im in big))
except ImportError:
    check('Pillow available', False)
check('app icon is not the Capacitor default', bool(icons) and all(md5(p) != DEFAULT_ICON for p in icons))

splash = sorted((APP / 'Assets.xcassets' / 'Splash.imageset').glob('*.png'))
check('launch screen images replaced', bool(splash) and all(md5(p) != DEFAULT_SPLASH for p in splash))
check('launch storyboard present', (APP / 'Base.lproj' / 'LaunchScreen.storyboard').exists())

mans = list((ROOT / 'ios').rglob('PrivacyInfo.xcprivacy')) if (ROOT / 'ios').exists() else []
app_mans = [m for m in mans if 'App/App/' in str(m)]
man = load_plist(app_mans[0]) if app_mans else None
check('app PrivacyInfo.xcprivacy present and valid', isinstance(man, dict))
if isinstance(man, dict):
    check('privacy manifest: tracking off', man.get('NSPrivacyTracking') is False)
    cats = {d.get('NSPrivacyAccessedAPIType'): d.get('NSPrivacyAccessedAPITypeReasons') for d in man.get('NSPrivacyAccessedAPITypes', [])}
    check('privacy manifest: UserDefaults reason CA92.1', 'CA92.1' in (cats.get('NSPrivacyAccessedAPICategoryUserDefaults') or []), str(cats))
    check('privacy manifest added to Xcode project', 'PrivacyInfo.xcprivacy' in pbx_text)

build = ROOT / 'BUILD-IOS.md'
bt = build.read_text() if build.exists() else ''
check('BUILD-IOS.md explains the Mac/Xcode build', 'Xcode' in bt and 'cap sync' in bt)

names = []
for t in git('ls-files').split():
    p = ROOT / t
    if p.suffix.lower() in ('.png', '.jpg', '.mp3'):
        continue
    try:
        if 'jasmine' in p.read_text(errors='ignore').lower() and t not in ('CLAUDE.md', 'tests/capacitor_ios.py', 'tests/privacy_policy.py'):
            names.append(t)
    except Exception:
        pass
check('no personal name in tracked files', not names, str(names))

print(f'\n{len(passed)} passed, {len(failed)} failed')
sys.exit(1 if failed else 0)
