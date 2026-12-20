# KeyPlover web lab

The interface now stores personal logins in a disposable **stock Vaultwarden** instance. A dedicated client uses the stock Bitwarden CLI for encryption, decryption and sync. The workspace database has no personal item table and no authenticator seeds. Every run starts empty. Use invented data only.

## Prepare the lab

Use Linux AMD64, Python 3.10+ with scrypt, local Docker Engine on a Unix socket, Chromium on PATH as `chromium`, OpenSSL, iproute2 and util-linux with unprivileged user and network namespaces enabled. Run the following in a private desktop terminal from the checkout.

```sh
./kplo pull --web
./tests/bw.sh
```

These preparation steps require network access. The second downloads the [upstream Linux AMD64 CLI release](https://github.com/bitwarden/clients/releases/tag/cli-v2026.10.1) using curl and unzip. It verifies the archive and binary SHA-256 digests and prints a temporary directory. If you already have that exact binary on PATH, skip the download. Otherwise prepend the printed directory to PATH in the launching shell.

```sh
export PATH="/path/printed/by/the/installer:$PATH"
./kplo ui
```

Only the binary is mounted. The lab never reads your Bitwarden profile. No host port is published. The browser and workspace share a loopback-only namespace. The personal client shares a different loopback with Vaultwarden. The authenticator has its own offline container. The web lab never starts OpenBao or issues workload credentials.

## Sign in and unlock separately

1. The launcher prints a random run name and two example commands. Type `alice` at the KeyPlover prompt to see the generated **workspace password**. Sign in as alice in the new Chromium profile.
2. In a separate private terminal, use `./kplo factor RUN_NAME alice` with that run name. Enter the six-digit code in Chromium. Each 30-second step is accepted once. Only the authenticator container holds the seeds. A missing custodian blocks new sign-ins.
3. You can now use Projects and Sessions with the personal vault locked. To unlock, run `./kplo personal RUN_NAME alice` in the separate terminal. Enter the one-time grant within 90 seconds. A new grant replaces the previous one. An incorrect submission consumes the outstanding grant. The first unlock provisions a synthetic account with the stock web client and may take several seconds.
4. Choose **New item**. Add an invented site, username and note. A fresh password is generated inside the personal client. Use Edit to change fields, generate a replacement or move the item to trash. Use the refresh icon to sync before editing from another browser. Concurrent updates to the same personal item are outside the collaboration model.
5. Choose **Lock personal vault**. Reopening requires a new grant. Switching to workspace or session views also requests a lock. A fresh client downloads and decrypts the saved items. Press **/** to search by title, username, website or tag. Password reveal hides after 12 seconds or when the tab becomes hidden. Copy uses the desktop clipboard.
6. Type `new` at the original prompt to open a separate profile. Sign in as another test user or sign in again as Alice with a fresh code. Use Sessions to sign out a browser. Use the profile lock button to end the current workspace session.
7. Type `quit` at the original prompt to remove the lab. Closing a window alone leaves the lab running. The CLI installer directory, Docker images and build cache remain available for reuse.

Workspace sessions expire after five idle minutes or 30 minutes total. Background checks never renew the idle timer. Account access lasts one hour. The personal client independently drops inactive sessions after five minutes. Revocation applies on the next request and the page checks every ten seconds and on return to the foreground. Refresh workspace views to see other users' edits.

## Try collaborative review

- As **alice**, edit the development preview under Projects and submit the revision.
- Open a new profile as **casey**. Inspect the resolved message, mark the revision reviewed and approve it.
- As **admin**, require a second approval or revoke Casey in Team. Changing the policy clears the votes. Revocation ends Casey's sessions and invalidates their vote.
- As **audit**, inspect the log without gaining access to anyone else's personal items.

The [team rules](CONFIGURATION.md#synthetic-accounts-and-teams) are shared with the CLI. This lab creates a fresh dev workspace. Use the [service drills](README.md#try-it) for machine credentials and disaster recovery.

## Verification

Run `python3 -m unittest discover -s tests` for offline tests and `./tests/web.sh` after preparation for an isolated Chromium walkthrough. It exercises separate accounts, personal lock, password rotation, sync, review, revocation and mobile deletion. It checks for plaintext fixture markers in the workspace and Vaultwarden backup, inspects encrypted item fields and confirms that a fresh stock web client can read the saved note. It also checks the verification-only MFA channel, replay rejection and loss of the custodian.

All containers and their private sockets are local. A single trusted Docker administrator can exercise both custody commands. See [security limitations](SECURITY.md#browser-lab) before extending this prototype.
