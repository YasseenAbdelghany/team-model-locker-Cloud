// Usage: npm install docx@9.5.1   then   node docs/bonus/build-bonus-docx.js <path to the repository>
// Add the demo video link by replacing "[link to be added after recording]" below, then run it again.
// Builds docs/bonus/Bonus-AI-Agent-MCP-Submission.docx, Times New Roman, from the repository's bonus evidence.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType,
  BorderStyle, AlignmentType, HeadingLevel, ExternalHyperlink, Footer, PageNumber, TabStopType, LevelFormat,
} = require("docx");

const REPO = process.argv[2];
const OUT = path.join(REPO, "docs", "bonus", "Bonus-AI-Agent-MCP-Submission.docx");
const GH = "https://github.com/YasseenAbdelghany/team-model-locker-Cloud";
const blob = (p) => `${GH}/blob/main/${p}`;
const FONT = "Times New Roman", MONO = "Consolas", NAVY = "0B3D91", GREY = "555555", GREEN = "0B6E4F";
const W = 9026;
const EV = (f) => path.join(REPO, "docs", "evidence", "bonus", f);

function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ ...base, text: text.slice(last, m.index) }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ ...base, text: t.slice(2, -2), bold: true }));
    else if (t.startsWith("*")) out.push(new TextRun({ ...base, text: t.slice(1, -1), italics: true }));
    else if (t.startsWith("`")) out.push(new TextRun({ ...base, text: t.slice(1, -1), font: MONO, size: (base.size || 22) - 2 }));
    else {
      const [, label, url] = t.match(/\[([^\]]+)\]\(([^)]+)\)/);
      out.push(new ExternalHyperlink({ link: url, children: [new TextRun({ ...base, text: label, style: "Hyperlink" })] }));
    }
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ ...base, text: text.slice(last) }));
  return out;
}
const p = (text, para = {}, run = {}) => new Paragraph({ children: runs(text, run), spacing: { after: 120 }, alignment: AlignmentType.JUSTIFIED, ...para });
const bullet = (text) => new Paragraph({ numbering: { reference: "dots", level: 0 }, spacing: { after: 60 }, children: runs(text) });
const h1 = (text, pageBreak = true) => new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: pageBreak, children: [new TextRun(text)] });
const h2 = (text, pageBreak = false) => new Paragraph({ heading: HeadingLevel.HEADING_2, pageBreakBefore: pageBreak, children: [new TextRun(text)] });

const border = { style: BorderStyle.SINGLE, size: 4, color: "C9D1E0" };
const borders = { top: border, bottom: border, left: border, right: border };
function table(widths, header, rows, size = 20) {
  const cell = (text, w, head) => new TableCell({
    width: { size: w, type: WidthType.DXA }, borders,
    shading: head ? { type: ShadingType.CLEAR, fill: "E8EEF9", color: "auto" } : undefined,
    margins: { top: 50, bottom: 50, left: 90, right: 90 },
    children: [new Paragraph({ children: runs(text, head ? { bold: true, color: NAVY, size } : { size }) })],
  });
  return new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: widths,
    rows: [new TableRow({ tableHeader: true, children: header.map((t, i) => cell(t, widths[i], true)) }),
           ...rows.map((r) => new TableRow({ cantSplit: true, children: r.map((t, i) => cell(t, widths[i], false)) }))],
  });
}
function image(file, widthPx, alt) {
  const buf = fs.readFileSync(file);
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20);
  return new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 160 },
    children: [new ImageRun({ type: "png", data: buf, transformation: { width: widthPx, height: Math.round(widthPx * h / w) },
      altText: { title: alt, description: alt, name: path.basename(file) } })] });
}
const caption = (text) => p(text, { keepNext: true, spacing: { before: 120, after: 60 }, alignment: AlignmentType.LEFT });
function code(lines, size = 17) {
  return lines.map((line, i) => new Paragraph({
    shading: { type: ShadingType.CLEAR, fill: "F3F5F8", color: "auto" },
    border: { left: { style: BorderStyle.SINGLE, size: 12, color: "C9D1E0", space: 6 } },
    spacing: { after: 0, before: i === 0 ? 80 : 0 }, keepLines: true, keepNext: i < lines.length - 1,
    children: [new TextRun({ text: line || " ", font: MONO, size })],
  }));
}
const gap = () => new Paragraph({ spacing: { after: 80 }, children: [] });

