# mcp/ · MCP server (bonus)

> Optional bonus work. Starts only after the core project works on EC2 and the instructor has approved it. See BONUS-01.

**Owners:** Mostafa (tools, BONUS-01b), Muhammed (authentication, BONUS-01c), Arsany (container and proxy, BONUS-01e)

A separate container in the Compose stack, served by Caddy at `https://<domain>/mcp` over the **Streamable HTTP** transport. It calls the application API on the internal network and **never touches the database directly**.

| Tool | Kind | Purpose |
|---|---|---|
| `list_dataset_versions` | read | Find dataset versions by artifact name |
| `rank_runs` | read | Leaderboard for one dataset version and metric |
| `get_run` | read | One run with its exact versions |
| `promote_release` | write | Promote a run's checkpoint to release (lead tokens only) |

Every request needs `Authorization: Bearer <token>`; the token maps to one user and role. Missing or invalid tokens get `401`.
