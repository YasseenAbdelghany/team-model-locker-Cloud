"""Build docs/evidence/Team-Model-Locker-Evidence.pdf: every screenshot and command output in one document,
grouped by project area, each introduced by what it shows and which requirement and test it proves.

Usage (Windows, with Microsoft Edge):  python docs/evidence/build-evidence-pdf.py   (needs: pypdf, reportlab)
"""
import html
import pathlib
import subprocess
from io import BytesIO

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

REPO = pathlib.Path(__file__).resolve().parents[2]
OUT = REPO / "docs/evidence/Team-Model-Locker-Evidence.pdf"
WORK = REPO / ".e2e" / "evidence-build"   # scratch output, ignored by Git
WORK.mkdir(parents=True, exist_ok=True)
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
E, M = "docs/evidence/", "docs/decisions/measurements/"

# (section title, intro, [(item title, proves, what it shows, file)])
SECTIONS = [
 ("1 · Network and compute", "Custom VPC, locked-down security group and the EC2 host that runs the stack (R1, R2).", [
  ("VPC resource map", "R2 · VPC and network isolation",
   "The custom VPC tml-vpc (10.20.0.0/16) with a public and a private subnet in us-east-1a, the public route table "
   "connected to the Internet Gateway, the private route table with no internet route, and the S3 gateway endpoint.",
   E + "milestone-b/2026-12-17_vpc-resource-map_yasseen.png"),
  ("Security group inbound rules", "R1 · only necessary ports · R2 · database not exposed",
   "tml-web-sg allows 443 and 80 from anywhere and SSH (22) from a single /32 only. There is no rule for 5432 "
   "(PostgreSQL) or 8000 (API).", E + "milestone-b/2026-12-17_security-group-rules_yasseen.png"),
  ("EC2 instance details", "R1 · EC2 configuration · R3 · instance role",
   "tml-app: t3.small in us-east-1a, public subnet tml-public-1a, IAM role LabRole, IMDSv2 Required, 3/3 status checks passed.",
   E + "milestone-b/2026-12-17_instance-details_yasseen.png"),
  ("SSH from an authorized source and Docker bootstrap", "R1 · bootstrap steps · T6 · allowed path",
   "Login from the Learner Lab terminal (its /32 is allowed) and the bootstrap result: Docker Compose v5.8.1, buildx v0.39.1, "
   "hello-world container runs.", E + "milestone-b/2026-12-17_ec2-ssh-docker_yasseen.png"),
  ("Host check: IMDSv2 and LabRole", "R1 · IMDSv2 · R3 · no stored credentials",
   "A metadata request without a token is rejected (HTTP 401), with a token it succeeds (200); the instance acts as "
   "assumed-role/LabRole; no credentials file exists; only SSH listens before the stack starts.",
   E + "milestone-b/2026-12-17_host-check_yasseen.webp"),
 ]),
 ("2 · Security boundaries and IAM", "One allowed and several blocked network paths, plus IAM allowed and denied actions (T6).", [
  ("Port probe from an unauthorized source, before deployment", "T6 · blocked paths",
   "From a laptop that is not in the SSH list: 22, 5432 and 8000 time out (dropped by the security group); 80 and 443 "
   "reach the host but nothing listens yet (refused).", E + "T6/2026-12-17_sg-boundary-probe_yasseen.txt"),
  ("Port probe and certificate after deployment", "T6 · allowed path (HTTPS) and blocked paths · T1",
   "443 and 80 are open, 22/5432/8000 still time out; /health returns 200 over HTTPS with a valid Let's Encrypt "
   "certificate for 54-161-56-181.sslip.io; HTTP redirects to HTTPS (308).", E + "T6/2026-12-17_sg-probe-after-deploy_yasseen.txt"),
  ("IAM denial, status script and reconciliation", "T6 · IAM denied · T7 · AWS CLI automation",
   "aws iam create-user from the instance returns AccessDenied (LabRole cannot create users); status.sh reports the "
   "instance, volumes, snapshot and bucket as healthy; the report-only reconciliation lists one orphan (the deliberately "
   "tampered test upload).", E + "T7/2026-12-17_iam-denied-status-reconcile_yasseen.png"),
  ("Instance role after a stop/start", "R3 · instance role, no access keys",
   "After the restart the instance still acts as assumed-role/LabRole: credentials come only from the instance profile.",
   E + "T6/2026-12-18_labrole-identity-after-restart_yasseen.png"),
 ]),
 ("3 · Object storage (S3)", "Private, versioned, encrypted bucket for artifact bytes (R5, T4).", [
  ("Bucket setup from CloudShell", "R5 · versioning, encryption, Block Public Access",
   "s3-setup.sh output: versioning Enabled, encryption AES256 (SSE-S3), all four Block Public Access settings True.",
   E + "T4/2026-12-17_s3-setup-cloudshell_yasseen.png"),
  ("Versioning in the console and EBS attachment", "R5 · versioning · R4 · separate data volume",
   "Bucket Versioning: Enabled. Below, ebs-create-attach.sh shows the 10 GiB gp3 data volume attached to tml-app as /dev/sdf, in-use.",
   E + "T4/2026-12-17_s3-versioning-console-ebs-attach_yasseen.png"),
  ("Block Public Access in the console", "R5 · controlled access",
   "Block all public access: On, with the four individual settings enabled.", E + "T4/2026-12-17_s3-block-public-access-console_yasseen.png"),
 ]),
 ("4 · Containers and deployment", "Three cooperating services built from our Dockerfile and deployed on EC2 (R6, T2).", [
  ("Deployment on EC2", "R6 · build, start, health · T2",
   "deploy.sh builds the multi-stage image, creates the frontend and internal backend networks and the Caddy volumes, "
   "and starts db, api and proxy; all healthy, only the proxy publishes ports; start-at-boot enabled.",
   E + "T2/2026-12-17_deploy-on-ec2_yasseen.png"),
  ("Status and logs", "T2 · container cooperation, status, logs, health",
   "docker compose ps shows the three containers healthy; the API log shows the workflow requests arriving through Caddy "
   "(runs created, a member's promotion refused with 403, the lead's accepted with 201).",
   E + "T2/2026-12-17_compose-ps-logs-ec2_yasseen.png"),
  ("Measured image comparison", "R6 · two image improvements with one measurement",
   "On the EC2 host: the single-stage root image is 204 MB, the multi-stage non-root image 194 MB (cold builds 15.4 s and 18.1 s).",
   M + "2026-12-17_image-build-ec2_yasseen.png"),
 ]),
 ("5 · Application workflows end to end", "Both user workflows completed through the deployed HTTPS endpoint (T1, T4).", [
  ("End-to-end check on EC2: 29/29 passed", "T1 · reachability and workflows · T4 · versions and controlled access",
   "Workflow 1: two versions uploaded straight to S3 and committed, the old version downloaded byte for byte, unsigned "
   "request denied, restore keeps history, tampered upload refused. Workflow 2: runs logged, ranking limited to one "
   "dataset version, member promotion 403, lead promotion pins the exact checkpoint.",
   E + "T1/2026-12-17_e2e-workflows-on-ec2_yasseen.png"),
  ("API over HTTPS (1/2)", "T1 · the deployed application is reachable",
   "Interactive API documentation served at https://54-161-56-181.sslip.io/docs: authentication, runs and artifact endpoints.",
   E + "T1/2026-12-17_api-docs-over-https-1_yasseen.png"),
  ("API over HTTPS (2/2)", "T1", "Leaderboard, releases and health endpoints, and the typed request and response schemas.",
   E + "T1/2026-12-17_api-docs-over-https-2_yasseen.png"),
  ("Milestone B vertical slice", "Milestone B · request reaches the app and data is created and retrieved",
   "Health, a run created on the two seeded versions (201), read back (200), a wrong-kind version rejected (409), and the "
   "saved rows in PostgreSQL.", E + "milestone-b/2026-12-17_runs-vertical-slice_ahmed.txt"),
 ]),
 ("6 · Persistence", "Data survives container recreation and an EC2 stop/start (R4, T3).", [
  ("Recreate all containers", "T3 · persistence across recreation",
   "3 runs before, 3 runs after docker compose up -d --force-recreate: PostgreSQL files live on the EBS volume.",
   E + "T3/2026-12-17_recreate-keeps-data_yasseen.png"),
  ("Stop the instance", "T3 · R1 · stop/start test, step 1",
   "tml-app stopping with its old public IP 54.161.56.181.", E + "T3/2026-12-18_stop-instance-old-ip_yasseen.png"),
  ("Started again with a new IP", "T3 · stop/start test, step 2",
   "Running again as 100.30.214.72 (the Learner Lab assigns a new public IP after a stop).",
   E + "T3/2026-12-18_started-new-ip_yasseen.png"),
  ("Health on the new IP, no manual step", "T3 · R4 · the stack and its data returned on their own",
   "https://100-30-214-72.sslip.io/health returns ok (it queries the database on EBS). Nothing was run on the server: "
   "the systemd unit refreshed the address and started the stack.", E + "T3/2026-12-18_health-after-restart-new-ip_yasseen.png"),
  ("API docs on the new IP", "T3", "The full application is served over HTTPS at the new address.",
   E + "T3/2026-12-18_api-docs-after-restart_yasseen.png"),
 ]),
 ("7 · Backup and recovery", "EBS snapshot restored to a new volume and verified (R4, T5).", [
  ("Snapshot, restore and verification", "T5 · R4 · snapshot and verified restore",
   "The database is paused for a consistent snapshot, the snapshot completes, a new volume is created from it and "
   "mounted read-only, the marker file and the latest run are identical, the test volume is deleted and the snapshot kept.",
   E + "T5/2026-12-17_snapshot-restore-verified_yasseen.png"),
 ]),
 ("8 · Operations, failure and cost", "Failure drill, resource overview and cost (R8, T7, T8).", [
  ("Failure drill: database stopped", "T8 · detection, diagnosis, recovery, recheck",
   "With db stopped, /health returns 503 'database unreachable' and the API log shows the connection errors; after "
   "docker compose start db the stack is healthy again and /health returns ok, in under 40 s.",
   E + "T8/2026-12-17_failure-drill-db-stop_yasseen.png"),
  ("EC2 dashboard: resources and cost", "R8 · cost awareness",
   "One running instance, two volumes, one snapshot, no Elastic IP or load balancer, and EC2 cost $0.00 so far.",
   E + "T7/2026-12-18_ec2-dashboard-resources-cost_yasseen.png"),
 ]),
 ("9 · Automated tests", "Code-level verification before and alongside the AWS tests.", [
  ("Full API test suite: 55 passed", "Testing and reproducibility",
   "pytest against PostgreSQL 16 and an in-memory S3: authentication, artifact lifecycle, runs, leaderboard, releases and the S3 service.",
   E + "tests/2026-12-17_pytest-full-suite_yasseen.txt"),
  ("End-to-end rehearsal before the AWS run", "Testing and reproducibility",
   "The same end-to-end script against the API with a local PostgreSQL and an S3 emulator: 29/29 passed, so the AWS run "
   "could only fail for infrastructure reasons.", E + "tests/2026-12-17_e2e-workflows-local_yasseen.txt"),
 ]),
 ("10 · Bonus: MCP server and AI agent", "A token-protected MCP server at /mcp and an agent that discovers its tools, deployed on the same EC2 stack and tested against the public HTTPS URL.", [
  ("Bonus stack deployed on EC2", "Bonus · MCP server deployed remotely as a container behind the HTTPS proxy",
   "deploy.sh with compose.bonus.yaml builds the mcp image (multi-stage, uid 10001) and starts db, api, mcp and proxy. All are "
   "healthy, only the proxy publishes ports (80, 443), and the site address is this session's 3-81-111-13.sslip.io.",
   E + "bonus/2026-12-18_bonus-stack-deployed-ec2_yasseen.png"),
  ("Boot-order fix and host allow-list", "R4 · data safety at boot · bonus security",
   "deploy.sh after the fix: model-locker.service is enabled and active, docker.service now waits for the EBS volume "
   "(RequiresMountsFor=/data), and MCP_ALLOWED_HOSTS follows the current domain automatically.",
   E + "bonus/2026-12-18_boot-order-fix-and-mcp-hosts_yasseen.png"),
  ("Outside-in checks of the MCP endpoint", "Bonus · remote HTTPS on port 443 · 401 without a valid token · internal ports closed",
   "From a laptop on the internet: /health 200, POST /mcp without a token or with a wrong one returns 401 with "
   "WWW-Authenticate: Bearer, the Let's Encrypt certificate verifies, and 5432, 8000 and 8001 get no answer.",
   E + "bonus/2026-12-18_mcp-endpoint-outside-checks_yasseen.txt"),
  ("Authentication end to end against the public URL", "Bonus · token authentication · per-user scope · server-side validation",
   "Three runs added on the latest dataset version through the API, then mcp/e2e_auth.py --promote against https://3-81-111-13.sslip.io/mcp: "
   "no token 401, wrong token 401, member reads work, invalid input rejected, member promote_release 403, lead promote_release succeeds.",
   E + "bonus/2026-12-18_mcp-auth-e2e-public-url_yasseen.png"),
  ("Agent as the lead: runtime discovery, chained calls, confirmed write", "Bonus · real tool-calling loop · tools discovered from the MCP server · multi-step task",
   "python -m agent with the lead token and NVIDIA's free endpoint (nemotron-3.5-super-vl-120b-a12b): 5 tools discovered at start-up, "
   "list_dataset_versions -> rank_runs -> whoami, a [y/N] confirmation before the write, then promote_release pins the top-F1 run's checkpoint.",
   E + "bonus/2026-12-18_agent-lead-promotes-nvidia_yasseen.png"),
  ("Agent as a member: promotion refused", "Bonus · per-user data protection through the agent",
   "The same task with the member token: the agent completes the reads, the server refuses promote_release with 403, and the agent "
   "reports the refusal and the winning run instead of retrying or working around it.",
   E + "bonus/2026-12-18_agent-member-refused-403_yasseen.png"),
  ("Claude: custom connector connected", "Bonus · portability: the same remote server works from Claude",
   "Team Model Locker added in Claude as a custom connector with the URL https://3-90-241-75.sslip.io/mcp and an "
   "Authorization: Bearer header (the member token). Claude reports it as Connected and able to send data to that host only.",
   E + "bonus/2026-12-18_claude-connector-connected_yasseen.png"),
  ("Claude: a multi-step question answered through the tools", "Bonus · portability · tool calls visible · per-user scope",
   "Left: the expanded tool calls, list_dataset_versions (request and response), whoami, rank_runs on dataset version 1111…, "
   "get_run 36b37d65…. Right: the answer, distilbert-v2 with F1 0.91 on checkpoint distilbert-sentiment v1, signed in as "
   "member-demo with the member role, and nothing changed (read tools only).",
   E + "bonus/2026-12-18_claude-tool-calls-and-answer_yasseen.png"),
  ("Codex: MCP server enabled and authenticated", "Bonus · portability: the same remote server works from Codex",
   "/mcp in Codex lists team_model_locker as Enabled and Authenticated (API key). ~/.codex/config.toml holds only the URL "
   "and bearer_token_env_var = \"TML_MCP_TOKEN\"; the token itself lives in a Windows user environment variable, never in the file.",
   E + "bonus/2026-12-18_codex-mcp-server-authenticated_yasseen.png"),
  ("Codex: the same question answered through the tools", "Bonus · portability · answer built from tool results",
   "Codex checked the dataset version, ranked the runs and verified the top run's checkpoint with the team_model_locker tools "
   "(details under 'Worked for 14s'). The run id 36b37d65… and the checkpoint version id 2222… exist only in the project's "
   "database, so they could only come from the MCP server; the result matches Claude's and the agent's.",
   E + "bonus/2026-12-18_codex-answer-via-mcp_yasseen.png"),
  ("Local verification before the AWS run", "Bonus · automated tests",
   "PostgreSQL 16, the API and the MCP server run locally: tool schemas listed, auth checks passed, MCP tests 15/15 and agent tests 10/10, "
   "4 of them against the real MCP server.", E + "bonus/local-verification.txt"),
 ]),
]

