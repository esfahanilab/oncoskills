# OncoSkills Layer 2 — Zero-Cost Remote Streamable HTTP MCP (Cloudflare Worker)

Deploy a globally distributed, $0/month **Streamable HTTP MCP** endpoint for OncoSkills (`v2026.Q4`) on Cloudflare Workers (100,000 requests/day free tier, zero cold-start sleep).

## 1-Command Deploy
```bash
# Ensure bundle_data.js is up to date (generated automatically by scripts/build_static_web.py)
npx wrangler login
npx wrangler deploy
```

Your live remote MCP URL will be:
`https://oncoskills-mcp.<your-subdomain>.workers.dev/mcp`

## Optional Authentication (Bearer Token)
```bash
npx wrangler secret put MCP_AUTH_TOKEN
```

## Self-Hosted Python Alternative (Zero Dependencies, Supports Username/Password)
To run a self-hosted Streamable HTTP MCP server on a Stanford VM, Docker container, Railway, Render, or Modal with HTTP Basic username/password or Bearer token authentication:
```bash
oncoskills mcp --transport http --host 0.0.0.0 --port 8766 --auth-token "$ONCOSKILLS_MCP_TOKEN" --no-local-paths
# or with username/password:
oncoskills mcp --transport http --host 0.0.0.0 --port 8766 --basic-auth collaborator:strongpass --no-local-paths
```
