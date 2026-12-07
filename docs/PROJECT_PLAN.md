# AI Agents project plan

Updated 6 December 2026. Three students; submission 31 December 2026, Europe/Paris. Aim to finish the submission package on 30 December. The submission hour and platform still need checking.

Topic 1 and Irish are confirmed. The team consists of Mohammad Ebrahim SHARIFI, Yawen ZHANG, and Muhammad Ibrar Ul HASSAN. The main working environment is Mohammad Ebrahim's MacBook M4 with 24 GB unified memory, using Python modules and local notebooks; Google Colab remains an optional experiment runner. The project will create a persistent linguistic resource, measure its quality, and test its usefulness within the remaining 25 days.

## Requirements from the assignment

The governing source is `project_description_2026_spelll.pdf` from the course materials, especially pages 2–5. Its resource-creation scope takes precedence over the earlier slide title “Agentic translation.”

| Requirement | Planned evidence | Source |
| --- | --- | --- |
| Create linguistic resources through agentic exploration | Versioned resource with supporting corpus examples, validation outcomes, and revisions | pp. 2–3 |
| Define evaluation and diagnose baseline failures | Dataset manifest, splits, metrics, baseline predictions, error analysis | p. 4, item 1 |
| Evaluate GPT-5 and a smaller Qwen or Llama 3 model | Comparable predictions on a fixed common evaluation set; document exact model identities | p. 4, item 1 |
| Collect resources and expose useful tools | Corpus access, pattern search, validation, persistent storage tools | p. 4, item 2 |
| Experiment with prompting, loops, and architecture | Baseline, persistent agent, controlled ablations | p. 4, item 3 |
| Group report of approximately 10 pages | Experiment history, design rationale, qualitative linguistic analysis | p. 4, item 4 |
| Conference-style paper of 6–10 pages | Problem and related work, architecture, evaluation, discussion | p. 4, item 5 |
| Runnable, documented, well-structured code | Setup instructions, pinned environment, executable demonstration | p. 5 |
| GUI or web interface | Inspect a run, resource, evidence, and results | p. 5 |
| Logs and traces | Reconstruct tool calls, observations, resource changes, costs, and termination | p. 5 |
| Tools deployed through API or MCP | Locally runnable API service, exercised by the agent | p. 5 |

Code is graded out of 10; report and article together out of 10. Treat the two written deliverables as separate unless the instructor explicitly says otherwise. The supplied ZIP contains an IEEEtran conference LaTeX template; preserve it and use it for the conference paper. Publication is an optional later opportunity, not a required outcome.

The team-confirmed 31 December deadline supersedes the slides' undated “30/05.” No new model may silently replace a specifically requested baseline: if access prevents using GPT-5 or the intended small-model family, document the issue and clarify the substitution with the instructor.

## Proposed scientific scope

Working research question: **Does an iterative agent that tests hypotheses and persists linguistic knowledge create a more accurate and useful resource than a single-pass system given the same source material?**

The working focus is Irish morphology and lemmatization, one of the explicit subtopics on page 2. The exact linguistic phenomena and resource schema will be narrowed after the data audit. This provides concrete records to inspect and a downstream task with directly checkable outputs.

If selected, the agent would examine permitted text and a small seed, propose word-form/lemma relationships and limited morphological rules, seek supporting examples and counterexamples, and save validated candidates with provenance. The resulting resource would assist a fixed lemmatization pipeline. Training a separate lemmatizer is an extension only if time and compute permit; downstream resource-assisted inference already gives a useful evaluation.

Keep the first experiment to a morphological resource and lemmatization. Avoid attempting lexicons, full grammars, translation, synthetic corpora, and knowledge graphs simultaneously.

Hypotheses to test, not promised findings:

- Iterative validation improves resource accuracy over one-pass extraction.
- Persistence across corpus batches reduces duplicate errors and improves coverage.
- A frozen induced resource improves downstream predictions relative to the same model without it.
- Improvements justify their additional calls, tokens, and runtime.