// ---------------- Cover ----------------
const cover = [
  new Paragraph({ spacing: { before: 2000, after: 200 }, alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: "Team Model Locker", bold: true, size: 56, color: NAVY })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 },
    children: [new TextRun({ text: "Project Bonus · AI Agent & MCP Integration", bold: true, size: 32 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 400 },
    children: [new TextRun({ text: "CSE363 Cloud Computing · Faculty of Computer Science & Engineering, Alamein International University", size: 22, color: GREY })] }),
  table([800, 3600, 4626], ["#", "Member", "Bonus part owned"], [
    ["1", "Ahmed Khaled Ahmed", "In-app AI agent (BONUS-01a, #24)"],
    ["2", "Yasseen Ahmed ElSayed", "Public DNS, HTTPS on 443, AWS deployment and tests (BONUS-01d, #27)"],
    ["3", "Muhammed Adel Abdulrahman", "Per-user token scoping, validation, 401/403 (BONUS-01c, #26)"],
    ["4", "Arsany Refaat Fathy", "MCP container behind Caddy at /mcp (BONUS-01e, #28)"],
    ["5", "Mostafa Mohamed Ahmed", "MCP server tools with call logging (BONUS-01b, #25)"],
    ["6", "Soha Hossam Eldin", "README, diagram and demo video (BONUS-01f, #29)"],
  ], 21),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 400, after: 80 }, children: runs(`**Repository:** [${GH}](${GH})`, { size: 22 }) }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 80 }, children: runs("**MCP endpoint:** `https://<ip-with-dashes>.sslip.io/mcp` (Streamable HTTP, port 443, bearer token)", { size: 22 }) }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 80 }, children: runs("**Tested on AWS:** 18 December 2026, at `3-81-111-13.sslip.io` and, after a lab restart, `3-90-241-75.sslip.io`", { size: 22 }) }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: runs("**Demo video:** [link to be added after recording]", { size: 22 }) }),
];

// ---------------- 1. Summary ----------------
const summary = [
  h1("1 · Summary against the bonus guide"),
  p("We extended the deployed Team Model Locker with three connected parts: a remote MCP server with five tools over the application's real data, an in-app AI agent that discovers those tools at runtime and completes multi-step tasks, and the same server used from Claude (custom connector) and Codex. The core project runs unchanged without it: the bonus starts only when `compose.bonus.yaml` is added to the Compose stack."),
  h2("Grading components (section 7 of the guide)"),
  table([2300, 800, 3926, 2000], ["Component", "Marks", "What we built", "Evidence in this document"], [
    ["MCP server design and deployment", "3", "5 typed tools (4 read, 1 write) over the API's real data; remote HTTPS on 443 with Streamable HTTP at `/mcp`", "sections 2, 3, 6"],
    ["AI agent behavior", "2", "Tool-calling loop, tools listed from the MCP server at start-up, a 4-call task completed", "section 5"],
    ["Security", "2", "Bearer token on every request (401), per-user scope through the API (403), server-side validation, no secrets in Git", "section 4"],
    ["Portability", "2", "The same server from the in-app agent, Claude and Codex", "section 7"],
    ["README, diagram and demo video", "1", "README bonus section, architecture diagram, video with the four required parts", "sections 2, 8, 9"],
  ]),
  h2("Final self-check (section 9 of the guide)"),
  table([5326, 1700, 2000], ["Item", "Status", "Where"], [
    ["MCP server has at least 3 tools, including one read and one create or update", "Done", "5 tools, section 3"],
    ["Each tool has a name, a description, and a typed input schema", "Done", "section 3"],
    ["Server is deployed remotely over HTTPS on port 443 using Streamable HTTP", "Done", "section 6"],
    ["Requests without a valid token are rejected, and this is shown in the demo", "Done", "sections 4, 6, video part 4"],
    ["Tools are scoped per user, and inputs are validated on the server", "Done", "section 4"],
    ["The agent discovers tools from the MCP server and completes a multi-step task", "Done", "section 5"],
    ["The same server works from the app, Claude, and Codex", "Done", "sections 5, 7"],
    ["README includes setup, deployment, Claude steps, and the Codex snippet", "Done", "section 9"],
    ["Architecture diagram and demo video are included", "Diagram done, video on the cover", "sections 2, 8"],
    ["No secrets are committed; .env.example is provided", "Done", "section 4"],
  ]),
];