CSS = """
@page { size: A4; margin: 16mm 14mm 18mm 14mm; }
body { font-family: 'Segoe UI', Calibri, Arial, sans-serif; font-size: 10pt; color: #1f2328; }
.cover { display:flex; flex-direction:column; justify-content:center; min-height:250mm; text-align:center; }
.cover h1 { font-size: 30pt; color:#0b3d91; margin:0 0 4mm; } .cover h2 { font-size: 15pt; color:#444; font-weight:500; margin:0 0 10mm; }
.cover table { margin: 6mm auto; text-align:left; font-size:9.5pt; }
h1.section { font-size: 16pt; color:#0b3d91; border-bottom: 2px solid #0b3d91; padding-bottom: 1.5mm; margin: 0 0 2mm; page-break-before: always; }
p.intro { color:#444; margin: 0 0 4mm; }
.item { page-break-inside: avoid; margin: 0 0 6mm; border: 1px solid #d5dbe5; border-radius: 4px; overflow: hidden; }
.head { background:#eef3fb; padding: 2mm 3mm; border-bottom: 1px solid #d5dbe5; }
.head .t { font-size: 11pt; font-weight: 600; color:#0b3d91; }
.head .p { display:inline-block; margin-top: 1mm; font-size: 8.2pt; font-weight:600; color:#fff; background:#0b6e4f; padding: .4mm 2mm; border-radius: 2mm; }
.head .w { margin: 1.2mm 0 0; font-size: 9pt; }
.head .s { margin-top: .8mm; font-size: 7.6pt; color:#6b7280; font-family: Consolas, monospace; }
.body { padding: 2mm; background:#fff; text-align:center; }
.body img { max-width: 100%; max-height: 205mm; }
pre { text-align:left; margin:0; font-family: Consolas, monospace; font-size: 7.2pt; line-height: 1.3; white-space: pre-wrap; word-break: break-all; background:#0f172a; color:#e2e8f0; padding: 3mm; border-radius: 3px; }
table { border-collapse: collapse; } th, td { border: 1px solid #c9d1e0; padding: 1.2mm 2.5mm; } th { background:#e8eef9; color:#0b3d91; }
.toc td:first-child { font-weight:600; color:#0b3d91; }
"""