A null or negative result remains a valid result if the comparison is fair and the failure analysis is substantive.

## Irish data audit

Irish was selected by Mohammad Ebrahim on 6 December. Start with [UD Irish IDT](https://universaldependencies.org/treebanks/ga_idt/index.html), whose documentation describes manually annotated lemmas, existing train/dev/test splits, and a CC BY-SA 3.0 license. Pin a release and inspect the actual files before choosing the subset and final protocol. Access to an annotated treebank does not mean all its annotations may be exposed to the induction agent.

Complete the audit by checking:

- An accessible, appropriately licensed source corpus and a reference suitable for the chosen task.
- Enough examples to separate resource induction, development, and final evaluation.
- Linguistic challenges the team can explain and inspect with reliable references or expert help.
- A clear definition of the low-resource setting: naturally scarce resources, restricted supervision, or both.
- Manageable orthography, Unicode normalization, tokenization, and annotation conventions.
- Model support and feasible throughput on available hardware or free inference.

UD Irish IDT is the initial dataset candidate. UniMorph and Wiktionary remain possible supplementary references only if needed; audit their Irish coverage, licensing, versions, and overlap before use. Existing model pretraining may already include reference material; controlled access in our experiment cannot prove absence of pretraining contamination.

## Evaluation before agent tuning

### Data boundaries

Create immutable manifests with source versions, checksums, licenses, split membership, and normalization rules. Use source/document separation to prevent near-duplicate sentences crossing splits. Include a separate unseen-form or unseen-lemma diagnostic if the data supports it; report clearly which kind of generalization each split tests.

1. **Induction data:** the only corpus and seed labels accessible to resource-building tools. Keep any withheld reference annotations out of the agent's files and API responses.
2. **Development data:** available to the experimenter for selecting prompts, thresholds, and configurations. If development feedback reaches an agent, record this as supervision.
3. **Final test data:** labels available only to the evaluator; no tuning, persistent resource updates, or retrieval over this set. Freeze the resource before inference on test inputs.

Start with 30–50 development examples to debug the task and inspect errors. Aim for a separate final set of at least 200 evaluable items if data and quota permit, but choose the final size after the pilot and report uncertainty. These are planning targets, not assignment requirements or guarantees of statistical power.

### Comparisons

All resource-building conditions use the same permitted data, seed, normalization, and output schema. Compare downstream systems on the same examples. Keep the small model fixed for the primary architectural comparisons.

| Condition | Purpose | Priority |
| --- | --- | --- |
| Deterministic reference baseline, such as seed lookup with identity fallback for lemmas | Establish whether model complexity adds value | Core |
| Small Qwen/Llama direct prediction | Required small-model baseline | Core |
| GPT-5 direct prediction | Required large-model baseline, using limited existing credit | Core |
| Small model with fixed retrieval or one-pass resource extraction | Control for access to extra evidence | Core |
| Small-model agent with validation and persistent resource | Main experimental system | Core |
| Same agent with cross-batch resource reuse disabled | Test persistence while keeping per-run working state | Core ablation |
| Same agent without linguistic validation | Test validation; retain schema and execution checks | Secondary ablation |
| Fixed pipeline given a comparable inference budget | Distinguish adaptivity from extra computation | Pilot first; expand if affordable |

Resource creation and downstream inference are separate stages. For the main resource comparison, keep the downstream consumer fixed and swap only the resource. Do not mix changes in model, retrieval, prompt, and architecture into one unexplained improvement.

Use the common evaluation set for both the large and small baselines. If the large-model budget forces a smaller subset, select it before seeing results, evaluate every comparator on that same subset, and report larger small-model-only experiments separately. Do not compare scores from different test populations as though they are paired.

### Metrics and analysis

For the provisional morphology task:

- Resource accuracy over evaluable entries and reference coverage; report missing-reference entries separately instead of automatically treating them as false.
- Contextual lemma exact-match accuracy, plus a macro view across word types or lemmas to expose frequent-word dominance.
- Results on rare forms, unseen forms/lemmas, ambiguous forms, orthographic variants, and selected morphological categories where labels support them.
- Resource size, duplicates, contradictions, rejected hypotheses, and evidence coverage.
- Invalid tool calls, recovery attempts, stopped loops, completion rate, model calls, tokens, wall time, and monetary cost.

Use deterministic scoring for checkable outputs. A model's confidence or self-approval is not ground truth. Distinguish syntactic validity, corpus support, and independently established linguistic correctness. Audit successful and failed entries manually with references and a consistent rubric.

Report paired differences and uncertainty, resampling at an appropriate independent unit such as sentence/document or lemma rather than pretending all related tokens are independent. If affordable, repeat the main resource-building comparison three times; otherwise describe single-run results as exploratory. Reusing cached responses does not count as an independent repeat.

## Proposed implementation

Use a small Python codebase with a model-provider adapter, typed resource records, a local persistent store, an evaluation runner, and a thin web interface. Begin with one stateful agent and deterministic validators. A second agent or knowledge graph is optional and must address an observed failure.

The agent chooses its next investigation based on tool results: inspect a batch, propose a hypothesis, retrieve counterexamples, revise or reject it, save evidence, and select the next investigation. This adaptive choice is what makes the system agentic. A predetermined extract/validate/save sequence alone is a workflow baseline.

```mermaid
flowchart TD
    A[Permitted corpus and seed] --> B[Corpus tools through local API]
    C[Agent with bounded working context] --> B
    B --> C
    C --> D[Candidate resource record]
    D --> E[Schema and evidence validators]
    E -->|Revise or reject| C
    E -->|Accept with evidence| F[Versioned resource store]
    F --> C
    F --> G[Frozen resource snapshot]
    G --> H[Fixed downstream task runner]
    H --> I[Separate evaluator with hidden labels]
    C --> J[Run trace and cost ledger]
    E --> J
```

Initial tool surface:

| Tool | Responsibility |
| --- | --- |
| Read corpus batch | Return permitted examples with stable IDs |
| Search examples | Retrieve exact or pattern-based evidence and counterexamples |
| Read resource | Retrieve relevant accepted and rejected records |
| Validate candidate | Check schema, citations, conflicts, and explicit task-specific rules |
| Save or revise record | Persist a versioned candidate with validation results |
| Record checkpoint | Save resumable progress and budget use |

Start with exact/pattern retrieval and structured rules. Add embeddings or executable induced code only if the task needs them. Executable candidate rules, if introduced, run with time/resource limits and without access to hidden labels or unrelated files.

Resource records should include a stable ID, language tag, record type, proposed analysis, source example IDs, supporting/counterexample evidence, validation results, status, revision lineage, and producing run/model. Evidence strength and model confidence are separate fields.

Store semantic knowledge in resource records, episodic information in run traces, and procedural instructions in versioned prompts and tool schemas. Retrieve relevant records into bounded context instead of repeatedly appending the entire corpus.

Define maximum steps, tokens, time, retries, and spending per run; checkpoint on interruption; stop on exhausted budget, completed coverage target, or repeated lack of progress. Record the stop reason. Expose observable decisions, calls, results, and resource revisions; do not require access to a provider's private reasoning.

The web interface should load a small permitted dataset, start or resume a bounded run, show progress and errors, inspect resources with evidence, export records, and display evaluation results. A local API satisfies the planned API integration without paid hosting. Provide a saved-run replay clearly labeled as replay for demonstrations when a free endpoint is unavailable. Use local notebooks for exploration and the MacBook for the tools/API and final web demonstration. Colab notebooks remain available for compute experiments without making free Colab a web-hosting dependency.

## Compute and cost plan

See [compute options](COMPUTE_OPTIONS.md) for the initial official-source checks. No provider or exact model is finalized.

- Develop the agent, tools/API, persistence, and evaluation as Python modules on the MacBook. Use local notebooks importing those modules for data exploration and step-by-step experiments.
- Pilot a compatible 4-bit Qwen3-8B runtime on the M4/24 GB MacBook. Benchmark memory, throughput, and tool-call reliability before committing to experiment volume. Use Colab for selected experiments if local throughput is inadequate.
- Save checkpoints, resource snapshots, predictions, and run metadata to persistent storage after each batch; Colab runtime storage is temporary. Keep code and notebooks versioned in the shared repository. Record quantization and backend changes as separate configurations rather than pooling them silently.
- Preserve existing OpenAI credit for the assignment's GPT-5 baseline. An exact monetary cap remains undecided; estimate usage before the first billable run.
- Do not train or fine-tune a large model for the minimum deliverable.
- Cache by model/version, prompt, tool schema, data split, resource snapshot, and generation settings. Record cache hits and separate replay latency from live latency.
- Handle quotas with bounded retry/backoff and resumable queues. Changing model or provider creates a new experiment condition; never silently mix results.
- Pilot with a few requests, measure actual input/output/reasoning usage where exposed, and size the experiment from those measurements. Long loops may cost more than final output length suggests.

## Schedule to 31 December

| Dates in December 2026 | Work | Completion condition |
| --- | --- | --- |
| 6 | Read brief/slides, clean folder, prepare plan | Requirements and constraints recorded |
| 7–9 | Irish dataset audit, task definition, Colab/local compute pilot | One task, usable data, viable model access, and estimated run cost |
| 10–12 | Data splits, scoring, deterministic and LLM baselines; start related work | Reproducible baseline table and concrete error categories |
| 13–17 | Resource store, tools/API, bounded agent, trace logging, first interface | End-to-end run produces inspectable evidence-backed resource |
| 18–21 | Development experiments and ablations; write methods/results skeleton | Freeze prompts, architecture, resource-building protocol, and evaluation plan on 21 December |
| 22–24 | Final evaluations and qualitative audit | Saved predictions, resource versions, uncertainty estimates, failure cases |
| 25–28 | Complete group report and IEEE paper; finish interface and packaging | Full readable drafts and reproducible result tables |
| 29–30 | Fresh-environment run, cross-review, compile and inspect PDFs, prepare submission | Complete tested package by 30 December |
| 31 | Submission buffer | Submit by the confirmed course cutoff |

Write methods and experiment notes while building. Do not wait until 25 December to start either document. Keep optional extensions out of the critical path and allow for holiday availability.

If model access is unresolved by 9 December, clarify feasible baselines with the instructor immediately. If the full agent is not running by 17 December, reduce to one resource type and a smaller corpus; preserve evaluation, persistence, the interface, and reproducibility. If free quotas slow final runs, reduce the predeclared common evaluation sample and report the limitation rather than dropping the required baseline silently.

## Three-person work allocation

The roster is confirmed. Mohammad Ebrahim selected the allocation below to communicate to the team, owning the core implementation and giving the other members bounded supporting tasks. Teammate acknowledgement is pending. These are responsibilities for the students, not autonomous assistant delegations.

| Team member | Primary responsibility | Reviewable deliverable |
| --- | --- | --- |
| Mohammad Ebrahim SHARIFI | Core agent/tools, persistence, evaluation implementation, experiment execution, interface and integration | Runnable end-to-end system and reproducible comparison tables |
| Yawen ZHANG | Dataset inventory, annotation conventions, and a reference-backed review of 30–50 examples/errors | Dataset note and structured review table; no assumption of Irish fluency |
| Muhammad Ibrar Ul HASSAN | Related-work comparison, LaTeX integration, and independent setup testing | Short paper comparison table, compiled draft, and installation-test checklist |

Task checkpoints (December 2026):

- Mohammad Ebrahim: repository/setup and local feasibility pilot by 9 December; baseline comparison by 12 December; working agent by 17 December.
- Yawen: dataset inventory, license, split sizes, and field description by 9 December; reproducible preparation notebook and 10 illustrative examples by 12 December; reference-backed review of 30–50 supplied development errors by 24 December. Preserve original splits and do not use final-test annotations for development.
- Ibrar: shortlist of three relevant papers by 10 December; comparison table and short related-work draft by 14 December; LaTeX skeleton by 17 December; compile supplied sections and independently test setup instructions by 28 December. Report failures with the exact command and error.
- Everyone: submit report contributions by 27 December, review the complete package on 29 December, and finish by 30 December for submission on 31 December.

Use WhatsApp for brief progress/blocker updates every two or three days. Keep code, notebooks, task checklists, and report sources in the shared GitHub repository. Each task has one owner, a deadline, and a concrete output. Contributors submit changes on their own branches through pull requests; Mohammad Ebrahim reviews and integrates. Keep secrets and model weights out of the repository. Large run artifacts belong in persistent shared storage with paths/manifests in the repository.

All three contribute to related work, interpretation, and writing. Each experiment note records the question, changed variable, configuration, data/resource versions, measured result, interpretation, and next decision. Review results together at the baseline, working-agent, and final-evaluation milestones.

## Report and paper plan

The approximately 10-page group report should explain task/data decisions, baseline weaknesses, implementation iterations, tools and memory, experiments, qualitative artifact analysis, failures, and contributions.

The 6–10-page conference paper should present one coherent research question: introduction and related work; task/data/protocol; architecture; results and ablations; linguistic/error analysis; limitations, discussion, and future work. Use the supplied IEEE template. Verify whether references count toward the page limit before final pagination.

Read and verify the relevant references cited by the brief after choosing the subtopic; names in the assignment are leads, not an already completed literature review. Make all performance claims traceable to saved outputs. Discuss licensing, restricted-resource assumptions, possible contamination, and limits of linguistic validation.

## Planned repository organization

Create implementation directories when work starts, keeping source material unchanged:

```text
docs/                      plan, course map, experiment notes
src/                       agent, tools, storage, providers, evaluation
configs/                   versioned experiment settings
notebooks/                 Colab entry points importing shared code
data/                      manifests and permitted local data
tests/                     scoring, split isolation, persistence, API and loop tests
runs/                      traces, predictions, costs, resource snapshots
app/                       interface
report/                    group report sources
paper/                     IEEE paper sources and generated tables/figures
scripts/                   setup, demo, evaluation, report builds
```

Keep credentials out of version control. Decide which datasets and run artifacts can be committed based on size and license. Use generated tables from saved metrics so report numbers stay consistent.

## Completion checklist

- [x] Irish selected as the target language.
- [ ] Exact morphological resource task fixed after the data audit.
- [ ] Data provenance, licenses, normalization, and splits documented.
- [ ] Gold evaluation data inaccessible to induction tools.
- [ ] Both required model baselines evaluated, or an instructor-agreed substitution documented.
- [ ] Persistent resource, adaptive loop, and meaningful ablation demonstrated.
- [ ] Downstream utility and intrinsic quality measured with fair comparisons.
- [ ] Predictions, configurations, resource snapshots, traces, and costs saved.
- [ ] Usable interface and API/MCP integration work locally.
- [ ] Fresh-environment setup and small end-to-end demo pass.
- [ ] Group report and conference paper complete, compiled, and visually checked.
- [ ] Every reported result traces to an experiment; limitations and contributions are explicit.
- [ ] Submission format, platform, hour, and page-count rules checked.

## Current decisions and next action

Confirmed: Topic 1; Irish; team members Mohammad Ebrahim SHARIFI, Yawen ZHANG, and Muhammad Ibrar Ul HASSAN; deadline 31 December 2026; free-first budget; limited existing OpenAI credit; local development on the M4/24 GB MacBook selected, with local notebooks and optional Colab experiments. The source review and cleanup are complete. The first local Qwen pilot is complete. See [pilot results](../examples/pilot/README.md).

Next work: prepare the shared repository and a local Python/notebook setup that remains Colab-compatible, audit a pinned UD Irish IDT release, and run a small quantized Qwen3-8B feasibility pilot on the MacBook. Establish the data boundaries and baseline before implementing the full agent. Confirm supporting assignments and the small maximum spend before billable experiments.
