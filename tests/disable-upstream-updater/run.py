"""Check the disabled updater configuration and optionally exercise a built bundle."""

import argparse
from pathlib import Path
import plistlib
import re
import subprocess
import tempfile


def check_plist(info):
    for key in ("SUFeedURL", "SUPublicEDKey"):
        assert key not in info, f"Unexpected updater configuration: {key}"
    assert info.get("SUEnableAutomaticChecks") is False


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--bundle", type=Path, help="Run the production checkers with a built app's plist and Sparkle library")
parser.add_argument("--sparkle-framework-dir", type=Path, help="Build products directory containing Sparkle.framework with headers")
args = parser.parse_args()
if args.bundle and not args.sparkle_framework_dir:
    parser.error("--bundle requires --sparkle-framework-dir")
root = Path(__file__).resolve().parents[2]
macos = root / "Limelight/macOS"
sparkle = (macos / "Helpers/SparkleUpdateManager.swift").read_text()
settings = (macos / "ViewControllers/SettingsAppPane.swift").read_text()
app_delegate = (macos / "AppDelegateForAppKit.m").read_text()
search = (macos / "ViewControllers/SettingsView.swift").read_text()
release_checker = settings[settings.index("struct ReleaseAsset:"):settings.index("struct AboutUpdatesSettingsPage:")]

check_plist(plistlib.loads((macos / "Supporting Files/Info.plist").read_bytes()))
assert re.search(r"private override init\(\) \{\s+super.init\(\)\s+guard UpdateSourcePolicy.isConfigured else \{ return \}", sparkle)
assert re.search(r"func checkForUpdates\(\) \{\s+guard UpdateSourcePolicy.isConfigured else \{ return \}", sparkle)
assert re.search(r"func check\(\) \{\s+guard UpdateSourcePolicy.isConfigured,", release_checker)
assert re.search(r"installUpdateMenuItem \{\s+if \(!\[SparkleUpdateManager isUpdateCheckingConfigured\]\)", app_delegate)
assert re.search(r"if UpdateSourcePolicy.isConfigured \{\s+AboutUpdateCard\(", settings)
assert 'UpdateSourcePolicy.isConfigured || entry.pane != .about' in search
assert '["Check Automatically", "Check for Updates"].contains(entry.titleKey)' in search
assert "struct UpdatesSettingsPage:" not in settings
print("PASS: no configured feed or key; both checkers and all update controls are gated", flush=True)

if args.bundle:
    bundle = args.bundle.resolve()
    info = plistlib.loads((bundle / "Contents/Info.plist").read_bytes())
    check_plist(info)
    frameworks = bundle / "Contents/Frameworks"

    with tempfile.TemporaryDirectory(prefix="moonlight-updater-test-") as directory:
        scratch = Path(directory)
        contents = scratch / "UpdaterFixture.app/Contents"
        executable = contents / "MacOS/updater-fixture"
        executable.parent.mkdir(parents=True)
        info["CFBundleExecutable"] = executable.name
        (contents / "Info.plist").write_bytes(plistlib.dumps(info))
        checker_source = scratch / "ReleaseUpdateChecker.swift"
        checker_source.write_text("import Foundation\nimport Combine\nimport Sparkle\n" + release_checker)
        subprocess.run([
            "xcrun", "swiftc", "-swift-version", "5", "-F", str(args.sparkle_framework_dir.resolve()),
            "-Xlinker", "-rpath", "-Xlinker", str(frameworks),
            str(macos / "Helpers/SparkleUpdateManager.swift"), str(checker_source),
            str(Path(__file__).with_name("fixture.swift")), "-o", str(executable),
        ], check=True, timeout=60)
        subprocess.run([str(executable)], check=True, timeout=10)
