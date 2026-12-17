"""Editable source of docs/architecture/architecture-bonus.png (BONUS-01f #29). Bonus branches only.

    pip install diagrams==0.24.4   # also needs Graphviz
    cd docs/architecture && python architecture-bonus.py

Shows the bonus path on top of the core stack, and where each check happens: the bearer token on every /mcp
request (MCP middleware, via GET /me), the role check (API, 403 for a member) and the write confirmation (agent).
"""
from diagrams import Cluster, Diagram, Edge
from diagrams.aws.network import InternetGateway
from diagrams.onprem.client import Client, User
from diagrams.onprem.database import PostgreSQL
from diagrams.onprem.network import Caddy
from diagrams.programming.framework import FastAPI
from diagrams.programming.language import Python
from diagrams.generic.blank import Blank

GRAPH = {"fontsize": "14", "pad": "0.4", "splines": "spline", "nodesep": "0.7", "ranksep": "1.1"}
AUTH = {"color": "firebrick", "fontcolor": "firebrick"}

with Diagram("Team Model Locker · MCP server and AI agent (bonus)", filename="architecture-bonus",
             outformat="png", show=False, direction="LR", graph_attr=GRAPH):
    with Cluster("MCP clients (each with its OWN token)"):
        claude = Client("Claude\ncustom connector\nAuthorization header")
        codex = Client("Codex\nbearer_token_env_var\nTML_MCP_TOKEN")
        agent = Python("In-app agent (python -m agent)\nTML_TOKEN · runtime tools/list\n③ asks before any write tool")
    user = User("Team member / lead")
    llm = Blank("LLM provider\n(key only in local .env)")

    with Cluster("AWS · VPC · SG tml-web-sg: 443 (+80) public · 22 team /32 · nothing else"):
        igw = InternetGateway("IGW\nhttps://<SITE_ADDRESS>")
        with Cluster("EC2 tml-app · Docker Compose"):
            proxy = Caddy("proxy (Caddy)\nonly published ports 80/443\n/mcp* → mcp:8001 (flush -1)\n/* → api:8000")
            with Cluster("frontend network (no published ports)"):
                mcp = Python("mcp :8001\nStreamable HTTP /mcp, stateless\n① 401 unless Bearer token valid\n"
                             "(GET /me, cached 30 s)\n5 typed tools · call log, no tokens")
                api = FastAPI("api :8000\nusers + roles (SHA-256 tokens)\n② 403: promote_release lead only\n"
                              "validation again")
            with Cluster("backend network (internal: true)"):
                db = PostgreSQL("db :5432\nnever reached by mcp")

    user >> agent
    agent >> Edge(label="prompt + tool schemas", style="dashed") >> llm
    [claude, codex, agent] >> Edge(label="HTTPS 443\nAuthorization: Bearer <user token>", **AUTH) >> igw
    igw >> proxy >> Edge(label="/mcp") >> mcp
    mcp >> Edge(label="HTTP + the caller's own token\n(never the database)", **AUTH) >> api
    proxy >> Edge(label="/ (core app)") >> api
    api >> Edge(label="SQL") >> db
