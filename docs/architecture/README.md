# Architecture

**Owner:** Ahmed Khaled Ahmed · **Issues:** CORE-01 (diagram and traces), B-01 (contract)

| File | Content | Status |
|---|---|---|
| [api-contract.md](api-contract.md) | Endpoints, data model, artifact lifecycle, configuration variables | Draft v0.1, finalized in B-01 |
| [architecture.py](architecture.py) + [architecture.png](architecture.png) | As-deployed AWS diagram (diagrams-as-code, official AWS icons): users, EC2, VPC and subnets, IGW, route tables, security group, IAM, EBS, snapshots, S3 and endpoint, containers, data flows | Done in CORE-01; re-check against the deployed account |
| [workflows.md](workflows.md) | Both workflows traced through identity, network, containers and storage, plus the trace query | Done in CORE-01; implementer sign-off pending |
| `network.drawio` + `network.png` | VPC diagram for the Milestone B evidence | To do in B-02 (Yasseen) |

## Rules for diagrams

- Keep the editable source next to the exported PNG so anyone can update it. The architecture diagram's source is `architecture.py` (`pip install diagrams` + Graphviz, then `python architecture.py`); a `.drawio` file is fine for other diagrams.
- Use the official AWS architecture icons.
- Draw **planned or not-yet-deployed resources with dashed outlines** and say so in the legend. The brief does not allow a diagram to be presented as a deployed resource.
- Show the data flow labels: HTTPS 443, SSH 22 from team IPs, internal Compose network, bind mount to `/data`, presigned PUT and GET, S3 through the gateway endpoint, snapshot.
- The Milestone A planned architecture is in the [root README](../../README.md#architecture) as a Mermaid diagram.
