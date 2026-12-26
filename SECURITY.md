# Security

Early single-owner release. Run locally by default. Treat the agent, computer, browser profile and media as trusted. No multitenant isolation is provided. Keep secrets out of git, logs, reports and issue attachments. Never expose a local Wrangler dev server or Ollama endpoint to the network. Enable GitHub secret scanning and push protection on a public repository.

The static samples are public. API access uses an eight-hour HTTP-only session or separate agent bearer credential. Production requires HTTPS. Mutations check same origin and a custom header. OAuth uses one-time state and PKCE. Refresh tokens and upload session URLs use AES-GCM. The agent can read owner assets and submit output, so rotate its key if the host is lost. Invalidate sessions, revoke Google grants and reconcile pending jobs after suspected compromise. Avoid untrusted files. Format checks do not sandbox decoders. Keep FFmpeg and Pillow patched, and run without privileges.

Report issues privately using the repository's private security advisory feature when enabled. Do not include channel data, OAuth responses or raw videos. This release has not undergone a production security audit.
