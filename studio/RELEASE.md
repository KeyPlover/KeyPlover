# KeyPlover Studio 0.3.0-alpha.3

This pre-release is for isolated testing with invented credentials only.

- Sign in to the workspace with a discoverable passkey. Password and second-factor sign-in remain available.
- Follow the optional guide after onboarding or sign-in. Choose Not now to skip this session or select Don’t show this again to remember your choice across browsers.
- Add and remove passkeys in Sessions after signing in with a password and second factor. Removing a passkey ends its sessions.
- Edit encrypted items with grouped fields, clearer icons and suggestions from existing tags.

Your personal vault still requires its separate master password. Back up the entire installation before upgrading. Keep the same workspace hostname for existing passkeys. This build adds passkey and guide preference tables. Reconcile revoked credentials before serving a restored database.

See the [Studio guide](README.md) for private HTTPS hosting and browser requirements. Virtual authenticators were used in testing. This prototype has not undergone independent security review.