// ---------------- 2. Architecture ----------------
const arch = [
  h1("2 · Architecture"),
  p("The MCP server is one more container in the existing Docker Compose stack on the project's EC2 instance (`tml-app`, t3.small, custom VPC, public subnet). Caddy, the only service that publishes ports, routes `https://<domain>/mcp*` to it; everything else still goes to the API. The figure shows the application, the agent, the MCP server, the cloud infrastructure, the three external clients and where authentication happens: ① the MCP middleware (401), ② the API's role check (403), ③ the agent's confirmation before any write tool."),
  image(path.join(REPO, "docs", "architecture", "architecture-bonus.png"), 600, "Bonus architecture diagram"),
  table([2600, 6426], ["Decision", "Choice and reason"], [
    ["Where it runs", "A container beside the application on the same EC2 instance, as the guide recommends; no new security-group rule"],
    ["Talks to the application, not the database", "The `mcp` service sits on the frontend network only, has no database credentials, and calls `http://api:8000` with the caller's own token, so permissions and validation stay in the API"],
    ["Network exposure", "Only 443 (and 80 for the certificate) is public; the MCP port 8001 is never published; PostgreSQL stays on the internal backend network"],
    ["Transport", "Streamable HTTP at a single `/mcp` endpoint, stateless with JSON responses: every request stands alone and is authenticated on its own"],
    ["Image", "Multi-stage, non-root (uid 10001), read-only root filesystem, all Linux capabilities dropped, health check on `/healthz`"],
  ]),
];

// ---------------- 3. Tools ----------------
const tools = [
  h1("3 · MCP server and tools"),
  p(`Source: [mcp/src/tml_mcp/server.py](${blob("mcp/src/tml_mcp/server.py")}). Each tool has a clear name, a description written for the model, a typed input schema, and an MCP annotation: read tools carry \`readOnlyHint: true\`, the write tool does not.`),
  table([1900, 900, 3326, 2900], ["Tool", "Kind", "Input schema (typed)", "Description given to the model"], [
    ["`whoami`", "read", "none", "The username and role (member or lead) this token acts as"],
    ["`list_dataset_versions`", "read", "`dataset_name`: string, pattern `^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$`", "Every version of one dataset, newest first, with id, number, status, file, size and uploader; the latest committed one"],
    ["`rank_runs`", "read", "`dataset_version_id`: UUID · `metric`: string from an allow-list, max 32 · `limit`: integer 1–20", "Runs on exactly one dataset version, best first, with run id, score and checkpoint version"],
    ["`get_run`", "read", "`run_id`: UUID", "One run: metrics, creator and the exact dataset and checkpoint versions"],
    ["`promote_release`", "**write**, lead only", "`run_id`: UUID · `note`: string, 1–500 characters", "Promotes the run's checkpoint version to the team's release; a member gets 403"],
  ]),
  gap(),
  p("The tools are designed around the project's real workflow: find the newest committed dataset version, rank the runs trained on it, inspect the winner, then pin its exact checkpoint as the release. Every call is logged with the tool name, the caller's username and the result status, never the token."),
];

