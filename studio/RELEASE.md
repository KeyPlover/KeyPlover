# KeyPlover Studio 0.3.0-alpha.1

This pre-release is for isolated testing with synthetic credentials only.

- Follow four steps in KeyPlover to create a workspace account, enroll an authenticator, create or unlock a personal vault and print an Emergency Kit.
- The browser generates and wraps the vault keys on the dedicated vault origin. The workspace receives a completion signal after a successful unlock and sync.
- Print the one-page Emergency Kit or save it as a PDF. Record the manual authenticator key offline during step two. Passwords, keys and vault email stay off the generated sheet.
- Resume interrupted setup after sign-in. Existing members can create a vault from Personal vault without repeating workspace enrollment.

See the [Studio guide](README.md) for private HTTPS hosting and browser requirements. Use a separate profile per tester. This prototype has not undergone independent security review.
