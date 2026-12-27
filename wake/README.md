# Wolfeus LakeHouse wake service

Deploy the Worker on Cloudflare Free with the Git integration pointing at the `wake` directory. Use `npx wrangler@4 deploy` for deployment. The SQLite Durable Object holds a daily count and the last start time for each assistant.

Set `GITHUB_TOKEN` as a Worker secret. Use a fine-grained token scoped to the AI repository with Codespaces read permission and Codespaces lifecycle admin write permission. Set `LYRA_CODESPACE` to the existing Codespace name. The service starts only the configured machine. Keep port 8000 public and confirm the Codespace starts the chat automatically on restart.

Verify `/lyra` from a stopped Codespace before linking it on the website. The launcher polls until the public chat is reachable and then opens /trigger. Only GitHub receives the token. The Worker never receives chat messages. Each assistant has a three-minute cooldown and a limit of four start attempts per UTC day. Running machines are accessible even after the cap.

For REED, configure `REED_CODESPACE` with its own Codespace once it serves the same public port and /trigger interface. Test `/reed` before adding a link. Give the token access to the REED repository if separate.