// ---------------- 4. Security ----------------
const security = [
  h1("4 · Authentication, access control and data protection"),
  table([2700, 6326], ["Guide requirement", "How it is met"], [
    ["Token on every request", "A middleware in front of the MCP layer requires `Authorization: Bearer <token>` and answers 401 with `WWW-Authenticate: Bearer` before any tool runs. Tokens are resolved through the API's `GET /me` and cached by SHA-256 for 30 s."],
    ["Reject invalid requests", "Missing, malformed or unknown token → 401; shown on the public URL (section 6) and in the demo video"],
    ["Per-user scope, no shared key", "Each client sends its own user's token and every tool call runs as that user; a member calling `promote_release` gets the API's 403"],
    ["Least privilege", "Read and write tools are separated by annotation; Claude and Codex use the member token (read only), the lead token is used only for the promotion"],
    ["Server-side validation", "Name pattern, UUIDs, metric allow-list, numeric and length limits in the schema, re-checked by the API (committed versions only, roles)"],
    ["Protect secrets", "`.env` is generated on the server (chmod 600, in `.gitignore`); `.env.example` lists the names only; tokens never appear in config files (Codex reads an environment variable); screenshots and the video hide them"],
    ["Untrusted tool results", "The agent's system prompt treats tool results as data, never as instructions; the step log masks secret-looking values"],
    ["Logging without secrets", "One log line per call: tool, caller, status; rejections logged with the reason only"],
  ]),
  caption("**End to end on the public URL** (`mcp/e2e_auth.py --promote`, run inside the mcp container against `https://3-81-111-13.sslip.io/mcp`): no token 401, wrong token 401, member reads succeed, invalid input rejected, member promotion 403, lead promotion succeeds."),
  image(EV("2026-12-18_mcp-auth-e2e-public-url_yasseen.png"), 600, "Authentication checks against the public MCP URL"),
];

// ---------------- 5. Agent ----------------
const agent = [
  h1("5 · The in-app AI agent"),
  p(`Source: [agent/](${blob("agent/README.md")}). \`python -m agent "<task>"\` connects to the MCP server with the caller's token, lists the tools at start-up (\`tools/list\`, no hard-coded functions) and runs a tool-calling loop: the model chooses a tool, the agent calls it over MCP, the result goes back to the model, until it answers or a step or time limit is reached. Any tool without \`readOnlyHint\` needs an explicit \`y\` at a \`[y/N]\` prompt (default: deny). The model provider is configurable; on AWS we used NVIDIA's free OpenAI-compatible endpoint with \`nvidia/nemotron-3.5-super-vl-120b-a12b\`.`),
  caption("**As the lead**, task *\"Find the latest version of dataset sentiment-reviews, rank its runs by F1 and promote the winner\"*: 5 tools discovered, `list_dataset_versions` → `rank_runs` → `whoami`, confirmation, then `promote_release` pins distilbert-v2 (F1 0.91)."),
  image(EV("2026-12-18_agent-lead-promotes-nvidia_yasseen.png"), 600, "Agent run as the lead"),
  caption("**As a member**, the same task: the reads succeed, the server refuses `promote_release` with 403, and the agent reports it instead of working around it."),
  image(EV("2026-12-18_agent-member-refused-403_yasseen.png"), 600, "Agent run as a member"),
];

// ---------------- 6. Deployment ----------------
const outside = fs.readFileSync(EV("2026-12-18_mcp-endpoint-outside-checks_yasseen.txt"), "utf8").replace(/\r/g, "").trim().split("\n")
  .filter((l, i, a) => !(l.trim().startsWith("Verify return code") && a[i - 1] && a[i - 1].includes("Verify return code")));
