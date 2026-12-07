# Irish noun pilot, 7 December 2026

Run `python3 demo.py examples/pilot/resource.json` from the repository root for offline lookup. Qwen2.5 7B proposed fh → f and then repeated the proposal. The validator accepted it after six corrections and zero regressions on the seed. See resource.json for evidence IDs and model.json for the installed model digest.

On all 2,640 development noun tokens, copying the lowercased form got 1,336 correct, seed lookup got 1,433, lookup with the Qwen rule got 1,474, and deterministic prefix mining with the same seed got 1,654. On a fixed 30-token subset, direct Qwen got 18 correct and the resource got 19. This small pilot examines feasibility. Final testing and GPT-5 comparison are pending.

The seed lookup and evidence IDs derive from UD Irish IDT r2.17 by Teresa Lynn and contributors. Those adapted data are distributed under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Forms and lemmas were lowercased and repeated forms were consolidated by frequency.
