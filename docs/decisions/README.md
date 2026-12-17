# Design decisions

**Owner:** Ahmed Khaled Ahmed · **Issue:** CORE-01 · **Rubric:** problem definition, architecture and research quality (3 marks)

The brief requires at least **three genuine design decisions**. Each one cites at least one reliable source, compares at least two feasible alternatives and ends with a reasoned choice. At least one decision is backed by a small **measurement**, and every piece of evidence is labelled *measured*, *estimated* or *opinion*. One page or less each.

Copy [adr-template.md](adr-template.md) to start a record.

| # | Decision question | Measurement | Status |
|---|---|---|---|
| [ADR-001](ADR-001-artifact-storage.md) | Where should artifact bytes and run records live: S3, EBS or database BLOBs? | Trace query test; cost estimate | Accepted, review pending |
| [ADR-002](ADR-002-network-placement.md) | Where should the services sit in the network, and what does the private subnet add without a NAT Gateway? | Connectivity tests from T6 (⏳ EC2) | Accepted, T6 evidence pending |
| [ADR-003](ADR-003-image-build.md) | How should the API image be built: single-stage or multi-stage, slim or alpine, root or non-root? | **Measured**: slim base 1.71 GB → 250 MB; team images 316 → 300 MB, uid 0 → 10001 | Accepted, re-run on EC2 in CORE-04 |

Other questions from the brief, if one of the above changes: EC2 versus managed compute, one container versus multiple services, vertical versus horizontal scaling.

Measurement notes and raw numbers go in `measurements/` so the method can be checked.
