# Private first-run trial

This profile is for synthetic testing on an isolated ARM64 host. It starts with no memberships, personal accounts, projects or preconfigured authenticators. The disposable CLI and preview remain separate. Do not copy their state into this deployment.

## Topology

The site needs two exact private HTTPS hosts and a trusted reverse proxy. Forward both hosts with their Host headers intact to the edge service on port 8080. Publish no container ports. Use dedicated sibling hosts on the same HTTPS site, with a different origin for each service. The workspace issues a short-lived, single-use pass for a sandboxed iframe. Chromium uses a credentialless frame. Firefox uses the dedicated vault origin and its normal browser storage. Use a separate private browser profile per tester. On successful redemption the server requests a storage and cache clear for the vault origin. Closing the vault revokes grants for the workspace session. The dedicated vault origin exchanges it for a host-only session cookie. The edge checks the session for vault requests and strips that cookie before forwarding to Vaultwarden. Registration is enabled inside the private network, so never expose the upstream service directly. Do not log request bodies, authorization headers or cookies.

The isolated authenticator stores seeds and consumed time steps separately. Only enrollment returns a new seed. Verification runs over a Unix socket. The service has no network interface beyond loopback. Browser-side item encryption and the stock registration client use the personal account's separate master password.

## Installation contract

Build from the repository root with the Studio Dockerfile and VAULT_HOST build argument. Tag the image as specified in compose.yaml. Supply WORKSPACE_HOST and VAULT_HOST as bare DNS names at runtime. Select the repository root as the Compose project directory. Set `PROXY_NETWORK` to the external Docker network shared with your reverse proxy. Set `PRIVATE_SUBNET` to a non-overlapping private subnet in CIDR notation. Verify the ARM64 image digests before deployment. Create private state directories named workspace, factor, channel and vault under state. Set mode 0700 and give the first three to UID and GID 10001. Keep the parent private. Keep runtime data out of Git and the build context.

## Browser enrollment

Provision the installation computer with the loopback verifier during deployment. Run `studio/installer.py` as a user service with the exact workspace DNS name and existing pinned SSH destination as its two arguments. This profile expects the Studio OrbStack service name and CLI path in the verifier. Restrict its use to a trusted single-user workstation. The verifier listens on 127.0.0.1 port 18768, accepts a request from the paired browser window and obtains a short-lived setup grant over SSH. No clipboard or user-facing code is needed. It exits after observing the first membership. The server independently refuses new owner grants after enrollment. No other computer should be provisioned during setup.

On that computer open the HTTPS workspace in Chromium, choose the owner username and a unique test password, and allow the brief verification window. Scan and verify the authenticator within ten minutes. Before confirming, expand the manual setup key and record it offline if you need to restore the authenticator. The print button uses the browser print dialog. Select Save as PDF for a one-page sheet with the workspace URL, account name and blank lines for private details. The sheet contains no passwords, seeds or recovery codes. Store it separately from passwords. Sessions offers another copy after sign-in. There is no email reset for an account with only TOTP. Hardware key enrollment changes the sign-in method and supplies an offline recovery code. A new code invalidates any earlier one.

Choose Create personal vault to register a separate synthetic account. Close setup and open the vault with that account. The custom client supports PBKDF2 logins without an additional Vaultwarden second factor. Configure workspace MFA in KeyPlover. Use Team to invite a separate reviewer and Projects to create the single development project. No production secret service is connected.

## Operations

Application restart invalidates sessions. Preserve all state directories together, including the independent authenticator and vault data. Stop writers before a cold backup. A restart check does not verify disaster recovery. Before retiring a proxy route, preserve the current configuration and remove only the two trial hosts. Never reuse rehearsal data for the first owner.
