# KeyPlover Studio 0.2.0-alpha.1

December 20, 2026 · Private synthetic trial

- Owner and invitation setup now accept mixed-case ASCII account names. Leading and trailing spaces are trimmed. Login, security key enrollment and recovery use the same lowercase account identity. Existing accounts retain their IDs and permissions.
- Setup presents account, security and completion as a three-step process. Each field reports its own validation errors.
- Workspace passwords remain case-sensitive and require at least 16 characters. Personal vault credentials and encryption are unchanged.

Use Chromium on the paired installation computer for initial setup. The personal vault requires credentialless iframe support. No database migration or reset is required.
