# agent/ · In-app AI agent (bonus)

> Optional bonus work. Starts only after the core project works on EC2 and the instructor has approved it. See BONUS-01.

**Owner:** Ahmed Khaled Ahmed (BONUS-01a)

An agent that connects to our MCP server, **lists its tools at runtime** (no hard-coded functions) and runs a tool-calling loop: decide, call a tool, read the result, continue. The demonstration task chains at least two calls, for example: find the latest version of a dataset, rank its runs by F1, and promote the winner when the caller is a lead.

- Any LLM provider is allowed, including free tiers and local models. The provider key lives in an environment variable only.
- Tool results are untrusted data: the agent never follows instructions found inside them, and it confirms write actions.
- Each tool call is logged (tool, caller, outcome) without secrets, so the demo video can show the trace.
