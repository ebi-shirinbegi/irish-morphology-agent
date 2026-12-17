"""build the group project report as a formatted word document (.docx)."""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor


root = Path(__file__).resolve().parent.parent
fig_dir = root / "paper" / "figures"
out_path = root / "report" / "group_report.docx"
out_path.parent.mkdir(parents=True, exist_ok=True)

moss_rgb = RGBColor(0x2D, 0x5A, 0x3D)
ink_rgb = RGBColor(0x1E, 0x29, 0x3B)
muted_rgb = RGBColor(0x47, 0x55, 0x69)
amber_rgb = RGBColor(0x9A, 0x34, 0x12)


def _set_cell_bg(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top: int = 80, bottom: int = 80, left: int = 110, right: int = 110) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for edge, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="2D5A3D"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="2D5A3D"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="D1D5DB"/>'
        '<w:left w:val="none"/>'
        '<w:right w:val="none"/>'
        '<w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _add_page_number(run) -> None:
    fld_char1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instr_text = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fld_char2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fld_char3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fld_char1)
    run._r.append(instr_text)
    run._r.append(fld_char2)
    run._r.append(fld_char3)


def _setup_styles(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Inches(0.85)
    section.bottom_margin = Inches(0.85)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)
    section.different_first_page_header_footer = True

    header = section.header
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hrun = hp.add_run("Irish Morphology Agent | M2 Computational Linguistics, Université Paris Cité")
    hrun.font.name = "Calibri"
    hrun.font.size = Pt(8.5)
    hrun.font.color.rgb = muted_rgb

    footer = section.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    frun = fp.add_run("Page ")
    frun.font.name = "Calibri"
    frun.font.size = Pt(9)
    frun.font.color.rgb = muted_rgb
    pnum_run = fp.add_run()
    pnum_run.font.name = "Calibri"
    pnum_run.font.size = Pt(9)
    pnum_run.font.color.rgb = muted_rgb
    _add_page_number(pnum_run)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = ink_rgb
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(5.5)


def _h1(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = "Georgia"
    run.font.size = Pt(14.5)
    run.font.bold = True
    run.font.color.rgb = moss_rgb
    p_bdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="3" w:color="CBD5E1"/></w:pBdr>')
    p._p.get_or_add_pPr().append(p_bdr)


def _h2(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(3.5)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = "Georgia"
    run.font.size = Pt(11.8)
    run.font.bold = True
    run.font.color.rgb = ink_rgb


def _p(doc: Document, text: str, bold_prefix: str | None = None) -> None:
    p = doc.add_paragraph()
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.bold = True
        r0.font.color.rgb = ink_rgb
    r1 = p.add_run(text)
    r1.font.color.rgb = ink_rgb


def _bullet(doc: Document, bold_prefix: str, text: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3.5)
    p.paragraph_format.line_spacing = 1.12
    r0 = p.add_run(bold_prefix)
    r0.bold = True
    r1 = p.add_run(text)
    r1.font.color.rgb = ink_rgb


def _table(doc: Document, headers: list[str], rows: list[list[str]], col_widths: list[float] | None = None, align_right_cols: set[int] | None = None) -> None:
    align_right_cols = align_right_cols or set()
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    _set_table_borders(tbl)

    hdr_cells = tbl.rows[0].cells
    for j, h in enumerate(headers):
        cell = hdr_cells[j]
        _set_cell_bg(cell, "E9F0EA")
        _set_cell_margins(cell, 90, 90, 95, 95)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j in align_right_cols else WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(h)
        r.bold = True
        r.font.name = "Calibri"
        r.font.size = Pt(9.0)
        r.font.color.rgb = moss_rgb
        if col_widths:
            cell.width = Inches(col_widths[j])

    for i, row in enumerate(rows):
        cells = tbl.rows[i + 1].cells
        bg = "FAFBF9" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row):
            cell = cells[j]
            _set_cell_bg(cell, bg)
            _set_cell_margins(cell, 65, 65, 95, 95)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.line_spacing = 1.08
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j in align_right_cols else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(val)
            r.font.name = "Calibri"
            r.font.size = Pt(8.8)
            if val.startswith("agent_qwen3") or val.startswith("3-Stage") or val.startswith("Total") or val.startswith("Compiled"):
                r.bold = True
            r.font.color.rgb = ink_rgb
            if col_widths:
                cell.width = Inches(col_widths[j])

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(3)


def _figure(doc: Document, filename: str, caption: str, width_in: float = 6.3) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(fig_dir / filename), width=Inches(width_in))

    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_after = Pt(7)
    cr = cp.add_run(caption)
    cr.italic = True
    cr.font.size = Pt(9.0)
    cr.font.color.rgb = muted_rgb


