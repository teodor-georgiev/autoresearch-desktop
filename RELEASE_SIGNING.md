# Trusted distribution and signed updater

The published v0.1.0 is unsigned. SHA-256 integrity receipts protect against accidental corruption, not publisher impersonation. Do not equate ad-hoc macOS signatures with Developer ID notarization.

## Release isolation

An explicitly requested release uses the immutable `release/v<version>` tag, with a matching release-request.json. Native build and promotion workflows select the exact commit and release ref. Ordinary branch pushes cannot cancel these release candidates. The publisher creates the actual public `v<version>` release only after native verification and remote asset digest checks. Never move a released tag or overwrite its assets.

## Credential-dependent steps (not provisioned)

- Windows: obtain an authorized trusted Authenticode signing service or certificate. Configure Tauri's supported signCommand / signing identity in a protected release environment. Verify final installer and executable with Get-AuthenticodeSignature; require Status Valid and a pinned approved signer identity. A local self-signed certificate is not a trusted publisher signature.
- macOS: enroll in Apple Developer Program, provision Developer ID Application and notarization credentials in a protected environment, use Tauri's Apple signing configuration. Require codesign --verify --deep --strict on the app, spctl --assess --type execute and xcrun stapler validate for notarized distribution. An unsigned/ad-hoc candidate remains labeled accordingly.
- Updater: generate and securely escrow a dedicated Tauri updater signing key only with owner approval; install the public key in the native client, configure createUpdaterArtifacts and the signed update manifest. Keep private key out of source, logs and distributed packages. Verify version-bound signatures, reject invalid/older packages, preserve workspace and block installation during active research. Use isolated synthetic keys to exercise tampered/missing-signature rejection before any real rollout. Linux .deb installation remains package-manager controlled.
- No production credentials are generated, requested, uploaded or rotated by this change. No paid enrollment or purchases. Existing checksum-only staging remains manual.

References:
https://v2.tauri.app/distribute/sign/windows/
https://v2.tauri.app/distribute/sign/macos/
https://v2.tauri.app/plugin/updater/

## Disposable-key interoperability test

Run `python tools/updater-signature-test/exercise.py` with Node, Cargo and Python installed. Uses the pinned official Tauri CLI 2.13.0 to generate disposable password-protected test keys and sign a synthetic artifact with --app-version. The separate pinned Minisign verifier checks the artifact and signed version, rejects a wrong key, tampered payload, tampered version, wrong announced version and absent signature. Test keys live only in a temporary directory, never in the app, git or CI logs. The CI test uses no signing secrets. This is a compatibility harness, not a production updater installation or a substitute for the official updater plugin. Production builds remain unsigned until authorized key provisioning, native plugin integration with requireSignedVersion and safe installation/restart policy are independently verified.

## Native signature-enforced staging (development candidate)

The native binary and offline interoperability harness now share the same bounded streaming Minisign verification module. At build time, an authorized public key may be supplied as AUTORESEARCH_UPDATER_PUBLIC_KEY (the base64 Tauri .pub text). The native shell strips any inherited verifier override, exposing only its own executable to the backend when a nonempty key was compiled in. A trusted-key build requires the exact release package's .sig asset, verifies its GitHub digest and then validates the native artifact signature and signed version before atomic staging. Failure leaves an existing staged package untouched and cleans temporary files. No arbitrary installer invocation or restart is provided. Settings distinguish updater-key verification from OS publisher verification. The existing unsigned stable release is unchanged. No production key or signed release feed has been provisioned; actual automatic installation is not enabled. The harness tests the shared code with disposable keys and a multi-chunk synthetic payload. Full native candidate CI and browser regression remain necessary before merging.
