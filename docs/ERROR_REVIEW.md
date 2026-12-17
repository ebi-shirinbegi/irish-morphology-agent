# Qualitative Error Review (50 Stratified Dev Errors)

Source predictions: `runs/agent_qwen3_graph_full/predictions/agent_qwen3_8b_full_dev_full.json` (total dev errors: 564 / 2640).

| # | Prev | Form | Predicted | Gold | Category | Method | Diagnosis |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | `ach` | `preátaí` | `preátaí` | `preáta` | suffix_inflection | identity | unseen suffix or palatalization (preátaí -> preáta) |
| 2 | `an` | `phoill` | `poill` | `poll` | mutation_plus_inflection | prefix_rule | mutation solved or missed alongside suffix change (got poill, need poll) |
| 3 | `na` | `cruinne` | `cruinn` | `cruinne` | identity | suffix_rule | false positive rule r026_suff_e_empty fired on uninflected base form |
| 4 | `an` | `áir` | `áir` | `ár` | stem_or_irregular | identity | stem-internal vowel or suppletive alternation (áir -> ár) |
| 5 | `ón` | `bhaile` | `bail` | `baile` | prefix_lenition | prefix_and_suffix | missed lenition after 'ón' |
| 6 | `na` | `neilean` | `neilean` | `eilean` | prefix_eclipsis | identity | missed eclipsis after 'na' |
| 7 | `an` | `t-amhránaí` | `amhrán` | `amhránaí` | prefix_t_prothesis | prefix_and_suffix | missed t_prothesis after 'an' |
| 8 | `lena` | `hathréimiú` | `hathréimiú` | `athréimiú` | prefix_h_prothesis | identity | missed h_prothesis after 'lena' |
| 9 | `scoil` | `éisc` | `éisc` | `iasc` | prefix_other | identity | missed other after 'scoil' |
| 10 | `mar` | `amhranaí` | `amhranaí` | `amhránaí` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Case=Nom|Gender=Masc|Number=Sing|Typo=Yes) |
| 11 | `caithfidh` | `foirne` | `foirne` | `foireann` | suffix_inflection | identity | unseen suffix or palatalization (foirne -> foireann) |
| 12 | `na` | `huimhreacha` | `uimhreacha` | `uimhir` | mutation_plus_inflection | prefix_rule | mutation solved or missed alongside suffix change (got uimhreacha, need uimhir) |
| 13 | `an` | `réalta` | `réalt` | `réalta` | identity | suffix_rule | false positive rule r023_suff_a_empty fired on uninflected base form |
| 14 | `gceantar` | `poist` | `poist` | `post` | stem_or_irregular | identity | stem-internal vowel or suppletive alternation (poist -> post) |
| 15 | `sa` | `phuiteach` | `phuiteach` | `puiteach` | prefix_lenition | identity | missed lenition after 'sa' |
| 16 | `le` | `n-ithe` | `ith` | `ithe` | prefix_eclipsis | prefix_and_suffix | missed eclipsis after 'le' |
| 17 | `a` | `hinghean` | `hinghean` | `inghean` | prefix_h_prothesis | identity | missed h_prothesis after 'a' |
| 18 | `d'` | `áirleacan` | `áirleacan` | `airleacan` | prefix_other | identity | missed other after 'd'' |
| 19 | `'` | `díospoireacht` | `díospoireacht` | `díospóireacht` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Case=Nom|Gender=Fem|Number=Sing|Typo=Yes) |
| 20 | `na` | `francaigh` | `francaigh` | `francach` | suffix_inflection | identity | unseen suffix or palatalization (francaigh -> francach) |
| 21 | `na` | `gcimí` | `cimí` | `cime` | mutation_plus_inflection | prefix_rule | mutation solved or missed alongside suffix change (got cimí, need cime) |
| 22 | `do` | `bheith` | `beith` | `bheith` | identity | prefix_rule | false positive rule r009_pref_bh_b fired on uninflected base form |
| 23 | `mé` | `fir` | `fir` | `fear` | stem_or_irregular | identity | stem-internal vowel or suppletive alternation (fir -> fear) |
| 24 | `marfach` | `phrionsa` | `phrionsa` | `prionsa` | prefix_lenition | identity | missed lenition after 'marfach' |
| 25 | `deich` | `mbaile` | `bail` | `baile` | prefix_eclipsis | prefix_and_suffix | missed eclipsis after 'deich' |
| 26 | `an` | `taire` | `taire` | `aire` | prefix_other | identity | missed other after 'an' |
| 27 | `<BOS>` | `duaisdhráma` | `duaisdhráma` | `duaisdráma` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Case=Nom|Gender=Masc|Number=Sing|Typo=Yes) |
| 28 | `ar` | `loscáin` | `loscáin` | `loscán` | suffix_inflection | identity | unseen suffix or palatalization (loscáin -> loscán) |
| 29 | `ar` | `phortáin` | `phortáin` | `portán` | mutation_plus_inflection | identity | mutation solved or missed alongside suffix change (got phortáin, need portán) |
| 30 | `beirt` | `aire` | `air` | `aire` | identity | suffix_rule | false positive rule r026_suff_e_empty fired on uninflected base form |
| 31 | `na` | `coirp` | `coirp` | `corp` | stem_or_irregular | identity | stem-internal vowel or suppletive alternation (coirp -> corp) |
| 32 | `gan` | `chorraí` | `corr` | `corraí` | prefix_lenition | prefix_and_suffix | missed lenition after 'gan' |
| 33 | `i` | `bpáirtí` | `páirt` | `páirtí` | prefix_eclipsis | prefix_and_suffix | missed eclipsis after 'i' |
| 34 | `an` | `tathair` | `tathair` | `athair` | prefix_other | identity | missed other after 'an' |
| 35 | `na` | `tuilshoilse` | `tuilshoilse` | `tuilsolas` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Case=Nom|Definite=Def|Gender=Masc|Number=Plur|Typo=Yes) |
| 36 | `loscáin` | `lathaí` | `lathaí` | `lathach` | suffix_inflection | identity | unseen suffix or palatalization (lathaí -> lathach) |
| 37 | `ar` | `ghailléisc` | `gailléisc` | `gailliasc` | mutation_plus_inflection | prefix_rule | mutation solved or missed alongside suffix change (got gailléisc, need gailliasc) |
| 38 | `sa` | `scoil` | `scol` | `scoil` | identity | suffix_rule | false positive rule r029_suff_il_l fired on uninflected base form |
| 39 | `na` | `mara` | `mar` | `muir` | stem_or_irregular | suffix_rule | stem-internal vowel or suppletive alternation (mara -> muir) |
| 40 | `a` | `phionósú` | `phionósú` | `pionósú` | prefix_lenition | identity | missed lenition after 'a' |
| 41 | `an` | `náith` | `náith` | `áith` | prefix_eclipsis | identity | missed eclipsis after 'an' |
| 42 | `an` | `taire` | `taire` | `aire` | prefix_other | identity | missed other after 'an' |
| 43 | `,` | `co.` | `co.` | `contae` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Abbr=Yes|Definite=Def) |
| 44 | `na` | `mílte` | `mílte` | `míle` | suffix_inflection | identity | unseen suffix or palatalization (mílte -> míle) |
| 45 | `fáil` | `bháis` | `báis` | `bás` | mutation_plus_inflection | prefix_rule | mutation solved or missed alongside suffix change (got báis, need bás) |
| 46 | `óga` | `scoil` | `scol` | `scoil` | identity | suffix_rule | false positive rule r029_suff_il_l fired on uninflected base form |
| 47 | `an` | `lae` | `lae` | `lá` | stem_or_irregular | identity | stem-internal vowel or suppletive alternation (lae -> lá) |
| 48 | `bhreá` | `phint` | `phint` | `pint` | prefix_lenition | identity | missed lenition after 'bhreá' |
| 49 | `an` | `toireachtas` | `toireachtas` | `oireachtas` | prefix_other | identity | missed other after 'an' |
| 50 | `,` | `noiméad` | `noiméad` | `nóiméad` | typo_foreign_abbr | identity | dataset typo, foreign word, or abbreviation (Case=Nom|Definite=Def|Gender=Masc|Number=Sing|Typo=Yes) |