def _callout(doc: Document, title: str, lines: list[str]) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.rows[0].cells[0]
    cell.width = Inches(6.6)
    _set_cell_bg(cell, "F4F8F4")
    _set_cell_margins(cell, 110, 110, 140, 140)
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        '<w:left w:val="single" w:sz="18" w:space="0" w:color="2D5A3D"/>'
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="D1DFD5"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="D1DFD5"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="D1DFD5"/>'
        "</w:tcBorders>"
    )
    tc_pr.append(borders)
    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_after = Pt(3)
    rt = p0.add_run(title)
    rt.bold = True
    rt.font.size = Pt(10.2)
    rt.font.color.rgb = moss_rgb
    for line in lines:
        p = cell.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.1
        r = p.add_run(line)
        r.font.size = Pt(9.5)
        r.font.color.rgb = ink_rgb
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def _load_active_and_rejected_rules() -> tuple[list[list[str]], list[list[str]]]:
    res = json.loads((root / "examples" / "agent_qwen3" / "resource.json").read_text(encoding="utf-8"))
    active_rows = []
    for r in res["rules"]:
        val = r.get("validation") or {}
        att = f"{100.0 * val.get('corpus_attestation_rate', 0.0):.1f}%"
        rctx = r.get("right_context_regex") or "-"
        stage = "Stage 1 (Seed)"
        if r["kind"] == "suffix":
            stage = "Stage 3 (Suffix)"
        elif r["old"] in {"t-", "n-", "h", "ph", "dt", "sh"}:
            stage = "Stage 2 (Corpus)"
        active_rows.append(
            [
                r["id"],
                stage,
                f"{r['old']} -> {r['new'] if r['new'] else '(empty)'}",
                rctx,
                str(r["priority"]),
                att,
            ]
        )
    rej_rows = []
    for r in res["rejected_rules"]:
        rej_rows.append(
            [
                r["id"],
                r["kind"],
                f"{r['old']} -> {r['new'] if r['new'] else '(empty)'}",
                r.get("rationale") or "Failed precision and corpus attestation checks",
            ]
        )
    return active_rows, rej_rows