COVER = """<div class="cover"><h1>{title}</h1><h2>{subtitle}</h2>
<p>Every screenshot and command output from the deployment, in one document. Each item starts with
<b>what it shows</b> and the <span style="background:#0b6e4f;color:#fff;padding:0 2mm;border-radius:2mm;font-size:9pt">requirement / test it proves</span>.</p>
<table class="toc"><tr><th>Section</th><th>Covers</th></tr>{rows}</table>
<p style="font-size:9pt;color:#555">Deployment: tml-app (i-0823d6268542e125a, t3.small, us-east-1a) · core tested 17–18 December 2026 · bonus tested 18 December 2026<br>
Repository: https://github.com/YasseenAbdelghany/team-model-locker-Cloud · personal data and secrets removed from every image</p></div>"""


def build_html(title="Team Model Locker", subtitle="Evidence pack · CSE363 Cloud Computing · Milestone C") -> str:
    rows = "".join(f"<tr><td>{html.escape(t)}</td><td>{html.escape(i)}</td></tr>" for t, i, _ in SECTIONS)
    out = [COVER.format(title=html.escape(title), subtitle=html.escape(subtitle), rows=rows)]
    for title_, intro, items in SECTIONS:
        num = title_.split(" ")[0]
        out.append(f'<h1 class="section">{html.escape(title_)}</h1><p class="intro">{html.escape(intro)}</p>')
        for k, (t, proves, what, rel) in enumerate(items, 1):
            f = REPO / rel
            if f.suffix in (".txt", ".md"):
                body = f"<pre>{html.escape(f.read_text(encoding='utf-8').strip())}</pre>"
            else:
                body = f'<img src="{f.as_uri()}">'
            out.append(f'<div class="item"><div class="head"><div class="t">{num}.{k} · {html.escape(t)}</div>'
                       f'<span class="p">Proves: {html.escape(proves)}</span><p class="w">{html.escape(what)}</p>'
                       f'<div class="s">{html.escape(rel)}</div></div><div class="body">{body}</div></div>')
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>Team Model Locker · Evidence pack</title>"
            f"<style>{CSS}</style></head><body>{''.join(out)}</body></html>")