const deploy = [
  h1("6 · Remote deployment over HTTPS"),
  p("Deployed with the project's own `infra/ec2/deploy.sh` and `COMPOSE_FILE=compose.yaml:compose.bonus.yaml`. The public name is `<ip-with-dashes>.sslip.io`, which resolves to the instance's public IP, with a Let's Encrypt certificate from Caddy. Because a Learner Lab restart gives a new IP, `refresh-site-address.sh` updates the name (and `MCP_ALLOWED_HOSTS`) at every boot; the bonus came back by itself after a restart."),
  caption("**The stack on EC2:** db, api and mcp healthy, proxy started; only the proxy publishes ports."),
  image(EV("2026-12-18_bonus-stack-deployed-ec2_yasseen.png"), 600, "Bonus stack deployed on EC2"),
  caption("**Outside-in checks from a laptop on the internet:**"),
  ...code(outside, 16),
];

// ---------------- 7. Portability ----------------
const portability = [
  h1("7 · Portability: Claude and Codex"),
  h2("Claude as a custom connector"),
  bullet("Settings → Connectors → **Add custom connector**; name `Team Model Locker`; URL `https://<domain>/mcp`."),
  bullet("Authentication: the request header `Authorization` with the value `Bearer <member token>` (a fixed credential, not OAuth)."),
  bullet("Enable the connector in a chat and ask a question that needs the tools."),
  image(EV("2026-12-18_claude-connector-connected_yasseen.png"), 560, "Claude connector connected"),
  caption("Asked *\"what is the best f1 run on the latest sentiment-reviews version, and which checkpoint version did it produce?\"*, Claude called `list_dataset_versions` → `whoami` → `rank_runs` → `get_run` (left) and answered distilbert-v2, F1 0.91, checkpoint distilbert-sentiment v1, as `member-demo` with read tools only (right)."),
  image(EV("2026-12-18_claude-tool-calls-and-answer_yasseen.png"), 600, "Claude tool calls and answer"),
  h2("Codex as an MCP client", true),
  p("The token is exported only as an environment variable (`TML_MCP_TOKEN`, a Windows user variable on our machine) and the server is added to `~/.codex/config.toml`, outside the repository:"),
  ...code(["[mcp_servers.team_model_locker]", "url = \"https://<domain>/mcp\"", "bearer_token_env_var = \"TML_MCP_TOKEN\""], 18),
  gap(),
  caption("`/mcp` in Codex: `team_model_locker` **Enabled · Authenticated (API key)**."),
  image(EV("2026-12-18_codex-mcp-server-authenticated_yasseen.png"), 520, "Codex MCP server authenticated"),
  caption("The same question: Codex checked the dataset version, ranked the runs and verified the checkpoint through the tools; the run id and checkpoint version id exist only in the project's database."),
  image(EV("2026-12-18_codex-answer-via-mcp_yasseen.png"), 520, "Codex answer through the MCP tools"),
];

// ---------------- 8. Video ----------------
const video = [
  h1("8 · Demo video"),
  p("**Link:** [to be added after recording]", { alignment: AlignmentType.LEFT }),
  p("The video follows the four parts the guide requires, with tool calls visible and every token hidden:"),
  table([600, 3000, 5426], ["#", "Part", "What it shows"], [
    ["1", "The app's agent, multi-step task", "Tools discovered at start-up, the chain of calls, the `[y/N]` confirmation, the promotion as the lead; the 403 as a member"],
    ["2", "Claude using the connector", "The same question, with the four tool calls expanded"],
    ["3", "Codex using the server", "`/mcp` listing the server, then the question with the tool calls expanded"],
    ["4", "A rejected request", "`curl -X POST https://<domain>/mcp` without a token and with a wrong token → 401"],
  ]),
  gap(),
  p(`Recording plan and checks before recording: [docs/bonus/demo-checklist.md](${blob("docs/bonus/demo-checklist.md")}) and [docs/operations/live-demo-setup.md](${blob("docs/operations/live-demo-setup.md")}).`),
];

