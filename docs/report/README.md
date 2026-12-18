# Technical report

**Integrator:** Soha Hossam Eldin · **Issue:** CORE-06

About **5–10 pages**, excluding the cover, references and appendices. Each lead drafts their section in Markdown here; Soha assembles, edits for one voice and exports the PDF that goes to Canvas.

| Section | Expected content (from the brief) | Draft by | Pages | Status |
|---|---|---|---|---|
| [Cover](00-cover.md) | Title, team, members and IDs, course, date, repository link | Soha | — | ✅ |
| [1 · Introduction](01-introduction.md) | Problem, users, scope, functional requirements | Ahmed | 0.5–1 | ✅ |
| [2 · Architecture](02-architecture.md) | Diagram, data flow, AWS services, network and security rationale | Ahmed, Yasseen | 1–1.5 | ✅ |
| [3 · Implementation](03-implementation.md) | EC2 and VPC · IAM, EBS and S3 · Docker · AWS CLI, each with evidence | Yasseen · Muhammed · Arsany · Mostafa | 2.5–3 | ✅ |
| [4 · Research and trade-offs](04-research.md) | Three decisions with alternatives, criteria, sources and the measurement | Ahmed (Arsany for the measurement) | 1.5–2 | ✅ |
| [5 · Verification and recovery](05-verification.md) | T1–T8 results, measured numbers, limitations, incident and recovery evidence | Soha, Muhammed, Mostafa | 1–1.5 | ✅ |
| [6 · Bonus: MCP server and AI agent](05b-bonus.md) | Design, tools, security, agent, AWS results, portability | Yasseen (from Ahmed's bonus code) | 2–3 | ✅ |
| [7 · Cost, reflection and conclusion](06-cost-conclusion.md) | Estimate, cleanup plan, lessons learned, future work | Mostafa, everyone | 0.5–1 | ✅ |
| [Appendices](07-appendices.md) | Contribution log, commands, extra figures, references, AI-assistance declaration | Soha | — | ✅ |

## Writing rules

- Every claim about the deployment points to evidence in `docs/evidence/` or a test in the matrix.
- Label numbers as measured, estimated or opinion, as the brief asks.
- Cite official documentation for technical claims.
- The **AI-assistance declaration** lists every tool used, for what, and how the output was verified. It includes the AI-assisted repository setup, plan and issue backlog.

**Full report in one file:** [report.md](report.md), assembled from the section files by `build-pdf.py`.

**The document handed in:** [docs/Team-Model-Locker-Final-Report-v2.pdf](../Team-Model-Locker-Final-Report-v2.pdf), built with `python docs/build-final-report.py --bonus-appendix`: the bonus moves to Appendix G so the main body stays within 5–10 pages. The full version, with the bonus as section 6, is [docs/Team-Model-Locker-Final-Report.pdf](../Team-Model-Locker-Final-Report.pdf) (`python docs/build-final-report.py`), kept as the record of the work.
