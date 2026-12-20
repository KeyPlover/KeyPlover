# KeyPlover web lab

Every run starts with an empty stock Vaultwarden and separate synthetic workspace accounts. Only invented data belongs here. The workspace cannot decrypt the personal vault, recover its master password or access OpenBao.

## Prepare the lab

Use Linux AMD64 with Python 3.12 or 3.13, local Docker Engine on a Unix socket, OpenSSL, a Chromium build supporting credentialless frames and WebAuthn JSON methods on PATH as `chromium`, iproute2 and util-linux with unprivileged user and network namespaces enabled. Prepare dependencies while connected, then run the lab in a private desktop terminal.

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
2. Choose **Personal vault → Create test vault**. The stock Vaultwarden client opens inside KeyPlover. Use a synthetic address such as `trial@example.com` and a distinct invented master password. Enter that password only in the Vaultwarden form. Create a login and inspect it. The vault account is independent of your workspace identity.
3. Choose **Close vault** or switch to Projects from the menu. Reopen with **Open vault** and sign in again. The frame uses temporary storage tied to this document. Closing it reloads the workspace to discard that storage. Activities inside the vault do not renew workspace idle time. Save edits before leaving. Closing a view does not revoke independent Vaultwarden sessions. Type `new` to open a separate temporary profile.
4. Type `quit` to remove the lab. Closing a window alone leaves it running. Images and build cache remain. No host port is published.

Workspace sessions expire after five idle minutes or 30 minutes total. Background checks never renew the idle timer. Account access lasts one hour. Revocation applies on the next request and the page checks every ten seconds and on return to the foreground.

## Security keys and workspace recovery

For a manual trial use a dedicated test FIDO2 roaming key with user verification. The browser may prompt for its PIN or biometric. Never use a production credential. The automated test uses Chromium virtual CTAP2 USB devices.

1. In **Sessions → Add security key**, confirm your workspace password. Register the key and verify it again. The second prompt proves the new key works. Save the single-use recovery code offline, apart from your password and keys. The display clears after two minutes.
2. Choose **Security key** at sign-in. Use your workspace password and a registered key. TOTP no longer works for this account. **Sessions** marks the key used by this browser.
3. Choose **Add spare key**. Confirm your password and use a registered key. Swap to the spare when prompted, then register it and complete the verification prompt. Repeat up to five total keys. Store spares separately.
4. To retire a lost key, sign in with a spare. Select **Remove** next to the lost key and verify with a key you are keeping. The last key cannot be removed. Use **Replace recovery code** if the old code might be compromised.
5. If all keys are lost, choose **Replace a lost security key** at sign-in. Enter the password and recovery code. A successful registration and fresh assertion retire **all** old keys. Canceling before verification keeps the old credentials and code usable.
6. If the password is lost, choose **Reset a forgotten password**. Supply the recovery code, choose a new synthetic password of at least 16 characters and verify with a registered key. The launcher only shows the original password, which no longer works.

Every successful key change, code replacement or recovery ends all workspace sessions, clears pending challenges and rotates the recovery code. Save the new code and sign in again. Losing both factors, or losing one without a spare or recovery code, requires restarting the disposable lab. There is no administrator override. Recovery never unlocks Vaultwarden.

### Physical validation still pending

The automated test substitutes virtual USB devices. A future hardware trial needs two dedicated test keys with user verification. Follow steps 1–4 in the isolated desktop lab, unplug the first key, sign in with the spare and retire the first. Verify the removed key cannot sign in and the retained one still works. Cancel a replacement before the second prompt, then confirm the current key still signs in. Record only pass or fail, device model and browser version. Keep PINs, codes, device identifiers and credential material out of reports.

## Try collaborative review

- As **alice**, edit the development preview under Projects and submit the revision.
- Open a new profile as **casey**. Inspect the resolved message, mark the revision reviewed and approve it.
- As **admin**, require a second approval or revoke Casey in Team. Changing the policy clears the votes. Revocation ends Casey's sessions and invalidates their vote.
- As **audit**, inspect the log without gaining access to anyone else's personal items.

The [team rules](CONFIGURATION.md#synthetic-accounts-and-teams) are shared with the CLI. This lab creates a fresh dev workspace. Use the [service drills](README.md#try-it) for machine credentials and disaster recovery.

## Verification

Run `python3 -m unittest discover -s tests` and, after image preparation, `./tests/web.sh`. The drill inspects browser requests for synthetic plaintext markers, reopens a saved login in a fresh stock browser context and inspects protected fields in a disposable Vaultwarden backup. It checks frame isolation and teardown, WebAuthn origin, expiry, replay, spare sign-in, retained-key removal, interrupted replacement, recovery rotation, password reset, session invalidation, TOTP custody and collaborative review.

Read the [security limitations](SECURITY.md#browser-lab) before extending this prototype. Workspace recovery is independent of [service disaster recovery](RECOVERY.md).