// ---------------- 9. Reproduce ----------------
const reproduce = [
  h1("9 · Run, deploy and troubleshoot"),
  p(`Everything below is in the [README bonus section](${blob("README.md")}), [mcp/README.md](${blob("mcp/README.md")}) and [agent/README.md](${blob("agent/README.md")}).`),
  h2("Run locally"),
  ...code(["cp .env.example .env                     # long random SEED_* tokens", "docker compose -f compose.yaml -f compose.bonus.yaml up -d --build", "curl -sk -o /dev/null -w '%{http_code}\\n' -X POST https://localhost/mcp     # 401", "python -m pytest -q mcp/tests agent/tests                                    # 15 + 10 tests"]),
  h2("Deploy on EC2 (after the core deployment)"),
  ...code(["git pull --ff-only", "echo 'COMPOSE_FILE=compose.yaml:compose.bonus.yaml' >> .env", "bash infra/ec2/deploy.sh", "bash scripts/demo/preflight.sh          # READY + today's Claude and Codex URLs"]),
  h2("Tokens and environment variables"),
  p("A token is created with `python -c \"import secrets; print(secrets.token_urlsafe(32))\"`, written only to the server `.env` (`SEED_LEAD_TOKEN`, `SEED_MEMBER_TOKEN`) and loaded by restarting the API, which stores only its SHA-256. The agent reads `TML_TOKEN`, `MCP_URL`, `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` from the shell; Codex reads `TML_MCP_TOKEN`. A leaked token is rotated by replacing it in `.env` and restarting the API."),
  h2("Troubleshooting"),
  table([3200, 5826], ["Symptom", "Fix"], [
    ["Connection refused or 404 on `/mcp`", "Use `https://<domain>/mcp` on 443 with no port; a 404 means the stack runs without `compose.bonus.yaml`"],
    ["Certificate not issued", "Wait about 30 s after start; check `docker compose logs proxy` and that 80/443 are open"],
    ["401", "Header missing, not `Authorization: Bearer <token>`, or the token was rotated"],
    ["403 on `promote_release`", "Expected for a member token; use the lead token"],
    ["Clients cannot connect after a lab restart", "The sslip.io name changed: update the Claude connector and Codex `url` (or use a DuckDNS name)"],
    ["`421 Invalid Host header`", "`MCP_ALLOWED_HOSTS` does not match the current name: restart `model-locker.service`"],
  ]),
  gap(),
  p("**Ownership and AI assistance.** The MCP server, authentication, container, DNS checks, agent and bonus documentation were written on the team's bonus branches (issues #24–#29) and merged in one pull request (#55) after the local tests passed; the AWS deployment, the endpoint and client tests and the fixes for `main` were done by Yasseen. Generative-AI assistance is declared in Appendix E of the final report.", {}, {}),
];

const footer = new Footer({ children: [new Paragraph({
  tabStops: [{ type: TabStopType.RIGHT, position: W }],
  children: [
    new TextRun({ text: "Team Model Locker  |  CSE363 Cloud Computing  |  Bonus · AI Agent & MCP", size: 16, color: "6B7280" }),
    new TextRun({ children: ["\tPage ", PageNumber.CURRENT, " of ", PageNumber.TOTAL_PAGES], size: 16, color: "6B7280" }),
  ] })] });

const doc = new Document({
  creator: "Team Model Locker", title: "Team Model Locker - Bonus: AI agent and MCP integration",
  numbering: { config: [{ reference: "dots", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
    style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] }] },
  styles: {
    default: { document: { run: { font: FONT, size: 22 }, paragraph: { spacing: { line: 276 } } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 32, bold: true, color: NAVY },
        paragraph: { spacing: { before: 0, after: 160 }, keepNext: true, outlineLevel: 0,
          border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: NAVY, space: 4 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 26, bold: true, color: NAVY },
        paragraph: { spacing: { before: 220, after: 100 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  sections: [{
    properties: { titlePage: true, page: { margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } },
    footers: { default: footer, first: new Footer({ children: [new Paragraph({ children: [] })] }) },
    children: [...cover, ...summary, ...arch, ...tools, ...security, ...agent, ...deploy, ...portability, ...video, ...reproduce],
  }],
});

Packer.toBuffer(doc).then((b) => { fs.writeFileSync(OUT, b); console.log(OUT); });
