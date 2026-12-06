# Compute and API planning

Checked against official public documentation on 6 December 2026. The team has no new project budget and limited existing OpenAI API credit. These are planning options; account access, actual quotas, tool-calling behavior, and language suitability have not been tested.

## Working approach

Local development on Mohammad Ebrahim's MacBook M4 with 24 GB unified memory is the selected primary workflow. Use Python modules for the agent, tools/API, persistence, and evaluation, with local notebooks for familiar cell-by-cell exploration. Google Colab is an optional experiment runner if local inference is too slow. Start with a 4-bit Qwen3-8B pilot, using short bounded contexts and one request at a time; the Mac's memory is a plausible fit, but speed and peak memory still need measurement. Use fixtures and replay for software checks. Preserve existing OpenAI credit for the GPT-5 baseline specified in the assignment.

Colab is the coding notebook service intended here. Its free tier provides access to GPU compute, but hardware availability and runtime duration are not guaranteed. Run experiments interactively through notebooks, save outputs/checkpoints to persistent storage, and make interrupted batches resumable. Use the same repository code on Colab and the Mac. The final web interface can run locally; do not make a free Colab-hosted web service a project dependency. [Colab FAQ](https://research.google.com/colaboratory/faq.html)

Qwen publishes [Qwen3-8B GGUF](https://huggingface.co/Qwen/Qwen3-8B-GGUF), including a 4-bit configuration and local runtime instructions. Pin the exact weights, quantization, runtime, and context settings after the pilot. Colab CUDA and local Apple Silicon backends are separate configurations; if they differ, record and report that difference.

There is no established “best free API” for this experiment yet. The main criteria are access to the intended model family/size, language performance, reliable structured tool calls, daily token capacity, and reproducibility. A provider with an attractive free tier may still be unsuitable for the required small-model experiment.

| Route | What the documentation establishes | Decision for this project |
| --- | --- | --- |
| Google Colab notebook | Free compute including GPUs is offered with variable availability and limits | Optional compute alternative if local throughput is inadequate; checkpoint every batch |
| Local Qwen3-8B | MacBook M4 with 24 GB unified memory is available; runtime feasibility is not yet benchmarked | Primary development and inference pilot environment, plus final web demo; no new hardware purchase planned |
| Google Gemini API | A free tier provides limited access to selected models and free input/output tokens | Candidate for prototype development or an additional comparison; it does not automatically replace the required Qwen/Llama or GPT-5 baseline |
| Groq | Current model listing marks Llama 3.1 8B and Llama 3.3 70B as Enterprise, with pricing/access via sales; exact quotas depend on account | Do not assume older “free Llama 8B” guides still apply. Verify account-level access before choosing it |
| OpenRouter free variants | Documented general free-model allowance is 20 requests/minute and 50/day below the purchase threshold | Useful for a small pilot if an appropriate fixed model is available; likely tight for iterative experiments |
| Existing OpenAI credit | The team reports some credit; balance and usable model access are unverified | Small bounded GPT-5 baseline after a usage estimate and explicit numerical spending ceiling |

Sources: [Google pricing](https://aistudio.google.com/docs/pricing), [Groq supported models](https://console.groq.com/docs/models), [Groq rate limits](https://console.groq.com/docs/rate-limits), and [OpenRouter limits](https://openrouter.ai/docs/api_reference/limits). Public rate-limit tables do not establish this team's actual access. Recheck the selected service during setup.

Groq's rate-limit page includes a Qwen 27B entry, but its model listing and plan-table wording do not by themselves establish free account access for this project. A 27B model also differs from the assignment's approximately 8B framing. Do not lock the experiment around it without resolving access and the intended small-model size.

## Budget controls

Before billable calls, record the remaining credit available for the project, a small total cap chosen by the team, per-run caps, and current model prices. No credit has been spent during planning.

Estimate cost from measured pilot input/output usage and current prices, including reasoning tokens where billed, repeated context, tool definitions, and retries. Reconcile estimates against returned usage. Stop scheduling requests before the remaining budget cannot cover the configured maximum next response.

For illustration only, 50 resource-building episodes × 6 model calls each already require 300 calls before downstream evaluation. At a 50-call daily allowance that is at least six quota days, excluding retries. Batch corpus work when scientifically appropriate, cache unchanged computations, and start quota-limited runs early.

Pin model IDs, provider, prompts, resource snapshot, and inference settings in each run. Keep transport code interchangeable, but treat any actual model change as a new experimental condition. A random free-model router is unsuitable for a reproducible baseline.

Do not build the experiment around unrestricted internet access. Provide only the permitted corpus and seed through controlled tools so that reference leakage is measurable. Keep final evaluation offline from the agent's point of view.

## Setup checks still needed

- Local memory/throughput pilot on the confirmed M4/24 GB MacBook; inspect Colab GPU allocation only if using the alternative route.
- Exact remaining OpenAI credit and the team's total spending ceiling.
- A viable small Qwen/Llama model, its version, size, license, and deployment route.
- Actual account quota and 5–10 request pilot for the chosen hosted route.
- Tool-call/schema reliability, Unicode handling, latency, and tokens per episode.
- Instructor clarification if a required model is unavailable or a family/size substitution is necessary.
