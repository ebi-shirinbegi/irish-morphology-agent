# Related Work

Three recent papers use LLMs with explicit linguistic knowledge for low-resource languages. They solve different tasks from ours, so their scores are not comparable with our lemmatization accuracy. The table compares design choices.

| | GlossMATE [1] | HYGRAM [2] | Code-Augmented Grammar Books [3] | **Ours** |
| --- | --- | --- | --- | --- |
| **Task** | Translate the gloss line of interlinear glossed text into English | Generate grammar lessons for teachers | Translate using grammar-book rules | Lemmatize Irish nouns |
| **Languages** | 5 SIGMORPHON 2023 languages, plus Kanyen'kéha, Michif and Oneida | Iaai, Mwotlap, Nafsan, Ngen, Tahitian, Uruangnirin | Zhuang, with Kalamang as a second test | Irish (UD Irish IDT), simulated low-resource |
| **Linguistic input** | Glosses, gloss-tag explanations, similar examples | Typological databases (WALS, Grambank), sentence pairs, reference documents | Existing grammar rules (109 for Zhuang) | 50 labelled sentences (367 nouns) and 3,949 raw sentences; no grammar book |
| **Role of the LLM** | Translator, critic and judge | Augments and retrieves evidence, then writes the lesson; Bayesian inference estimates grammatical parameters | Converts rules to code, retrieves the relevant rule, applies it | Accepts, revises or rejects candidate rules mined from the data |
| **Checking** | LLM critic and judge, with linguist critiques for three languages | Expert ratings of the finished lessons | Translation scores against references | Each rule is tested on the seed data and raw corpus before it is saved |
| **Output** | One translation per item | Prose lessons | Translations; rules are pseudo-code for the LLM to read | 31 executable rules plus a seed lexicon, in JSON |
| **LLM needed at test time** | Yes | Yes, to generate each lesson | Yes | No |
| **Evaluation** | BLEU, chrF, embedding similarity | One expert per language, 1-9 scales | Retrieval recall, BLEU, chrF++ | Accuracy on 2,603 held-out nouns (82.6%) |

## How our system differs

1. **We induce rules instead of starting from them.** Paper [3] starts from rules in a grammar book. Our candidates come from errors on the labelled seed and patterns in raw text. HYGRAM [2] also induces grammatical knowledge, but as typological parameters that feed a lesson, not as word-level rules.
2. **Our rules are executed, not read.** In [3], code is a clearer format for the LLM to reason over. Ours are applied by a deterministic program, so each prediction can be traced to a rule ID.
3. **Our checks use data, not another LLM.** GlossMATE [1] refines each output through an LLM critic and judge. We check each rule once, against seed examples and corpus attestation, and then reuse it.
4. **The LLM is used only while building the resource.** After that, lemmatization runs offline with no model calls.

## Limits of the comparison

- Our scope is narrower: one language, one part of speech and one task. The other papers cover between two and eight languages.
- Irish is not a truly undocumented language, and `qwen3:8b` may already know some Irish. We only simulate scarcity by limiting the data.
- Raw-corpus evidence is the component our ablations support most clearly: accuracy falls from 82.6% to 72.8% without it. Removing linguistic validation (82.5%) or persistence (82.8%) barely changes test accuracy, so we present those two as aids to traceability, not as sources of accuracy.
- Affix rules handle stem changes poorly (2.7% on irregular stems), and direct `gpt-5.4` is still more accurate on the shared 219-noun slice (94.1% against 84.5%).

## References

1. Changbing Yang, Patrick Littell, Gabriel Bernier-Colborne, Yanfei Lu and Mengzhe Geng. 2026. [GlossMATE: Multi-Agent Translator Explanations for Glosses](https://aclanthology.org/2026.lrec-1.709/). LREC 2026, pages 9018-9029.
2. Sebastien Christian. 2026. [Creating Grammar Teaching Material for Endangered Languages with Hybrid Grammar Induction](https://aclanthology.org/2026.findings-acl.1327/). Findings of ACL 2026, pages 26628-26643.
3. Chen Zhang, Jiuheng Lin, Xiao Liu, Zekai Zhang and Yansong Feng. 2025. [Read it in Two Steps: Translating Extremely Low-Resource Languages with Code-Augmented Grammar Books](https://aclanthology.org/2025.acl-long.202/). ACL 2025.
