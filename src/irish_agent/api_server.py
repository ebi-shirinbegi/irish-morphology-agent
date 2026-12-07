"""FastAPI tool service, observability replay API, and lightweight interactive web UI.

Run locally:
    uvicorn irish_agent.api_server:app --host 127.0.0.1 --port 8765
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from irish_agent.data import REPO_ROOT, DatasetBundle, normalize_token
from irish_agent.morphology import lemmatize_with_resource
from irish_agent.schemas import ResourceSnapshot
from irish_agent.store import ResourceStore
from irish_agent.tools import FieldworkToolkit


class ResidualQuery(BaseModel):
    pattern: str | None = None
    side: Literal["prefix", "suffix", "any"] = "any"
    offset: int = 0
    limit: int = 25


class CorpusSearchQuery(BaseModel):
    pattern: str
    side: Literal["prefix", "suffix"] = "prefix"
    replacement: str | None = None
    right_context_regex: str | None = None
    prev_word: str | None = None
    min_stem_len: int = 2
    limit: int = 20


class RuleProposalRequest(BaseModel):
    kind: Literal["prefix", "suffix"]
    old: str
    new: str
    rationale: str = ""
    right_context_regex: str | None = None
    left_context_regex: str | None = None
    prev_words: list[str] | None = None
    min_stem_len: int = 2
    require_corpus_attestation: bool = False
    priority: int = 50
    supersede_id: str | None = None


class SupersedeRequest(BaseModel):
    rule_id: str
    reason: str = ""


def _discover_resources(runs_dir: Path, examples_dir: Path | None = None) -> dict[str, Path]:
    """Discover all saved ResourceSnapshot JSON files across runs/ and examples/."""
    found: dict[str, Path] = {}
    roots = [("", runs_dir)]
    if examples_dir is not None:
        roots.append(("examples/", examples_dir))
    for prefix, base_dir in roots:
        if not base_dir.exists():
            continue
        for run_path in sorted(base_dir.iterdir()):
            if not run_path.is_dir() or run_path.name.startswith("."):
                continue
            direct_res = run_path / "resource.json"
            if direct_res.exists():
                try:
                    ResourceSnapshot.model_validate_json(direct_res.read_text(encoding="utf-8"))
                    found[f"{prefix}{run_path.name}"] = direct_res
                except Exception:
                    pass
            res_subdir = run_path / "resources"
            if res_subdir.is_dir():
                for f in sorted(res_subdir.glob("*.json")):
                    try:
                        ResourceSnapshot.model_validate_json(f.read_text(encoding="utf-8"))
                        found[f"{prefix}{run_path.name}/{f.stem}"] = f
                    except Exception:
                        pass
    return found


def create_app(
    *,
    runs_dir: Path | None = None,
    active_run_dir: Path | None = None,
    bundle: DatasetBundle | None = None,
) -> FastAPI:
    runs_root = Path(runs_dir) if runs_dir else (REPO_ROOT / "runs")
    examples_root = None if runs_dir else (REPO_ROOT / "examples")
    active_dir = Path(active_run_dir) if active_run_dir else (runs_root / "api_workspace")
    ds = bundle or DatasetBundle()
    store = ResourceStore(active_dir)
    toolkit = FieldworkToolkit(ds, store)

    app = FastAPI(
        title="Irish Morphology Agent: Tool API & Observability UI",
        version="0.1.0",
        description="Local REST tool API, resource explorer, run trace replay, and offline Irish lemmatizer.",
    )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "active_run_dir": str(active_dir),
            "resource_version": toolkit.resource.version,
            "active_rules": len(toolkit.resource.active_rules()),
            "seed_nouns": len(ds.seed_nouns),
            "unlabelled_vocab_types": len(ds.unlabelled_vocab),
        }

    # ------------------------------------------------------------------
    # Fieldwork Tool REST Endpoints (identical contract to MCP tools)
    # ------------------------------------------------------------------
    @app.get("/api/tools/seed_summary")
    def api_seed_summary() -> dict[str, Any]:
        return toolkit.get_seed_summary()

    @app.post("/api/tools/residual_errors")
    def api_residual_errors(req: ResidualQuery) -> dict[str, Any]:
        return toolkit.inspect_residual_errors(
            pattern=req.pattern, side=req.side, offset=req.offset, limit=req.limit
        )

    @app.post("/api/tools/search_corpus")
    def api_search_corpus(req: CorpusSearchQuery) -> dict[str, Any]:
        return toolkit.search_unlabelled_corpus(
            pattern=req.pattern,
            side=req.side,
            replacement=req.replacement,
            right_context_regex=req.right_context_regex,
            prev_word=req.prev_word,
            min_stem_len=req.min_stem_len,
            limit=req.limit,
        )

    @app.get("/api/tools/resource")
    def api_inspect_resource(include_rejected: bool = True) -> dict[str, Any]:
        return toolkit.inspect_resource(include_rejected=include_rejected)

    @app.post("/api/tools/validate_rule")
    def api_validate_rule(req: RuleProposalRequest) -> dict[str, Any]:
        return toolkit.validate_rule(
            kind=req.kind,
            old=req.old,
            new=req.new,
            right_context_regex=req.right_context_regex,
            left_context_regex=req.left_context_regex,
            prev_words=req.prev_words,
            min_stem_len=req.min_stem_len,
            require_corpus_attestation=req.require_corpus_attestation,
            priority=req.priority,
            supersede_id=req.supersede_id,
        )

    @app.post("/api/tools/save_rule")
    def api_save_rule(req: RuleProposalRequest) -> dict[str, Any]:
        return toolkit.save_or_revise_rule(
            kind=req.kind,
            old=req.old,
            new=req.new,
            rationale=req.rationale,
            right_context_regex=req.right_context_regex,
            left_context_regex=req.left_context_regex,
            prev_words=req.prev_words,
            min_stem_len=req.min_stem_len,
            require_corpus_attestation=req.require_corpus_attestation,
            priority=req.priority,
            supersede_id=req.supersede_id,
            produced_by={"interface": "fastapi"},
        )

    @app.post("/api/tools/supersede_rule")
    def api_supersede_rule(req: SupersedeRequest) -> dict[str, Any]:
        return toolkit.supersede_rule(rule_id=req.rule_id, reason=req.reason)

    # ------------------------------------------------------------------
    # Saved Runs, Observability Traces, Reports & Explainable Lemmatizer
    # ------------------------------------------------------------------
    @app.get("/api/runs")
    def list_runs() -> dict[str, Any]:
        discovered = _discover_resources(runs_root, examples_root)
        items = []
        for key, path in discovered.items():
            snap = ResourceSnapshot.model_validate_json(path.read_text(encoding="utf-8"))
            run_folder = path.parent.parent if path.parent.name == "resources" else path.parent
            has_trace = (run_folder / "trace.jsonl").exists() or (run_folder / "traces").is_dir()
            has_reports = (run_folder / "reports").is_dir()
            items.append(
                {
                    "id": key,
                    "name": snap.name,
                    "version": snap.version,
                    "active_rules": len(snap.active_rules()),
                    "rejected_rules": len(snap.rejected_rules),
                    "lexicon_size": len(snap.lexicon),
                    "has_trace": has_trace,
                    "has_reports": has_reports,
                    "replay": True,
                }
            )
        return {"runs": items}

    def _load_snapshot(run_id: str) -> tuple[ResourceSnapshot, Path]:
        discovered = _discover_resources(runs_root, examples_root)
        if run_id not in discovered:
            raise HTTPException(status_code=404, detail=f"Unknown resource/run id: {run_id}")
        path = discovered[run_id]
        snap = ResourceSnapshot.model_validate_json(path.read_text(encoding="utf-8"))
        return snap, path

    @app.get("/api/resource")
    def get_resource(run_id: str = Query(..., description="Saved run/resource identifier")) -> dict[str, Any]:
        snap, _ = _load_snapshot(run_id)
        return snap.model_dump()

    @app.get("/api/traces")
    def get_traces(run_id: str = Query(..., description="Saved run identifier")) -> dict[str, Any]:
        _, path = _load_snapshot(run_id)
        run_folder = path.parent.parent if path.parent.name == "resources" else path.parent
        trace_jsonl = run_folder / "trace.jsonl"
        events: list[dict[str, Any]] = []
        if trace_jsonl.exists():
            for line in trace_jsonl.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    events.append(json.loads(line))
        else:
            traces_dir = run_folder / "traces"
            if traces_dir.is_dir():
                for tf in sorted(traces_dir.glob("*.json"))[:3]:
                    data = json.loads(tf.read_text(encoding="utf-8"))
                    if isinstance(data, list):
                        events.extend(data[:80])
        return {"run_id": run_id, "replay": True, "count": len(events), "events": events[:200]}

    @app.get("/api/reports")
    def get_reports(run_id: str = Query(..., description="Saved run identifier")) -> dict[str, Any]:
        _, path = _load_snapshot(run_id)
        run_folder = path.parent.parent if path.parent.name == "resources" else path.parent
        reports_dir = run_folder / "reports"
        reports = []
        if reports_dir.is_dir():
            for rf in sorted(reports_dir.glob("*.json")):
                reports.append(json.loads(rf.read_text(encoding="utf-8")))
        return {"run_id": run_id, "replay": True, "reports": reports}

    @app.get("/api/lemmatize")
    def api_lemmatize(
        form: str = Query(..., min_length=1),
        prev_word: str = Query("", description="Optional preceding word for contextual rules"),
        run_id: str | None = Query(None, description="Optional saved resource id; defaults to active workspace"),
    ) -> dict[str, Any]:
        if run_id:
            snap, _ = _load_snapshot(run_id)
        else:
            snap = toolkit.resource
        trace = lemmatize_with_resource(
            normalize_token(form.strip()),
            normalize_token(prev_word.strip()),
            snap,
            attested_vocab=ds.unlabelled_vocab,
        )
        return {
            "resource_name": snap.name,
            "resource_version": snap.version,
            "prediction": trace.model_dump(),
        }

    @app.get("/", response_class=HTMLResponse)
    def dashboard() -> str:
        return _DASHBOARD_HTML

    return app


_DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Irish Morphology Agent: Workbench &amp; Replay</title>
<style>
  :root { --bg: #0f172a; --card: #1e293b; --muted: #94a3b8; --text: #f1f5f9; --accent: #38bdf8; --ok: #4ade80; --warn: #fbbf24; --bad: #f87171; --border: #334155; }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }
  header { padding: 18px 28px; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
  header h1 { margin: 0; font-size: 1.25rem; }
  header .badge { background: #1d4ed8; color: #dbeafe; font-size: 0.78rem; padding: 4px 10px; border-radius: 999px; }
  main { max-width: 1180px; margin: 24px auto; padding: 0 20px 60px; display: grid; gap: 20px; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 18px 20px; }
  .card h2 { margin: 0 0 12px; font-size: 1.05rem; color: var(--accent); }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: end; }
  label { display: flex; flex-direction: column; gap: 4px; font-size: 0.85rem; color: var(--muted); }
  input, select, button { font: inherit; padding: 8px 12px; border-radius: 8px; border: 1px solid var(--border); background: #0f172a; color: var(--text); }
  button { background: var(--accent); color: #0f172a; font-weight: 600; cursor: pointer; border: none; }
  button:hover { opacity: 0.9; }
  .pill { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.78rem; background: #0f172a; border: 1px solid var(--border); margin-right: 6px; }
  .pill.ok { color: var(--ok); border-color: #166534; }
  .pill.bad { color: var(--bad); border-color: #7f1d1d; }
  .pill.warn { color: var(--warn); border-color: #78350f; }
  table { width: 100%; border-collapse: collapse; font-size: 0.86rem; margin-top: 8px; }
  th, td { text-align: left; padding: 7px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
  th { color: var(--muted); font-weight: 600; }
  code { background: #0f172a; padding: 2px 5px; border-radius: 4px; font-size: 0.84rem; }
  .result-box { margin-top: 12px; padding: 12px 14px; background: #0f172a; border-radius: 8px; border: 1px solid var(--border); }
  .tabs { display: flex; gap: 8px; margin-bottom: 12px; }
  .tab { background: #0f172a; color: var(--muted); border: 1px solid var(--border); }
  .tab.active { background: var(--accent); color: #0f172a; }
  .hidden { display: none; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
</style>
</head>
<body>
<header>
  <h1>Irish Morphology Agent: Fieldwork Workbench</h1>
  <div>
    <span class="badge">M2 TAL · Université Paris Cité</span>
    <span class="badge" id="healthBadge">Loading...</span>
  </div>
</header>
<main>
  <section class="card">
    <h2>1. Select Resource Snapshot &amp; Interactive Offline Lemmatizer</h2>
    <div class="row">
      <label style="min-width: 280px;">Saved Resource / Run (Replay)
        <select id="runSelect"></select>
      </label>
      <label>Preceding word (optional)
        <input id="prevInput" placeholder="e.g. na, an, i, go" value="i" style="width: 140px;">
      </label>
      <label>Irish noun form
        <input id="formInput" placeholder="e.g. fhear, gcimí, bhfód" value="gcéile" style="width: 200px;">
      </label>
      <button id="lemBtn">Lemmatize</button>
    </div>
    <div id="lemResult" class="result-box">Enter a form and click <strong>Lemmatize</strong> to inspect the deterministic rule chain.</div>
  </section>

  <section class="card">
    <div class="tabs">
      <button class="tab active" data-tab="rulesTab">Persisted Rules &amp; Evidence</button>
      <button class="tab" data-tab="reportsTab">Evaluation Reports</button>
      <button class="tab" data-tab="tracesTab">Run Traces (Observability)</button>
    </div>

    <div id="rulesTab">
      <div id="resourceMeta" style="margin-bottom: 10px; color: var(--muted); font-size: 0.9rem;"></div>
      <table>
        <thead><tr><th>Rule ID</th><th>Kind</th><th>Transform</th><th>Constraints</th><th>Seed (+ / -)</th><th>Corpus Attest.</th><th>Status</th></tr></thead>
        <tbody id="rulesBody"></tbody>
      </table>
    </div>

    <div id="reportsTab" class="hidden">
      <div id="reportsContainer" style="color: var(--muted);">Select a run with saved evaluation reports.</div>
    </div>

    <div id="tracesTab" class="hidden">
      <div id="tracesMeta" style="margin-bottom: 8px; color: var(--muted); font-size: 0.88rem;"></div>
      <table>
        <thead><tr><th>Step</th><th>Type</th><th>Actor</th><th>Latency / Tokens</th><th>Details</th></tr></thead>
        <tbody id="tracesBody"></tbody>
      </table>
    </div>
  </section>
</main>
<script>
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

async function loadHealth() {
  const h = await (await fetch('/api/health')).json();
  $('healthBadge').textContent = `Offline API Ready · Seed=${h.seed_nouns} · Vocab=${h.unlabelled_vocab_types}`;
}

async function loadRuns() {
  const data = await (await fetch('/api/runs')).json();
  const sel = $('runSelect');
  sel.innerHTML = '';
  for (const r of data.runs) {
    const opt = document.createElement('option');
    opt.value = r.id;
    opt.textContent = `${r.id} (v${r.version}, ${r.active_rules} rules, ${r.lexicon_size} lex)`;
    sel.appendChild(opt);
  }
  if (data.runs.length > 0) {
    await inspectSelectedRun();
    await runLemmatize();
  }
}

async function runLemmatize() {
  const runId = $('runSelect').value;
  const form = $('formInput').value.trim();
  const prev = $('prevInput').value.trim();
  if (!form) return;
  const url = `/api/lemmatize?form=${encodeURIComponent(form)}&prev_word=${encodeURIComponent(prev)}` + (runId ? `&run_id=${encodeURIComponent(runId)}` : '');
  const data = await (await fetch(url)).json();
  const p = data.prediction;
  const chain = (p.intermediate_forms || []).map(x => `<code>${esc(x)}</code>`).join(' &rarr; ');
  const rules = (p.applied_rules || []).length ? p.applied_rules.map(r => `<span class="pill ok">${esc(r)}</span>`).join('') : '<span class="pill">none</span>';
  $('lemResult').innerHTML = `
    <div>Predicted lemma: <strong style="font-size:1.15rem;color:var(--ok)">${esc(p.predicted_lemma)}</strong>
    &nbsp;<span class="pill">${esc(p.method)}</span>
    <span class="pill">resource: ${esc(data.resource_name)} v${data.resource_version}</span></div>
    <div style="margin-top:6px;color:var(--muted);">Derivation: ${chain || esc(p.form)} &nbsp;|&nbsp; Applied rules: ${rules}</div>`;
}

async function inspectSelectedRun() {
  const runId = $('runSelect').value;
  if (!runId) return;
  const res = await (await fetch(`/api/resource?run_id=${encodeURIComponent(runId)}`)).json();
  const active = (res.rules || []).filter(r => r.status === 'accepted');
  const rejected = res.rejected_rules || [];
  $('resourceMeta').innerHTML = `<strong>${esc(res.name)}</strong> (v${res.version}): ${esc(res.description || '')} | Lexicon: ${Object.keys(res.lexicon || {}).length} forms | Active rules: ${active.length} | Rejected hypotheses: ${rejected.length}`;
  const allRules = [...active, ...rejected.slice(0, 20)];
  $('rulesBody').innerHTML = allRules.map(r => {
    const c = [];
    if (r.right_context_regex) c.push(`right:/${r.right_context_regex}/`);
    if (r.left_context_regex) c.push(`left:/${r.left_context_regex}/`);
    if (r.prev_words && r.prev_words.length) c.push(`prev:[${r.prev_words.join(',')}]`);
    if (r.require_corpus_attestation) c.push('corpus_guard');
    const v = r.validation || {};
    const statusCls = r.status === 'accepted' ? 'ok' : (r.status === 'rejected' ? 'bad' : 'warn');
    return `<tr>
      <td class="mono">${esc(r.id)}</td>
      <td>${esc(r.kind)}</td>
      <td class="mono"><code>${esc(r.old)}</code> &rarr; <code>${esc(r.new || '∅')}</code></td>
      <td class="mono" style="font-size:0.78rem">${esc(c.join('; ') || '-')}</td>
      <td><span class="pill ok">+${v.seed_corrected ?? 0}</span><span class="pill ${(v.seed_broken ?? 0) ? 'bad' : ''}">-${v.seed_broken ?? 0}</span></td>
      <td>${((v.corpus_attestation_rate ?? 0) * 100).toFixed(1)}% (${v.corpus_attested_hits ?? 0}/${v.corpus_candidates_checked ?? 0})</td>
      <td><span class="pill ${statusCls}">${esc(r.status)}</span></td>
    </tr>`;
  }).join('') || '<tr><td colspan="7" style="color:var(--muted)">No rules in this resource.</td></tr>';

  // Reports
  const repData = await (await fetch(`/api/reports?run_id=${encodeURIComponent(runId)}`)).json();
  if (repData.reports && repData.reports.length) {
    $('reportsContainer').innerHTML = `<table>
      <thead><tr><th>System</th><th>Split</th><th>Token Acc</th><th>95% CI</th><th>Lemma Macro</th><th>Unseen Forms</th><th>Unseen Lemmas</th></tr></thead>
      <tbody>${repData.reports.map(r => {
        const uf = r.by_generalization?.all_unseen_forms;
        const ul = r.by_generalization?.unseen_lemma;
        return `<tr>
          <td><strong>${esc(r.system_name)}</strong></td>
          <td>${esc(r.split_name)}</td>
          <td><strong>${(r.token_accuracy*100).toFixed(1)}%</strong> (${r.correct_tokens}/${r.total_tokens})</td>
          <td>[${(r.bootstrap_ci_95[0]*100).toFixed(1)}, ${(r.bootstrap_ci_95[1]*100).toFixed(1)}]</td>
          <td>${(r.lemma_macro_accuracy*100).toFixed(1)}%</td>
          <td>${uf ? (uf.accuracy*100).toFixed(1)+'%' : '-'}</td>
          <td>${ul ? (ul.accuracy*100).toFixed(1)+'%' : '-'}</td>
        </tr>`;
      }).join('')}</tbody></table>`;
  } else {
    $('reportsContainer').textContent = 'No saved evaluation reports in this run directory.';
  }

  // Traces
  const trData = await (await fetch(`/api/traces?run_id=${encodeURIComponent(runId)}`)).json();
  $('tracesMeta').textContent = `Replay mode · Showing ${trData.events.length} of ${trData.count} recorded trace events.`;
  $('tracesBody').innerHTML = trData.events.slice(0, 60).map(e => `<tr>
    <td>${esc(e.step)}</td>
    <td><span class="pill">${esc(e.event_type)}</span></td>
    <td class="mono">${esc(e.actor)}</td>
    <td class="mono">${e.latency_seconds != null ? e.latency_seconds.toFixed(2)+'s' : '-'} · in:${e.input_tokens ?? '-'} out:${e.output_tokens ?? '-'} ${e.cache_hit ? '(cache)' : ''}</td>
    <td class="mono" style="font-size:0.78rem;max-width:460px;word-break:break-word">${esc(JSON.stringify(e.payload)).slice(0, 220)}</td>
  </tr>`).join('') || '<tr><td colspan="5" style="color:var(--muted)">No trace events recorded for this run.</td></tr>';
}

document.querySelectorAll('.tab').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    ['rulesTab', 'reportsTab', 'tracesTab'].forEach(id => $(id).classList.toggle('hidden', id !== btn.dataset.tab));
  });
});
$('lemBtn').addEventListener('click', runLemmatize);
$('runSelect').addEventListener('change', () => { inspectSelectedRun(); runLemmatize(); });
$('formInput').addEventListener('keydown', e => { if (e.key === 'Enter') runLemmatize(); });

loadHealth().then(loadRuns);
</script>
</body>
</html>
"""


# Default module-level ASGI app for `uvicorn irish_agent.api_server:app`
app = create_app()
