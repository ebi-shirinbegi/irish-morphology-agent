# Final Held-Out Test Evaluation Summary

## Full Test Split (n = 2603 nouns)

| System | Split | Token Acc (95% CI) | Dedup Acc | Lemma Macro | Unseen Forms | Unseen Lemmas |
| --- | --- | --- | --- | --- | --- | --- |
| identity | test_full | **51.4%** (1339/2603) [48.8, 54.1] | 51.4% | 51.6% | 49.5% (1071/2163) | 53.0% (973/1836) |
| seed_lookup | test_full | **57.7%** (1501/2603) [55.5, 59.9] | 57.6% | 53.4% | 49.5% (1071/2163) | 53.0% (973/1836) |
| naive_prefix_miner | test_full | **69.5%** (1808/2603) [67.1, 71.9] | 69.4% | 65.2% | 63.7% (1378/2163) | 65.6% (1204/1836) |
| conditioned_prefix_miner | test_full | **73.1%** (1903/2603) [70.7, 75.6] | 73.1% | 70.1% | 68.1% (1473/2163) | 70.1% (1287/1836) |
| conditioned_corpus_miner | test_full | **79.7%** (2075/2603) [77.8, 81.6] | 79.7% | 76.9% | 76.0% (1645/2163) | 77.6% (1425/1836) |
| agent_qwen3_8b_full | test_full | **82.6%** (2150/2603) [80.7, 84.4] | 82.6% | 80.0% | 79.5% (1720/2163) | 80.2% (1473/1836) |
| agent_qwen3_8b_no_corpus | test_full | **72.8%** (1895/2603) [70.5, 75.1] | 72.8% | 69.5% | 67.7% (1465/2163) | 69.7% (1279/1836) |
| agent_qwen3_8b_no_validation | test_full | **82.5%** (2147/2603) [80.6, 84.3] | 82.5% | 79.9% | 79.4% (1717/2163) | 80.1% (1470/1836) |
| agent_qwen3_8b_no_persistence | test_full | **82.8%** (2156/2603) [81.0, 84.6] | 82.8% | 80.4% | 79.8% (1726/2163) | 80.6% (1479/1836) |

## Common Test Slice (n = 219 nouns)

| System | Split | Token Acc (95% CI) | Dedup Acc | Lemma Macro | Unseen Forms | Unseen Lemmas |
| --- | --- | --- | --- | --- | --- | --- |
| identity | test_common_slice | **51.6%** (113/219) [44.2, 58.5] | 51.6% | 53.3% | 48.6% (87/179) | 51.5% (84/163) |
| seed_lookup | test_common_slice | **58.0%** (127/219) [52.0, 64.0] | 58.0% | 57.7% | 48.6% (87/179) | 51.5% (84/163) |
| naive_prefix_miner | test_common_slice | **70.3%** (154/219) [64.1, 76.3] | 70.3% | 68.4% | 63.7% (114/179) | 66.3% (108/163) |
| conditioned_prefix_miner | test_common_slice | **74.4%** (163/219) [68.5, 79.9] | 74.4% | 74.0% | 68.7% (123/179) | 71.2% (116/163) |
| conditioned_corpus_miner | test_common_slice | **82.2%** (180/219) [75.9, 87.5] | 82.2% | 82.1% | 78.2% (140/179) | 81.0% (132/163) |
| agent_qwen3_8b_full | test_common_slice | **84.5%** (185/219) [79.8, 88.9] | 84.5% | 84.2% | 81.0% (145/179) | 82.2% (134/163) |
| agent_qwen3_8b_no_corpus | test_common_slice | **73.5%** (161/219) [67.0, 79.2] | 73.5% | 72.9% | 67.6% (121/179) | 69.9% (114/163) |
| agent_qwen3_8b_no_validation | test_common_slice | **84.5%** (185/219) [79.8, 88.9] | 84.5% | 84.2% | 81.0% (145/179) | 82.2% (134/163) |
| agent_qwen3_8b_no_persistence | test_common_slice | **85.4%** (187/219) [80.5, 89.8] | 85.4% | 85.4% | 82.1% (147/179) | 83.4% (136/163) |
| direct_qwen3_8b_zero_shot | test_common_slice | **60.7%** (133/219) [51.8, 67.9] | 60.7% | 60.7% | 58.1% (104/179) | 59.5% (97/163) |
| direct_gpt-5.4_zero_shot | test_common_slice | **94.1%** (206/219) [91.3, 97.1] | 94.1% | 93.2% | 93.3% (167/179) | 93.2% (152/163) |
