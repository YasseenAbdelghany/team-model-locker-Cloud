# proxy/ · Caddy reverse proxy

**Owner:** Arsany Refaat Fathy · **Issues:** CORE-04, BONUS-01e

`Caddyfile` for the `proxy` service, the only container that publishes ports (80 and 443).

| Route | Upstream | When |
|---|---|---|
| `/*` | `api:8000` | CORE-04 |
| `/mcp*` | `mcp:8001` | Bonus only |

## Things to know

- Read the site address from the environment (`{$SITE_ADDRESS}`), so the same file works for `localhost` and the EC2 domain.
- With `localhost`, Caddy serves HTTPS from its own local CA; use `curl -k` or plain HTTP for local tests.
- On EC2, Caddy obtains a certificate automatically once the domain resolves to the instance and the ports are open.
- **Persist Caddy's `/data` and `/config` in named volumes.** Otherwise every recreation requests a new certificate and can hit the certificate authority's rate limits.
- MCP uses streaming responses; disable response buffering on that route (`flush_interval -1`).
