"""Editable source of docs/architecture/architecture.png (diagrams-as-code, official AWS icons).

    pip install diagrams==0.24.4   # also needs Graphviz: apt install graphviz / brew install graphviz
    cd docs/architecture && python architecture.py

Legend: solid = deployed in the authorized Learner Lab account; dashed outline/edge = planned or a flow that
only exists while it is used (presigned URLs, snapshots). Re-check every node against `scripts/status.sh`
output before submission: the diagram must never stand in for a resource that is not deployed.
"""
from diagrams import Cluster, Diagram, Edge
from diagrams.aws.compute import EC2
from diagrams.aws.general import Users
from diagrams.aws.network import Endpoint, InternetGateway, RouteTable
from diagrams.aws.security import IAMRole
from diagrams.aws.storage import EBS, ElasticBlockStoreEBSSnapshot, SimpleStorageServiceS3Bucket
from diagrams.generic.blank import Blank
from diagrams.onprem.client import User
from diagrams.onprem.database import PostgreSQL
from diagrams.onprem.network import Caddy
from diagrams.programming.framework import FastAPI

GRAPH = {"fontsize": "14", "pad": "0.4", "splines": "spline", "nodesep": "0.6", "ranksep": "1.0"}
PLANNED = {"style": "dashed", "color": "gray40", "fontcolor": "gray30"}

with Diagram("Team Model Locker · as deployed (AWS Learner Lab, us-east-1)", filename="architecture",
             outformat="png", show=False, direction="LR", graph_attr=GRAPH):
    members = Users("Team members / lead\nbrowser · curl · scripts\nBearer token per user")
    admin = User("Team admin\nown SSH key, /32 IP")

    with Cluster("AWS account (Learner Lab)"):
        role = IAMRole("LabRole via\nLabInstanceProfile\n(temporary creds, IMDSv2)")
        s3 = SimpleStorageServiceS3Bucket("S3 tml-artifacts-<account>\nversioning · SSE-S3\nBlock Public Access")
        snap = ElasticBlockStoreEBSSnapshot("EBS snapshot\n→ restored volume (T5)")

        with Cluster("VPC tml-vpc 10.20.0.0/16"):
            igw = InternetGateway("tml-igw")
            s3ep = Endpoint("tml-s3-endpoint\n(gateway, free)")

            with Cluster("Public subnet tml-public-1a 10.20.1.0/24"):
                pub_rt = RouteTable("tml-public-rt\n0.0.0.0/0 → IGW\npl-s3 → endpoint")
                with Cluster("SG tml-web-sg: 443, 80 from 0.0.0.0/0 · 22 from team /32 · no 8000, no 5432"):
                    with Cluster("EC2 tml-app · t3.small · AL2023 · IMDSv2 · systemd starts Compose at boot"):
                        proxy = Caddy("proxy (Caddy 2)\nonly published ports\n80 / 443")
                        with Cluster("internal Compose network"):
                            api = FastAPI("api (FastAPI)\n:8000 internal only\nnon-root, health check")
                            db = PostgreSQL("db (PostgreSQL 16)\n:5432 never published")
                        ec2 = EC2("instance")
                ebs = EBS("EBS gp3 tml-data\nmounted at /data\n(/data/postgres)")

            with Cluster("Private subnet tml-private-1a 10.20.2.0/24 (no IGW route, no NAT)",
                         graph_attr={"style": "dashed", "color": "gray40"}):
                priv_rt = RouteTable("tml-private-rt\nlocal only")
                reserved = Blank("nothing deployed:\nreserved for an\ninternal tier")

    members >> Edge(label="HTTPS 443", color="darkgreen") >> igw
    admin >> Edge(label="SSH 22 (/32 only)", color="gray30") >> igw
    igw >> proxy >> Edge(label="HTTP :8000") >> api >> Edge(label="SQL :5432") >> db
    db >> Edge(label="bind mount /data/postgres", style="dashed") >> ebs
    ebs >> Edge(label="snapshot / restore", **PLANNED) >> snap
    api >> Edge(label="presign · HEAD · copy\n(role creds, no keys)", color="darkorange") >> s3ep >> s3
    members >> Edge(label="presigned PUT / GET\n15 min, one VersionId", color="darkorange", style="dashed") >> s3
    ec2 >> Edge(label="assumes", style="dotted") >> role
    priv_rt - Edge(style="invis") - reserved
    pub_rt - Edge(style="invis") - proxy