def print_pdf(page: str, raw: pathlib.Path) -> pathlib.Path:
    src = raw.with_suffix(".html")
    src.write_text(page, encoding="utf-8")
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={raw}",
                    "--virtual-time-budget=8000", src.as_uri()], check=True, capture_output=True, timeout=240)
    return raw


def main() -> None:
    raw = print_pdf(build_html(), WORK / "evidence-raw.pdf")
    writer = PdfWriter(clone_from=str(raw))
    total = len(writer.pages)
    for i, pg in enumerate(writer.pages):
        if i == 0:
            continue
        w, h = float(pg.mediabox.width), float(pg.mediabox.height)
        buf = BytesIO(); c = canvas.Canvas(buf, pagesize=(w, h))
        c.setFont("Helvetica", 8); c.setFillColorRGB(0.42, 0.45, 0.5)
        c.drawString(40, 26, "Team Model Locker  |  Evidence pack  |  CSE363 Cloud Computing")
        c.drawRightString(w - 40, 26, f"Page {i + 1} of {total}")
        c.save(); buf.seek(0); pg.merge_page(PdfReader(buf).pages[0])
    writer.add_metadata({"/Title": "Team Model Locker - Evidence pack", "/Author": "Team Model Locker"})
    with open(OUT, "wb") as fh:
        writer.write(fh)
    print(f"{OUT} pages={total} items={sum(len(s[2]) for s in SECTIONS)}")


if __name__ == "__main__":
    main()
