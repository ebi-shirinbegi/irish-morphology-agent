# Qualitative Error Review (50 Stratified Dev Errors)

Source predictions: `runs/agent_qwen3_graph_full/predictions/agent_qwen3_8b_full_dev_full.json` (total dev errors: 568 / 2640; 4 repeated forms deduplicated during export).

Dictionary Check: 20 rows checked against Ó Dónaill's *Foclóir Gaeilge-Béarla* on teanglann.ie; `-` means not checked.

| # | Prev | Form | Predicted | Gold | Category | Method | Diagnosis | Dictionary Check |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `ach` | `preátaí` | `preátaí` | `preáta` | suffix_inflection | identity | unseen suffix or palatalization (preátaí -> preáta) | Gold is a variant: [preáta](https://www.teanglann.ie/en/fgb/pre%C3%A1ta) is listed as `= práta`; the standard headword is [práta](https://www.teanglann.ie/en/fgb/pr%C3%A1ta) (pl. `prátaí`). |
| 2 | `an` | `phoill` | `poill` | `poll` | mutation_plus_inflection | prefix_rule | mutation solved or missed alongside suffix change (got poill, need poll) | - |
| 3 | `na` | `cruinne` | `cruinn` | `cruinne` | identity | suffix_rule | false positive rule r026_suff_e_empty fired on uninflected base form | - |
| 4 | `an` | `áir` | `áir` | `ár` | stem_or_irregular | identity | stem-internal vowel or suppletive alternation (áir -> ár) | - |
| 5 | `ón` | `bhaile` | `bail` | `baile` | prefix_lenition | prefix_and_suffix | lenition removed correctly, then r026_suff_e_empty over-stripped the base form | Gold correct: [baile](https://www.teanglann.ie/en/fgb/baile), m. |
| 6 | `na` | `neilean` | `neilean` | `eilean` | prefix_eclipsis | identity | missed eclipsis after 'na' | Gold non-standard: `eilean` has no entry; the standard headword is [oileán](https://www.teanglann.ie/en/fgb/oile%C3%A1n). Source text has `nEilean`, so this is eclipsis. |
| 7 | `an` | `t-amhránaí` | `amhrán` | `amhránaí` | prefix_t_prothesis | prefix_and_suffix | t-prothesis removed correctly, then r030_suff_aí_empty over-stripped the base form | Gold correct: [amhránaí](https://www.teanglann.ie/en/fgb/amhr%C3%A1na%C3%AD), m., singer. The final `-aí` belongs to the base form. |
| 8 | `lena` | `hathréimiú` | `hathréimiú` | `athréimiú` | prefix_h_prothesis | identity | missed h_prothesis after 'lena' | - |
| 9 | `scoil` | `éisc` | `éisc` | `iasc` | prefix_other | identity | genitive vowel change, not a prefix change (éisc -> iasc) | Gold correct: [iasc](https://www.teanglann.ie/en/fgb/iasc), gs. `éisc`. A genitive vowel change, not a prefix change. |
| 10 | `mar` | `amhranaí` | `amhranaí` | `amhránaí` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Case=Nom\|Gender=Masc\|Number=Sing\|Typo=Yes) | Gold correct: [amhránaí](https://www.teanglann.ie/en/fgb/amhr%C3%A1na%C3%AD). `amhranaí` has no entry, so the form is a typo (missing fada). |
| 11 | `caithfidh` | `foirne` | `foirne` | `foireann` | suffix_inflection | identity | unseen suffix or palatalization (foirne -> foireann) | - |
| 12 | `na` | `huimhreacha` | `uimhreacha` | `uimhir` | mutation_plus_inflection | prefix_rule | mutation solved or missed alongside suffix change (got uimhreacha, need uimhir) | - |
| 13 | `an` | `réalta` | `réalt` | `réalta` | identity | suffix_rule | false positive rule r023_suff_a_empty fired on uninflected base form | - |
| 14 | `gceantar` | `poist` | `poist` | `post` | stem_or_irregular | identity | stem-internal vowel or suppletive alternation (poist -> post) | - |
| 15 | `sa` | `phuiteach` | `phuiteach` | `puiteach` | prefix_lenition | identity | missed lenition after 'sa' | - |
| 16 | `le` | `n-ithe` | `ith` | `ithe` | prefix_eclipsis | prefix_and_suffix | n-prothesis removed correctly, then r026_suff_e_empty over-stripped the base form | Gold correct: [ithe](https://www.teanglann.ie/en/fgb/ithe), m., verbal noun of `ith`. |
| 17 | `a` | `hinghean` | `hinghean` | `inghean` | prefix_h_prothesis | identity | missed h_prothesis after 'a' | Gold is a variant: [inghean](https://www.teanglann.ie/en/fgb/inghean) is listed as `= iníon`; the standard headword is [iníon](https://www.teanglann.ie/en/fgb/in%C3%ADon). |
| 18 | `d'` | `áirleacan` | `áirleacan` | `airleacan` | prefix_other | identity | missed other after 'd'' | Gold correct: [airleacan](https://www.teanglann.ie/en/fgb/airleacan), m. `áirleacan` has no entry; the initial `á` is a non-standard spelling in the source text. |
| 19 | `'` | `díospoireacht` | `díospoireacht` | `díospóireacht` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Case=Nom\|Gender=Fem\|Number=Sing\|Typo=Yes) | Gold correct: [díospóireacht](https://www.teanglann.ie/en/fgb/d%C3%ADosp%C3%B3ireacht), f. `díospoireacht` has no entry, so the form is a typo (missing fada). |
| 20 | `na` | `francaigh` | `francaigh` | `francach` | suffix_inflection | identity | unseen suffix or palatalization (francaigh -> francach) | - |
| 21 | `na` | `gcimí` | `cimí` | `cime` | mutation_plus_inflection | prefix_rule | mutation solved or missed alongside suffix change (got cimí, need cime) | Gold correct: [cime](https://www.teanglann.ie/en/fgb/cime), m., pl. `cimí`. |
| 22 | `do` | `bheith` | `beith` | `bheith` | identity | prefix_rule | false positive rule r009_pref_bh_b fired on uninflected base form | Annotation convention, not a typo: [bheith](https://www.teanglann.ie/en/fgb/bheith) is cross-referenced to the verb [bí](https://www.teanglann.ie/en/fgb/b%C3%AD). The treebank gives `bheith` as lemma for all 200 `NOUN` tokens of this form in train and dev. |
| 23 | `mé` | `fir` | `fir` | `fear` | stem_or_irregular | identity | stem-internal vowel or suppletive alternation (fir -> fear) | - |
| 24 | `marfach` | `phrionsa` | `phrionsa` | `prionsa` | prefix_lenition | identity | missed lenition after 'marfach' | - |
| 25 | `deich` | `mbaile` | `bail` | `baile` | prefix_eclipsis | prefix_and_suffix | eclipsis removed correctly, then r026_suff_e_empty over-stripped the base form | - |
| 26 | `an` | `taire` | `taire` | `aire` | prefix_other | identity | missed t-prothesis: source has `tAire`, lowercasing hides the prefix boundary | Gold correct: [aire](https://www.teanglann.ie/en/fgb/aire) (sense 3, m., minister). Source text has `tAire`, so this is t-prothesis; lowercasing hides the boundary. |
| 27 | `<BOS>` | `duaisdhráma` | `duaisdhráma` | `duaisdráma` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Case=Nom\|Gender=Masc\|Number=Sing\|Typo=Yes) | Gold plausible: the compound has no entry of its own, but [duais](https://www.teanglann.ie/en/fgb/duais) (prefix `duais-`) and [dráma](https://www.teanglann.ie/en/fgb/dr%C3%A1ma) do. |
| 28 | `ar` | `loscáin` | `loscáin` | `loscán` | suffix_inflection | identity | unseen suffix or palatalization (loscáin -> loscán) | - |
| 29 | `ar` | `phortáin` | `phortáin` | `portán` | mutation_plus_inflection | identity | mutation solved or missed alongside suffix change (got phortáin, need portán) | - |
| 30 | `beirt` | `aire` | `air` | `aire` | identity | suffix_rule | false positive rule r026_suff_e_empty fired on uninflected base form | - |
| 31 | `na` | `coirp` | `coirp` | `corp` | stem_or_irregular | identity | stem-internal vowel or suppletive alternation (coirp -> corp) | - |
| 32 | `gan` | `chorraí` | `corr` | `corraí` | prefix_lenition | prefix_and_suffix | lenition removed correctly, then r030_suff_aí_empty over-stripped the base form | - |
| 33 | `i` | `bpáirtí` | `páirt` | `páirtí` | prefix_eclipsis | prefix_and_suffix | eclipsis removed correctly, then r024_suff_í_empty over-stripped the base form | Gold correct: [páirtí](https://www.teanglann.ie/en/fgb/p%C3%A1irt%C3%AD), m., party. The final `-í` belongs to the base form. |
| 34 | `an` | `tathair` | `tathair` | `athair` | prefix_other | identity | missed t-prothesis: source has `tAthair`, lowercasing hides the prefix boundary | Gold correct: [athair](https://www.teanglann.ie/en/fgb/athair), m. Source text has `tAthair`, so this is t-prothesis; lowercasing hides the boundary. |
| 35 | `na` | `tuilshoilse` | `tuilshoilse` | `tuilsolas` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Case=Nom\|Definite=Def\|Gender=Masc\|Number=Plur\|Typo=Yes) | - |
| 36 | `loscáin` | `lathaí` | `lathaí` | `lathach` | suffix_inflection | identity | unseen suffix or palatalization (lathaí -> lathach) | Gold correct: [lathach](https://www.teanglann.ie/en/fgb/lathach), f., gs. `lathaí`. |
| 37 | `ar` | `ghailléisc` | `gailléisc` | `gailliasc` | mutation_plus_inflection | prefix_rule | mutation solved or missed alongside suffix change (got gailléisc, need gailliasc) | - |
| 38 | `sa` | `scoil` | `scol` | `scoil` | identity | suffix_rule | false positive rule r029_suff_il_l fired on uninflected base form | - |
| 39 | `na` | `mara` | `mar` | `muir` | stem_or_irregular | suffix_rule | stem-internal vowel or suppletive alternation (mara -> muir) | Gold correct: [muir](https://www.teanglann.ie/en/fgb/muir), f., gs. and pl. `mara`. |
| 40 | `a` | `phionósú` | `phionósú` | `pionósú` | prefix_lenition | identity | missed lenition after 'a' | - |
| 41 | `an` | `náith` | `náith` | `áith` | prefix_eclipsis | identity | missed eclipsis after 'an' | Gold correct: [áith](https://www.teanglann.ie/en/fgb/%C3%A1ith), f., kiln. Source text has `nÁith`, so this is eclipsis; lowercasing hides the boundary. |
| 42 | `an` | `taire` | `taire` | `aire` | prefix_other | identity | missed t-prothesis: source has `tAire`, lowercasing hides the prefix boundary | - |
| 43 | `,` | `co.` | `co.` | `contae` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Abbr=Yes\|Definite=Def) | - |
| 44 | `na` | `mílte` | `mílte` | `míle` | suffix_inflection | identity | unseen suffix or palatalization (mílte -> míle) | - |
| 45 | `fáil` | `bháis` | `báis` | `bás` | mutation_plus_inflection | prefix_rule | mutation solved or missed alongside suffix change (got báis, need bás) | - |
| 46 | `óga` | `scoil` | `scol` | `scoil` | identity | suffix_rule | false positive rule r029_suff_il_l fired on uninflected base form | - |
| 47 | `an` | `lae` | `lae` | `lá` | stem_or_irregular | identity | stem-internal vowel or suppletive alternation (lae -> lá) | - |
| 48 | `bhreá` | `phint` | `phint` | `pint` | prefix_lenition | identity | missed lenition after 'bhreá' | - |
| 49 | `an` | `toireachtas` | `toireachtas` | `oireachtas` | prefix_other | identity | missed t-prothesis: source has `tOireachtas`, lowercasing hides the prefix boundary | - |
| 50 | `,` | `noiméad` | `noiméad` | `nóiméad` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Case=Nom\|Definite=Def\|Gender=Masc\|Number=Sing\|Typo=Yes) | Gold correct: [nóiméad](https://www.teanglann.ie/en/fgb/n%C3%B3im%C3%A9ad), m. `noiméad` has no entry, so the form is a typo (missing fada). |
