# KeyPlover web lab

Every run starts with an empty stock Vaultwarden and separate synthetic workspace accounts. Only invented data belongs here. The workspace cannot decrypt the personal vault, recover its master password or access OpenBao.

## Prepare the lab

Use Linux AMD64 with Python 3.12 or 3.13, local Docker Engine on a Unix socket, OpenSSL, a recent Chromium on PATH as `chromium`, iproute2 and util-linux with unprivileged user and network namespaces enabled. Prepare dependencies while connected, then run the lab in a private desktop terminal.

```sh
./kplo pull --web
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: fido2==2.3.0
./kplo ui
```

With uv, use `uv venv .venv` and `uv pip install fido2==2.3.0` before activation instead. The automated drill uses the hash-pinned browser image and needs no host Python packages or physical key.

## Sign in and open the vault

1. Type `alice` at the launcher prompt to show the initial workspace password. In another private terminal, run `./kplo factor RUN_NAME alice` with the printed run name. Sign in with the username, password and six-digit code. Each 30-second step is accepted once.
2. Select **Personal vault → Open web vault**. In the separate Vaultwarden window, create a synthetic account such as `trial@example.com` with a distinct invented master password. Add a login, lock from the profile menu and reopen it in the stock web vault. Only enter the master password in the stock window at `https://127.0.0.1:8443`. KeyPlover runs on a separate localhost origin.
3. **Lock each window independently.** Workspace logout, expiry, revocation and recovery have no control over a Vaultwarden session. Use a separate profile per person. Type `new` to open another temporary Chromium profile. Choosing another workspace account in the same profile could leave the original personal vault open.
4. Type `quit` to remove the lab. Closing a window alone leaves it running. Images and build cache remain. No host port is published.

Workspace sessions expire after five idle minutes or 30 minutes total. Background checks never renew the idle timer. Account access lasts one hour. Revocation applies on the next request and the page checks every ten seconds and on return to the foreground.

## Security keys and workspace recovery

For a manual trial use a dedicated test FIDO2 roaming key with user verification. The browser may prompt for its PIN or biometric. Never use a production credential. The automated test uses Chromium virtual CTAP2 USB devices.

1. Open **Sessions → Add security key**. Confirm your workspace password, then follow the browser prompt. Enrollment signs out all workspace sessions. Save the single-use recovery code offline, separately from your password and key. It is displayed once.
2. Choose **Security key** at sign-in. Use your workspace password and registered key. TOTP no longer works for that account.
3. If the key is lost, choose **Replace a lost security key**. Supply your password and recovery code and register a different key.
4. If the password is lost, choose **Reset a forgotten password**. Supply the recovery code, choose a new synthetic password of at least 16 characters and verify with the registered key. The launcher only shows the original password, which no longer works.
5. Either recovery operation ends all workspace sessions, clears pending challenges and replaces the recovery code. Save the new code and sign in again. Losing both factors, or losing one without the recovery code, requires restarting this disposable lab. There is no administrator override.

## Try collaborative review

- As **alice**, edit the development preview under Projects and submit the revision.
- Open a new profile as **casey**. Inspect the resolved message, mark the revision reviewed and approve it.
- As **admin**, require a second approval or revoke Casey in Team. Changing the policy clears the votes. Revocation ends Casey's sessions and invalidates their vote.
- As **audit**, inspect the log without gaining access to anyone else's personal items.

The [team rules](CONFIGURATION.md#synthetic-accounts-and-teams) are shared with the CLI. This lab creates a fresh dev workspace. Use the [service drills](README.md#try-it) for machine credentials and disaster recovery.

## Verification

Run `python3 -m unittest discover -s tests` and, after image preparation, `./tests/web.sh`. The drill inspects browser requests for synthetic plaintext markers, reopens a saved login in a fresh stock browser context and inspects protected fields in a disposable Vaultwarden backup. It also checks WebAuthn origin, expiry, replay, key replacement, password reset, session invalidation, TOTP custody and collaborative review.

Read the [security limitations](SECURITY.md#browser-lab) before extending this prototype. Workspace recovery is independent of [service disaster recovery](RECOVERY.md).