def build_report() -> None:
    doc = Document()
    _setup_styles(doc)

    # title header block
    tp = doc.add_paragraph()
    tp.paragraph_format.space_before = Pt(4)
    tp.paragraph_format.space_after = Pt(3)
    tr = tp.add_run("Irish Morphology Agent: Technical Group Report")
    tr.font.name = "Georgia"
    tr.font.size = Pt(20)
    tr.font.bold = True
    tr.font.color.rgb = moss_rgb

    sub = doc.add_paragraph()
    sub.paragraph_format.space_after = Pt(8)
    sr = sub.add_run(
        "Topic 1: Agentic ML for Low-Resource Languages (Combining Sub-Topics 2 & 3)\n"
        "Course: AI Agents, From Language Generation to Task Automation | M2 Computational Linguistics, Université Paris Cité"
    )
    sr.font.size = Pt(10.5)
    sr.font.color.rgb = muted_rgb

    _table(
        doc,
        ["Project Field", "Details"],
        [
            ["Team Members", "Mohammad Ebrahim Sharifi (Lead), Yawen Zhang, Muhammad Ibrar Ul Hassan"],
            ["Instructor", "Louis Jourdain (M2 CL, Université Paris Cité, 2026)"],
            ["Target Language & Data", "Modern Irish (Gaeilge) Nouns | UD Irish IDT (commit a0f9f5ac, CC BY-SA 3.0)"],
            ["Models Evaluated", "qwen3:8b (local 8B via Ollama Metal), qwen2.5:7b (baseline), gpt-5.4 (frontier upper bound)"],
            ["Total API Spend", "$0.2438 USD total ($0.00 inference after offline compilation)"],
            ["Repository", "https://github.com/ebi-shirinbegi/irish-morphology-agent"],
        ],
        col_widths=[1.8, 4.8],
    )

    _callout(
        doc,
        "Executive Summary",
        [
            "1. Why direct prompting fails on local 8B models: Direct prompting of qwen3:8b on Irish nouns achieves only 61.0% on our dev slice (both 0-shot and 8-shot) and 60.7% on our frozen held-out test slice. The model frequently drops fada accents, skips initial consonant mutations, and guesses invalid stems.",
            "2. Our solution: Instead of querying an LLM per token, we build a stateful three-stage fieldwork agent that queries residual errors, probes a 3,949-sentence unlabelled Irish corpus, validates candidate rules with a dual-track verifier, and saves a deterministic 31-rule JSON resource.",
            "3. Held-out test performance: Evaluated once on the frozen UD Irish IDT test split (2,603 nouns, zero tuning on test), the compiled qwen3:8b resource reaches 82.6% accuracy (97.6% lenition, 98.1% eclipsis, 100.0% t-prothesis), beating every deterministic baseline (p < 0.001). On the paired 219-token test slice, it scores 84.5% vs 60.7% direct qwen3:8b (+23.7 pts, p < 0.001), runs offline in under 10 ms at $0 inference cost, and recovers most of the gap toward 0-shot gpt-5.4 (94.1%).",
        ],
    )

    # section 1
    _h1(doc, "1. Problem Statement and Irish Noun Morphology")
    _p(
        doc,
        "Neural language models perform well on high-resource languages where dictionary forms and inflection tables appear millions of times during pretraining. On genuinely low-resource or regional languages, token-level morphological accuracy drops sharply. In Modern Irish (Gaeilge), noun lemmatization cannot be reduced to stripping word endings because grammatical context alters both the beginning and the end of a noun at the same time.",
    )
    _p(
        doc,
        "Specifically, an Irish noun in running text can undergo initial lenition (séimhiú, inserting h after an initial consonant as in ghaelscoil -> gaelscoil), initial eclipsis (urú, prepending a nasal or voiced stop such as gclár -> clár or bhfód -> fód), vowel/s prothesis (t-ainm -> ainm, tseachtain -> seachtain, hoíche -> oíche), and plural or genitive suffixation and slenderization (dúshláin -> dúshlán, preátaí -> preáta). Many frequent tokens combine both edges in a single form, such as an phoill -> poll or na gcimí -> cime.",
    )
    _p(
        doc,
        "During early pilot experiments (pilot01 and pilot02), naive prefix extraction also broke immediately due to overlapping initial strings. Stripping only the unshared prefix between bhfód and fód produces bh -> empty, which later corrupts lenited bh- words such as bhaint -> aint. Likewise, extracting an unconditioned h -> empty rule from hoíche -> oíche deletes initial h on genuine h-words if no vowel right-context filter is enforced. Solving these failures requires ordered, context-aware morphological rules verified against corpus evidence.",
    )

    # section 2
    _h1(doc, "2. Dataset Audit and Low-Resource Fieldwork Protocol")
    _h2(doc, "2.1 Pinned Treebank Audit and Split Hygiene")
    _p(
        doc,
        "We pin the Universal Dependencies Irish Dependency Treebank (UD_Irish-IDT, Lynn & Foster 2016) at commit a0f9f5aca253e793be73af2daf566fe3ff4e4aa8 under the CC BY-SA 3.0 license and filter tokens with gold UPOS = NOUN. An automated audit confirms zero missing lemmas, zero multi-word token spans inside noun targets, and 100% Unicode NFC normalization across train and dev splits.",
    )
    _p(
        doc,
        "Crucially, hashing full sentences revealed three verbatim duplicate sentences shared between official UD train and dev (sent IDs 649/1949, 774/1047, 874/1222) and three shared between train and test (sent IDs 37, 77, 109). To prevent memorization leakage, we exclude all train-dev duplicates from both the labelled seed and the unlabelled raw corpus, and also strip intra-train duplicates of seed sentences. Our evaluator reports both full official accuracy and deduplicated accuracy.",
    )

    _h2(doc, "2.2 Simulated Low-Resource Split (configs/protocol_v1.json)")
    _p(
        doc,
        "Using all 28,399 training nouns creates a 74.8% exact form overlap with dev, turning the problem into dictionary lookup (83.5% accuracy by memorization alone). To enforce an authentic low-resource setting, we hide all full-treebank annotations and restrict the system strictly to four clean views summarized in Table 1.",
    )

    _table(
        doc,
        ["Split / Subset", "File Source", "Sents", "Noun Tokens", "Unseen Forms", "Unseen Lemmas"],
        [
            ["Labelled Seed (seed=42)", "ga_idt-ud-train (filtered)", "50", "367 (319 forms)", "276 lemmas", "Gold FEATS hidden"],
            ["Raw Unlabelled Corpus", "ga_idt-ud-train (remaining)", "3,949", "12,680 types", "Zero overlap w/ dev", "Plain lowercase strings"],
            ["Dev Full (dev_full)", "ga_idt-ud-dev", "429", "2,640", "83.3% (2,200)", "70.8% (1,870)"],
            ["Dev Common Slice (seed=2026)", "42 non-dup dev sents", "37", "205", "85.4% (175)", "71.2% (146)"],
            ["Held-Out Test Full (frozen)", "ga_idt-ud-test", "415", "2,603", "83.1% (2,163)", "70.5% (1,836)"],
            ["Held-Out Test Slice (frozen)", "42 non-dup test sents", "39", "219", "81.7% (179)", "74.4% (163)"],
        ],
        col_widths=[1.55, 1.35, 0.55, 1.05, 1.05, 1.05],
        align_right_cols={2},
    )

    _p(
        doc,
        "Two protocol guards deserve emphasis. First, gold UD morphological tags (FEATS, XPOS, DEPREL) are stripped from the seed and never exposed to any tool, baseline, or agent; they are read only after evaluation by the diagnostic error scorer. Second, even though the 3,949-sentence raw corpus has zero lemmas or tags, 79.8% of dev gold lemmas appear somewhere inside it as unmutated lowercase surface words. That makes raw-corpus attestation a realistic, leakage-free linguistic verification signal.",
    )

    _h2(doc, "2.3 Ten Explained Irish Noun Examples from UD Irish IDT")
    _p(
        doc,
        "To ground the problem concretely, Table 2 presents ten representative noun tokens extracted directly from our dataset audit notebook (notebooks/01_irish_ud_exploration.ipynb), spanning every major inflectional and disambiguation pattern.",
    )

    _table(
        doc,
        ["#", "Category", "Prev", "Surface Form", "Gold Lemma", "Linguistic Mechanism"],
        [
            ["1", "identity", "don", "leanbh", "leanbh", "Uninflected citation form stays unchanged"],
            ["2", "prefix_lenition", "sa", "ghaelscoil", "gaelscoil", "Initial lenition inserts h after g after article sa"],
            ["3", "prefix_eclipsis", "i", "dtaca", "taca", "Initial eclipsis adds d before t after preposition i"],
            ["4", "prefix_t_prothesis", "'n", "t-ainm", "ainm", "t- prefixed before vowel-initial noun after definite article"],
            ["5", "prefix_h_prothesis", "na", "hoíche", "oíche", "h prefixed before vowel-initial genitive singular after na"],
            ["6", "suffix_inflection", "na", "dúshláin", "dúshlán", "Plural/genitive slenderization inserts i before final n"],
            ["7", "mutation+inflection", "an", "phoill", "poll", "Initial lenition (p -> ph) combined with internal vowel change (o -> oi)"],
            ["8", "stem_or_irregular", "an", "áir", "ár", "Internal genitive slenderization without external affix"],
            ["9", "contextual (seed)", "a", "dtí", "teach", "Eclipsed dative/genitive form of teach (house) after a"],
            ["10", "contextual (dev)", "ar", "tí", "tí", "Idiomatic noun tí in ar tí (about to), must not become teach"],
        ],
        col_widths=[0.28, 1.15, 0.45, 0.92, 0.85, 2.95],
    )

    # section 3
    _h1(doc, "3. System Architecture, Tools, and Observability")
    _h2(doc, "3.1 Dual-Exposed Tool Layer (FastAPI REST + MCP)")
    _p(
        doc,
        "Every inspection, validation, and resource persistence operation lives in src/irish_agent/tools.py behind a unified Python toolkit. The exact same operations are served over two standard protocols: (1) a FastAPI REST API (src/irish_agent/api_server.py) that also hosts our interactive literary fieldwork web workbench, and (2) a Model Context Protocol stdio server (src/irish_agent/mcp_server.py) verified end to end by automated client tests.",
    )
    _bullet(doc, "seed_summary & residual_errors: ", "Summarize seed size and surface remaining mispredicted (form, lemma) pairs sorted by frequency, strictly hiding gold UD FEATS.")
    _bullet(doc, "mine_patterns: ", "Extract frequent unshared prefix and suffix differences over remaining seed errors while filtering out already-accepted and previously rejected hypotheses.")
    _bullet(doc, "corpus_prefix_scan & corpus_probe: ", "Scan the 12,680-type raw unlabelled corpus for any prefix replacement (testing whether old+stem maps to an existing raw type new+stem), discovering genuine mutations absent from the tiny 50-sentence seed.")
    _bullet(doc, "propose_rule & supersede_rule: ", "Run the dual-track validator on a candidate rule. Accepted proposals bump the versioned resource snapshot; rejected proposals are persisted so open loops avoid retrying them.")

    _figure(
        doc,
        "fig_architecture.png",
        "Figure 1: System architecture. The stateful three-stage agent compiles resource.json through FastAPI/MCP tools and dual-track validation, decoupling induction from fast offline deterministic inference.",
        width_in=6.5,
    )

    _h2(doc, "3.2 Dual-Track Validation and Composable Inference")
    _p(
        doc,
        "A 50-sentence seed cannot guarantee two occurrences for every valid Irish mutation (for instance, t-, n-, and h-prothesis are sparse in 367 noun tokens). Therefore, propose_rule validates candidates along two complementary tracks:",
    )
    _bullet(doc, "Track A (Seed + Corpus Plausibility): ", "Accepts a rule when it fixes at least 2 distinct seed lemmas with positive net seed gain (fixes > regressions) and achieves minimum raw-corpus plausibility, or fixes a strong corpus-attested single-lemma pair.")
    _bullet(doc, "Track B (Unsupervised Corpus-Verified Mutations): ", "Evaluates prefix candidates with short surface edit length that cover at least 20 distinct types in the raw corpus. If >= 45% of sampled old+stem words map to valid unmutated new+stem words already attested in the raw corpus, Track B accepts the rule with zero labelled seed examples required.")

    _p(
        doc,
        "Once induction finishes, src/irish_agent/morphology.py runs a deterministic four-step pipeline over resource.json: (1) check contextual and default seed lexicon entries; (2) apply the highest-priority matching prefix rule (ranking longer clusters such as bhf -> f above bh -> b); (3) re-check the seed lexicon on the stripped stem (handling composed prefix_then_lexicon words like gcluin -> cluin); and (4) apply a corpus-attested suffix rule when needed (prefix_and_suffix). Inference over 2,603 test tokens runs offline in under 10 milliseconds at zero API cost.",
    )

    _h2(doc, "3.3 Web Workbench and Run Observability")
    _p(
        doc,
        "Every agent execution writes a versioned resource.json, per-step snapshot JSONs, evaluation reports, paired bootstrap comparisons, and a structured trace.jsonl log tracking tool arguments, validator verdicts, model latency, token counts, and API spend. The web workbench served at http://127.0.0.1:8765 uses a literary serif and warm parchment-and-moss interface where an instructor or linguist can inspect all active/rejected rules, replay historical runs, view full execution traces, and test live interactive lemmatization offline without requiring Ollama.",
    )

    # section 4
    _h1(doc, "4. Iterative Loop Engineering Log (pilot01 to 3-Stage Graph)")
    _p(
        doc,
        "A core lesson of this project is that local 8B open-weight models behave very differently from frontier API models inside multi-step tool loops. When we ran qwen3:8b (5.2 GB Metal runner, think=False) inside standard open-ended ReAct loops, we observed six concrete trace failures before reaching our clean three-stage graph architecture. Table 3 summarizes every measured iteration on dev_full (n = 2,640).",
    )

    _table(
        doc,
        ["Iteration", "Architecture / Change", "Steps", "Rules (A/R)", "Wall (s)", "Dev Acc", "Key Trace Diagnostic"],
        [
            ["pilot01", "Early seed loop w/ bh->b prompt hint", "-", "1 / -", "-", "-", "Prompt example leaked directly into model output"],
            ["pilot02", "Neutral prompt + inspect + stop guard", "-", "1 / -", "-", "55.8%", "Proposed fh->f only (+41 dev nouns over lookup)"],
            ["v1", "Open ReAct, 8 tools, 10 optional params", "8", "0 / 0", "131.9", "55.8%", "8B model filled empty replacements and random context"],
            ["v2", "5 tools, atomic propose, literal th->t hint", "18", "2 / 12", "282.8", "58.6%", "Model copied literal 't' onto unrelated prefixes"],
            ["v3", "JSON ReAct, removed literal hint, mine tool", "29", "8 / 5", "532.0", "67.3%", "Beat direct Qwen3 (+6.3 pts on slice), repeated dao->du"],
            ["v4", "Filtered rejected rules from mine_patterns", "26", "12 / 14", "609.0", "70.2%", "Beat naive miner (+2.1 pts), slow 6-turn ping-pong"],
            ["v5", "1-turn state brief, phase indicator", "25", "16 / 7", "250.4", "71.7%", "2.4x faster, stopped early before suffix stage"],
            ["v6", "Raw regex param + corpus prefix scan", "26", "14 / 12", "238.6", "71.2%", "Vowel regex leaked onto consonant rules (gh, ts)"],
            ["3-Stage Graph", "3-stage graph + bool vowel_only + 1-retry", "38", "31 / 6", "348.2", "78.5%", "0 invalid calls, beats every baseline (p < 0.001)"],
        ],
        col_widths=[0.78, 1.85, 0.45, 0.72, 0.55, 0.62, 1.63],
        align_right_cols={2, 4, 5},
    )

    _figure(
        doc,
        "fig_iterations.png",
        "Figure 2: Development accuracy across seven systematic agent iterations with qwen3:8b on dev_full (n = 2,640), climbing from 55.8% to 78.5%.",
        width_in=4.7,
    )

    _p(
        doc,
        "Three engineering design rules emerged directly from reading these trace files: (1) Replace sliding chat histories with a deterministic one-turn state brief (cutting runtime from 609.0 s in v4 to 250.4 s in v5 and eliminating history ping-pong); (2) Replace raw regular expression parameters with safe semantic booleans (vowel_only: bool), because an 8B model frequently copies example regex strings onto the wrong consonant classes; and (3) Enforce explicit stage transitions (Seed Prefixes -> Unsupervised Corpus Scan -> Suffix Candidates) with a single-turn validation error retry, which eliminated malformed calls completely (0 invalid calls out of 38 steps) and unlocked +6.8 points over v5.",
    )

    # section 5
    _h1(doc, "5. Experimental Results, Ablations, and Model Comparisons")
    _h2(doc, "5.1 Development Results (dev_full and dev_common_slice)")
    _p(
        doc,
        "Before touching the test split, we benchmarked five deterministic baselines, three direct LLM configurations, and our 3-stage agent on dev. We used a 1,000-resample sentence-cluster bootstrap for 95% confidence intervals and paired significance tests. All results come from saved JSON reports in runs/baselines_v2/ and examples/agent_qwen3/.",
    )

    _table(
        doc,
        ["System", "Dev Full (n=2,640)", "Dedup", "Macro", "Unseen Form", "Dev Slice (n=205)", "Inference Cost / Time"],
        [
            ["identity", "50.6% [48.5, 52.8]", "50.7%", "50.0%", "47.3%", "47.8% [40.4, 56.6]", "Offline, <0.01s"],
            ["seed_lookup", "55.8% [53.5, 57.8]", "55.8%", "52.0%", "47.3%", "51.2% [43.4, 60.0]", "Offline, <0.01s"],
            ["direct_qwen2.5:7b (0-sh.)", "-", "-", "-", "-", "54.1% [48.5, 61.0]", "$0.00, 199.6s"],
            ["direct_qwen3:8b (0-sh.)", "-", "-", "-", "-", "61.0% [53.0, 69.4]", "$0.00, 252.6s"],
            ["direct_qwen3:8b (8-sh.)", "-", "-", "-", "-", "61.0% [53.7, 68.9]", "$0.00, 227.4s"],
            ["naive_prefix_miner", "68.1% [66.3, 69.9]", "68.1%", "63.8%", "62.1%", "65.8% [59.0, 73.1]", "Offline, <0.01s"],
            ["conditioned_prefix_miner", "71.7% [69.9, 73.6]", "71.8%", "68.7%", "66.5%", "69.8% [63.6, 76.5]", "Offline, <0.01s"],
            ["conditioned_corpus_miner", "75.3% [73.5, 77.1]", "75.4%", "73.2%", "70.8%", "73.7% [67.9, 79.8]", "Offline, <0.01s"],
            ["agent_qwen3:8b (full)", "78.5% [76.6, 80.2]", "78.5%", "76.3%", "74.6%", "75.6% [70.3, 81.4]", "$0.00, <0.01s offline"],
            ["direct_gpt-5.4 (0-sh.)", "-", "-", "-", "-", "93.7% [90.7, 96.8]", "$0.1206 (5+200 tok)"],
        ],
        col_widths=[1.45, 1.15, 0.55, 0.55, 0.68, 1.12, 1.1],
        align_right_cols={2, 3, 4},
    )

    _h2(doc, "5.2 Frozen Held-Out Test Evaluation and Hardware Notes")
    _p(
        doc,
        "After freezing all rules, baselines, and prompts on dev, we downloaded ga_idt-ud-test.conllu once (SHA-256 prefix 01aa878295cc...) and ran the complete evaluation pipeline with zero modifications. Table 5 reports exact held-out test metrics across 2,603 nouns and the paired 219-token test slice.",
    )
    _p(
        doc,
        "Model availability and hardware transparency: Two external constraints arose during model evaluation. First, the OpenAI API returned HTTP 404 for the deprecated gpt-5 identifier, so we evaluated the active flagship gpt-5.4 model with reasoning_effort='none' ($0.1206 on dev slice and $0.1232 on test slice, $0.2438 total project spend). Second, while we installed qwen3.5:9b (7.6 GB) via Ollama 0.40.12, running inference on Apple Silicon crashed reliably in Ollama's MLX runner with signal: broken pipe even after unloading other models; therefore qwen3:8b remained our local benchmark model.",
    )

    _table(
        doc,
        ["System", "Test Full (n=2,603)", "Dedup", "Macro", "Unseen Form", "Test Slice (n=219)", "Paired Delta vs Agent"],
        [
            ["identity", "51.4% [48.8, 54.1]", "51.4%", "51.6%", "49.5%", "51.6% [44.2, 58.5]", "-31.2 pts*"],
            ["seed_lookup", "57.7% [55.5, 59.9]", "57.6%", "53.4%", "49.5%", "58.0% [52.0, 64.0]", "+24.9 pts (p<0.001)"],
            ["direct_qwen3:8b (0-sh.)", "-", "-", "-", "-", "60.7% [51.8, 67.9]", "+23.7 pts (slice, p<0.001)"],
            ["naive_prefix_miner", "69.5% [67.1, 71.9]", "69.4%", "65.2%", "63.7%", "70.3% [64.1, 76.3]", "+13.1 pts (p<0.001)"],
            ["conditioned_prefix_miner", "73.1% [70.7, 75.6]", "73.1%", "70.1%", "68.1%", "74.4% [68.5, 79.9]", "+9.5 pts (p<0.001)"],
            ["conditioned_corpus_miner", "79.7% [77.8, 81.6]", "79.7%", "76.9%", "76.0%", "82.2% [75.9, 87.5]", "+2.9 pts (p<0.001)"],
            ["agent_qwen3:8b (full)", "82.6% [80.7, 84.4]", "82.6%", "80.0%", "79.5%", "84.5% [79.8, 88.9]", "Reference (31 rules)"],
            ["direct_gpt-5.4 (0-sh.)", "-", "-", "-", "-", "94.1% [91.3, 97.1]", "-9.6 pts (slice, p<0.001)"],
            ["Ablation: no_corpus_track", "72.8% [70.5, 75.1]", "72.8%", "69.5%", "67.7%", "73.5% [67.0, 79.2]", "-9.8 pts (12 rules)"],
            ["Ablation: no_validation", "82.5% [80.6, 84.3]", "82.5%", "79.9%", "79.4%", "84.5% [79.8, 88.9]", "-0.1 pts (34 rules)"],
            ["Ablation: no_persistence", "82.8% [81.0, 84.6]", "82.8%", "80.4%", "79.8%", "85.4% [80.5, 89.8]", "+0.2 pts (31 rules)"],
        ],
        col_widths=[1.42, 1.12, 0.50, 0.50, 0.65, 1.12, 1.29],
        align_right_cols={2, 3, 4},
    )

    _figure(
        doc,
        "fig_test_comparison.png",
        "Figure 3: Frozen held-out test accuracy with 95% bootstrap intervals across the full split (n = 2,603) and the common slice (n = 219).",
        width_in=6.5,
    )

    _h2(doc, "5.3 Key Quantitative Findings and Ablation Interpretation")
    _bullet(doc, "Large gain over direct 8B prompting (+23.7 pts on test slice): ", "While 0-shot qwen3:8b achieves 60.7% (133/219) and takes 179.9 seconds, the persistent 31-rule resource compiled by the exact same qwen3:8b model jumps to 84.5% (185/219, 62 fixes vs 10 breaks, 95% CI [+17.8, +31.7], p < 0.001). Even more striking, compiling the resource once on dev/seed transfers slightly better on held-out test (82.6% full) than dev (78.5%).")
    _bullet(doc, "Beating every deterministic miner (+2.9 pts over strongest miner): ", "On test_full (n = 2,603), the agent reaches 82.6% vs 79.7% for conditioned_corpus_miner (91 fixes vs 16 breaks, p < 0.001) and 69.5% for naive_prefix_miner (375 fixes vs 33 breaks, p < 0.001). Paired bootstrap differences remain statistically significant even after accounting for sentence clustering.")
    _bullet(doc, "Why Track B raw-corpus probing matters (-9.8 pts when removed): ", "Ablating Track B (no_corpus_track) drops test accuracy from 82.6% to 72.8% and reduces active rules from 31 to 12. Without scanning raw text for rare mutations, the model never discovers t-, n-, h, ph, dt, or sh prefixes.")
    _bullet(doc, "Validation hygiene and the persistence nuance: ", "Disabling validation (no_validation) lets three noisy rules enter (dao -> du, thaí -> empty, ithe -> th; 34 rules total), nudging test score down to 82.5%. Meanwhile, no_persistence scores 82.8% inside our constrained 3-stage graph only because the graph externally schedules stages and differs on one corpus-attestation flag on ph -> p. In open-ended ReAct loops (v3 vs v4), persistence of rejected rules was indispensable to stop dao -> du loops.")
    _bullet(doc, "Frontier LLM comparison (gpt-5.4): ", "On the 219-token test slice, 0-shot gpt-5.4 reaches 94.1% (206/219) for $0.1232 (33.3k input tokens, 2.7k output tokens). Notably, our lightweight offline agent still beats gpt-5.4 on 9 tokens where exact seed forms or regular mutations apply, while losing 30 unseen suffix/irregular tokens.")

    _figure(
        doc,
        "fig_categories.png",
        "Figure 4: Held-out test accuracy broken down by morphological category (n = 2,603). Our agent solves 97.6% to 100.0% of lenition, eclipsis, and t-prothesis.",
        width_in=6.5,
    )

    # section 6
    _h1(doc, "6. Qualitative Analysis of Persisted Artefacts and Error Cases")
    _h2(doc, "6.1 Complete Inventory of the 31 Active Rules and 6 Rejected Proposals")
    _p(
        doc,
        "Table 6 lists every active rule and rejected proposal extracted directly from examples/agent_qwen3/resource.json (version 38). Without any hardcoded Irish grammar in Python or prompts, the agent recovers all 20 canonical Irish initial consonant mutations and vowel protheses alongside 11 corpus-verified suffix reductions, while cleanly catching 6 spurious or over-specific candidates.",
    )

    active_rows, rej_rows = _load_active_and_rejected_rules()
    _table(
        doc,
        ["Rule ID", "Discovery Stage", "Transform", "Right Ctx", "Prio", "Corpus Attest."],
        active_rows,
        col_widths=[1.38, 1.15, 1.18, 1.25, 0.55, 1.09],
        align_right_cols={4, 5},
    )

    _p(doc, "Rejected hypotheses preserved for negative memory (preventing re-proposal loops):", bold_prefix="Negative Memory Audit: ")
    _table(
        doc,
        ["Rule ID", "Kind", "Transform", "Why Validator Rejected Proposal"],
        rej_rows,
        col_widths=[1.35, 0.70, 1.20, 3.35],
    )

    _h2(doc, "6.2 Qualitative Breakdown of Remaining Dev Errors")
    _p(
        doc,
        "On held-out test, our compiled agent achieves 97.6% on prefix_lenition (401/411), 98.1% on prefix_eclipsis (157/160), 100.0% on prefix_t_prothesis (22/22), 82.4% on prefix_h_prothesis (14/17), 100.0% on prefix_then_lexicon (68/68), and 78.7% on prefix_and_suffix (37/47). Notice in Figure 4 that naive_prefix_miner reaches 100.0% on the 17 h-prothesis tokens only via an unconditioned h -> empty rule that accidentally deletes initial h on regular h-words. To understand the remaining 564 dev errors, we exported 50 stratified error cases (docs/ERROR_REVIEW.md) and grouped representative diagnostics in Table 7.",
    )

    _table(
        doc,
        ["Category / Failure Mode", "Prev + Form", "Predicted -> Gold", "Method", "Diagnostic Explanation"],
        [
            ["Unseen suffix / palatalization", "ach preátaí", "preátaí -> preáta", "identity", "Missing plural -aí -> -a or low base attestation"],
            ["Unseen suffix / resyllabification", "na francaigh", "francaigh -> francach", "identity", "Needs multi-char palatal alternation -aigh -> -ach"],
            ["Unseen suffix + mutation", "an phoill", "poill -> poll", "prefix_rule", "Lenition p->ph solved cleanly; genitive slenderization missed"],
            ["Unseen suffix + mutation", "na huimhreacha", "uimhreacha -> uimhir", "prefix_rule", "h-prothesis stripped cleanly; syncopated plural -eacha missed"],
            ["Suffix over-stripping on base", "na cruinne", "cruinne -> cruinn", "suffix_rule", "Rule r026_suff_e_empty stripped uninflected base noun"],
            ["Mutation solved, suffix over-strip", "ón bhaile", "bail -> baile", "prefix_and_suffix", "Lenition bh->b succeeded, then r026_suff_e_empty over-stripped e"],
            ["Mutation solved, suffix over-strip", "an t-amhránaí", "amhrán -> amhránaí", "prefix_and_suffix", "t-prothesis stripped cleanly, then r030_suff_aí_empty over-stripped"],
            ["Mutation solved, suffix over-strip", "i bpáirtí", "páirt -> páirtí", "prefix_and_suffix", "Eclipsis bp->p succeeded, then r024_suff_í_empty over-stripped"],
            ["Stem-internal alternation", "an áir / mé fir", "áir->ár / fir->fear", "identity", "Internal vowel umlaut outside prefix/suffix template space"],
            ["Suppletive / vowel stem", "na mara / an lae", "mar->muir / lae->lá", "suffix/id", "Suppletive genitive stems outside regular affix rules"],
            ["Unhyphenated / false prefix", "na neilean / do bheith", "neilean->eilean / beith->bheith", "identity/pref", "Missing unhyphenated n- and over-applied bh->b on base form"],
            ["Dataset typo / abbreviation", "mar amhranaí / , co.", "amhranaí->amhránaí / co.->contae", "identity", "Annotated Typo=Yes (missing fada) and Abbr=Yes (Co.)"],
        ],
        col_widths=[1.42, 1.05, 1.25, 0.92, 1.96],
    )

    _p(
        doc,
        "A careful manual check of the heuristic diagnosis strings in ERROR_REVIEW.md clarified an important nuance on composed errors like bhaile -> bail, t-amhránaí -> amhrán, n-ithe -> ith, and bpáirtí -> páirt: in every one of those cases, the prefix rule succeeded cleanly and recovered the true initial letter, after which a broad suffix deletion rule fired on the uninflected final vowel. Restricting suffix rules with tighter corpus frequency ratios or POS disambiguation would recover both categories simultaneously.",
    )

    # section 7
    _h1(doc, "7. Reproducibility, Packaging, and Automated Verification")
    _p(
        doc,
        "To meet strict reproducibility and zero-setup grading criteria, the repository separates immutable source snapshots from raw downloads and local experimental runs:",
    )
    _bullet(doc, "One-command setup & execution (run.sh and Dockerfile): ", "Running ./run.sh offline verifies the pinned data files via data.sha256, runs all 22 automated pytest checks, serves the FastAPI workbench on port 8765 using the saved snapshot under examples/agent_qwen3/, and exposes live interactive lemmatization without requiring Ollama or an API key.")
    _bullet(doc, "Data isolation and leakage tests (tests/test_data_isolation.py): ", "Automated tests assert that seed_summary and residual_errors never contain UD FEATS or DEPREL columns, that raw_corpus has zero sentence overlap with seed or dev, that train-dev duplicates are excluded, and that ga_idt-ud-test.conllu remains hashed and separated.")
    _bullet(doc, "HTTP client and MCP parity (tests/test_servers.py & scripts): ", "Tests exercise every FastAPI REST endpoint, the JSON MCP tool registry, and the web dashboard, while scripts/run_agent.py --via-api confirms remote agent execution against a live tool server.")

    # section 8
    _h1(doc, "8. Limitations, Team Contributions, and Future Work")
    _h2(doc, "8.1 Current Limitations")
    _bullet(doc, "Gold UPOS noun filtering: ", "We evaluate on gold UD NOUN tokens rather than running an end-to-end POS tagger; applying the same rules to raw untagged text would fire noun rules on verbs and adjectives.")
    _bullet(doc, "Affix template ceiling: ", "Because rule objects modify leading prefixes or trailing suffixes, stem-internal slenderization (fear -> fir, corp -> coirp) and suppletive pairs (lá -> lae) remain bounded around 2.7% accuracy.")
    _bullet(doc, "Single local model family: ", "Hardware runner errors prevented benchmarking qwen3.5:9b on Ollama MLX, so our local findings rest on qwen3:8b and qwen2.5:7b.")

    _h2(doc, "8.2 Project Workflow and Future Work")
    _p(
        doc,
        "All source code, data audit scripts, FastAPI/MCP servers, the literary web workbench, Jupyter data exploration, baseline and frozen held-out test evaluations, and writing deliverables reside cleanly in the GitHub repository with offline replay snapshots under examples/. For future extensions, three concrete upgrades stand out: (1) adding infix/palatalization templates gated by corpus frequency ratios to eliminate suffix over-stripping on uninflected bases; (2) inducing left-context trigger probabilities over prepositions and articles (i, an, na, sa, do) to disambiguate homographs and prevent false lenition on words like do bheith; and (3) extending the exact three-stage fieldwork harness to Irish verbs, adjectives, and sister Celtic treebanks such as Breton and Scottish Gaelic.",
    )

    doc.save(str(out_path))
    print(f"Saved report to {out_path}")


if __name__ == "__main__":
    build_report()
