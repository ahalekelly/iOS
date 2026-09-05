# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Sign the personal iPhone build using locally stored UDID Registrations assets."""
import argparse
from fnmatch import fnmatchcase
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import secrets
import shlex
import shutil
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("app", type=Path)
parser.add_argument("signing_assets", type=Path)
args = parser.parse_args()
os.umask(0o077)
root = Path(__file__).resolve().parent.parent


def run(command):
    result = subprocess.run(command, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"{command[0]} failed: {result.stderr.decode()}")
    return result.stdout


profile_path = args.signing_assets / "development.mobileprovision"
profile = plistlib.loads(run([
    "openssl", "smime", "-verify", "-inform", "DER", "-noverify", "-in", str(profile_path),
]))
allowed = profile["Entitlements"]
app_id = allowed["application-identifier"]
team = profile["TeamIdentifier"][0]
bundle_id = app_id.removeprefix(team + ".")
info = plistlib.loads((args.app / "Info.plist").read_bytes())
if info["CFBundleIdentifier"] != bundle_id:
    raise RuntimeError("The compiled app identifier does not match the provisioning profile")
password_match = re.search(
    r"Password:\s*(\S+)", (args.signing_assets / "development-instructions.txt").read_text(),
)
if not password_match:
    raise RuntimeError("Certificate password missing from vendor instructions")
password = password_match.group(1).rstrip(")")
identity = hashlib.sha1(profile["DeveloperCertificates"][0]).hexdigest().upper()
scratch = Path(tempfile.mkdtemp(prefix="homeassistant-personal-signed-", dir="/private/tmp"))
app = scratch / "Payload" / args.app.name
shutil.copytree(args.app, app)


def entitlements(kind):
    source = (root / "Configuration/Entitlements" / f"{kind}-ios.entitlements").read_text()
    values = plistlib.loads(source.replace("$(AppIdentifierPrefix)", team + ".").encode())
    values.update({
        "application-identifier": app_id,
        "com.apple.developer.team-identifier": team,
        "get-task-allow": True,
    })
    for key, value in values.items():
        permitted = allowed[key]
        if isinstance(value, list):
            patterns = permitted if isinstance(permitted, list) else [permitted]
            valid = all(any(fnmatchcase(item, pattern) for pattern in patterns) for item in value)
        else:
            valid = value == permitted
        if not valid:
            raise RuntimeError(f"Provisioning profile does not authorize {key}")
    path = scratch / f"{kind}.entitlements"
    path.write_bytes(plistlib.dumps(values))
    return path


main_entitlements = entitlements("App")
extension_entitlements = entitlements("Extension")
original_keychains = shlex.split(run(["security", "list-keychains", "-d", "user"]).decode())
keychain = scratch / "signing.keychain-db"
keychain_password = secrets.token_hex(24)
try:
    run(["security", "create-keychain", "-p", keychain_password, str(keychain)])
    run(["security", "unlock-keychain", "-p", keychain_password, str(keychain)])
    run(["security", "list-keychains", "-d", "user", "-s", str(keychain), *original_keychains])
    run([
        "security", "import", str(args.signing_assets / "development.p12"), "-k", str(keychain),
        "-P", password, "-T", "/usr/bin/codesign",
    ])
    run([
        "security", "set-key-partition-list", "-S", "apple-tool:,apple:,codesign:",
        "-s", "-k", keychain_password, str(keychain),
    ])
    signing = ["codesign", "--force", "--sign", identity, "--keychain", str(keychain)]
    libraries = [*app.rglob("*.framework"), *app.rglob("*.dylib")]
    for library in sorted(libraries, key=lambda path: len(path.parts), reverse=True):
        run([*signing, str(library)])
    for extension in app.glob("PlugIns/*.appex"):
        extension_info = plistlib.loads((extension / "Info.plist").read_bytes())
        if not extension_info["CFBundleIdentifier"].startswith(bundle_id + "."):
            raise RuntimeError("Extension identifier does not belong to the personal app")
        shutil.copyfile(profile_path, extension / "embedded.mobileprovision")
        run([*signing, "--generate-entitlement-der", "--entitlements", str(extension_entitlements), str(extension)])
    shutil.copyfile(profile_path, app / "embedded.mobileprovision")
    run([*signing, "--generate-entitlement-der", "--entitlements", str(main_entitlements), str(app)])
    run(["codesign", "--verify", "--deep", "--strict", str(app)])
finally:
    run(["security", "list-keychains", "-d", "user", "-s", *original_keychains])
    if keychain.exists():
        run(["security", "delete-keychain", str(keychain)])
    if shlex.split(run(["security", "list-keychains", "-d", "user"]).decode()) != original_keychains:
        raise RuntimeError("Normal keychain search list was not restored")

ipa = scratch / "HomeAssistant-Personal.ipa"
run(["ditto", "-c", "-k", "--keepParent", str(scratch / "Payload"), str(ipa)])
result = {"app": str(app), "ipa": str(ipa), "bundle_id": bundle_id, "signature_verified": True}
(scratch / "result.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
