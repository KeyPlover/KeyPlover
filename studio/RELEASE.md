# KeyPlover Studio 0.2.0-alpha.2

This pre-release is for isolated testing with synthetic credentials only.

- Setup now shows a compact step count and a single progress bar.
- Studio can open and create personal vaults in Firefox. Chromium retains its credentialless frame. Both paths use the separate vault origin, sandbox and session-bound access checks.
- Closing the vault revokes vault grants for that workspace session, including other tabs.

Use dedicated sibling HTTPS hosts and a separate browser profile per tester. Firefox uses normal origin storage. See the [Studio guide](README.md) for deployment requirements. The loopback lab still requires Chromium.

No database migration or reset is needed. After an upgrade, sign in again with your existing workspace account and authenticator. Choose **Create personal vault** once with a separate synthetic email and master password. Then close setup and choose **Open vault**.
