# Course concepts for the project

The five retained decks contain 260 slides in total. This map uses their native text and text recognized from embedded slide images. Slide references below count pages in the ODP files, since some internal slide numbers differ. The separately stored course_material folder was not used.

| Source | Relevant course content | Project application |
| --- | --- | --- |
| Chapter 1, 51 slides; especially 27, 34–42 | Degrees of agency; model outputs as control decisions; tool use; state; reproducibility; framework tradeoffs | Give the agent adaptive actions and explicit stopping conditions. Keep the implementation understandable and observable. |
| Chapter 2, 54 slides; especially 12–24, 28–33, 37–45 | Structured output; constrained decoding; function calling; tool contracts; execution safeguards; APIs and MCP | Typed candidate records, validated tool arguments, a small focused tool surface, and an API separating tools from the model loop. |
| Chapter 3, 61 slides; especially 15–17, 24–30, 34–43, 46–57 | Prompting and example selection; bounded context; semantic, episodic, and procedural memory; stateful agents; context curation | Persistent linguistic records, separate run history, versioned prompts, targeted retrieval, checkpoint/resume, and a persistence ablation. |
| Chapter 4, 54 slides; especially 16–29, 36–45, 50–53 | Workflows versus agents; ReAct; delegation; graph architectures; timeouts/retries; concurrency; validation middleware; domain adaptation | Start with one bounded stateful agent. Use validators and explicit transitions. Add additional agents only in response to a measured failure. |
| Chapter 5, 40 slides; especially 7–12, 22–29, 31–33 | Compounding errors; evaluation-driven development; output/system/component metrics; judge bias; observability | Build evaluation first. Diagnose traces, measure resource correctness and downstream utility, track cost, and use objective scoring where possible. |

The strongest course-aligned design is an inspectable loop: observe evidence, choose an investigation, propose an analysis, test it, persist a revision, and use that revision later. The same record must remain inspectable outside the conversation context.

Structured output validates shape, not linguistic truth. Persistence can preserve errors as easily as useful knowledge. Separate schema validation, evidence checks, and independent reference evaluation, and retain rejected hypotheses to study failure patterns.

The evaluation chapter recommends an initial diagnostic set of 20–100 examples (slide 22). Our proposed 30–50 development examples fit that guidance; the final evaluation is a separate held-out set. Evaluate the resource, the downstream task, and the behavior of the agent rather than reporting one favorable score.

Some introductory slides contain older project wording and schedule information. Use the 2026 SPELLL project PDF for deliverables and the team's confirmed 31 December 2026 date for scheduling. Historical platform claims and API examples in the slides should be checked against current documentation before implementation.
