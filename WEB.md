# KeyPlover web lab

Run `./kplo ui` from the repository root in a private desktop terminal. The interactive launcher uses Linux, Python 3.10+ with scrypt, Chromium on PATH as `chromium`, OpenSSL, iproute2 and util-linux with unprivileged user and network namespaces enabled. No Docker daemon or package download is required for this interactive mode. If namespaces are unavailable, the launcher stops. Do not expose the server on a host network.

## Sign in and explore

1. A new Chromium profile opens. Type `alice` at the **terminal prompt** to display Alice's random test password. Use `alice` as the account in the browser.
2. Type `code alice` at the terminal. Enter the six-digit code before it expires. Wait for the next 30-second interval if you already used that code. All accounts expire one hour after initialization.
3. Press **/** to search by title, username, website or tag. Star an item, create a login or edit its notes. The server generates all login passwords. Reveal hides again after 12 seconds or when the tab becomes hidden. Copy uses the desktop clipboard.
4. Type `new` in the terminal for a separate browser profile. Sign in as another test user or sign in again as Alice with a fresh code. Under **Sessions**, sign out a single browser or all others. The lock button signs out the current session.
5. Type `quit` at the terminal to terminate the lab and remove its temporary profiles and database. Closing a window alone leaves the lab running.

Sessions expire after five minutes without an authenticated activity request or 30 minutes total. Background checks never renew the idle timer. Server revocation applies to the next request. The page checks every ten seconds and when it returns to the foreground. Refresh a workspace view to see other users' edits.

## Try collaborative review

- As **alice**, edit the development preview under Projects and submit the revision.
- Open a new profile as **casey**. Inspect the resolved message, mark the revision reviewed and approve it. A reviewer can withdraw their own vote.
- As **admin**, require a second approval or revoke Casey in Team. Changing the policy clears the votes. Revocation ends Casey's sessions and invalidates their vote. Refresh Alice's Projects view to verify the result.
- As **audit**, inspect the audit log. The auditor can see membership and activity without gaining access to anyone else's personal items.

The [team rules](CONFIGURATION.md#synthetic-accounts-and-teams) are shared with the CLI. This lab creates a fresh dev workspace. It does not open an existing CLI database, execute workloads or connect to a real vault. Use the separate service drills in the [README](README.md) for stock Vaultwarden and OpenBao.

## Verification

Run `python3 -m unittest discover -s tests` for offline tests. After `./kplo pull --web`, run `./tests/web.sh` for an offline browser walkthrough on Docker's none network. It uses separate Chromium contexts, tests desktop and mobile layouts, and never prints credentials or captures screenshots by default. See [security limitations](SECURITY.md#browser-lab) before extending the demo.
