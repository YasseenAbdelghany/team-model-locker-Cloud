# Design decisions

**Owner:** Ahmed Khaled Ahmed · **Issue:** CORE-01 · **Rubric:** problem definition, architecture and research quality (3 marks)

The brief requires at least **three genuine design decisions**. Each one cites at least one reliable source, compares at least two feasible alternatives and ends with a reasoned choice. At least one decision is backed by a small **measurement**, and every piece of evidence is labelled *measured*, *estimated* or *opinion*. One page or less each.

Copy [adr-template.md](adr-template.md) to start a record.

| # | Decision question | Measurement | Status |
|---|---|---|---|
| ADR-001 | Where should artifact bytes and run records live: S3, EBS or database BLOBs? | Optional: upload and retrieval timing for a sample file | To do |
| ADR-002 | Where should the services sit in the network, and what does the private subnet add without a NAT Gateway? | Connectivity tests from T6 | To do |
| ADR-003 | How should the API image be built: single-stage or multi-stage, slim or alpine, root or non-root? | **Image size and build time before and after**, from CORE-04 (Arsany) | To do |

Other questions from the brief, if one of the above changes: EC2 versus managed compute, one container versus multiple services, vertical versus horizontal scaling.

Measurement notes and raw numbers go in `measurements/` so the method can be checked.
