# Workgrade Changing Instructions

[Source snapshot](https://github.com/WorkgradeAI/workgrade-benchmarks/tree/a043f1d3202472d819db4fb97a0385347d6bc823/studies/record-changes) · [Interactive examples](https://workgrade.org/research/) · [Independent checks](../../tests/benchmarks/test_workgrade_records.py)

## What a row measures

A model receives 15 fictional work orders in one message. In one example a shop needs 96 gaskets and has 57. The buyer must find the applicable approval, order four bags of ten and use the local source. Three bags would leave the crew nine short. A decision earns one only when all three fields match. In some cases the right action is to ask for approval.

Each item retains the exact batch prompt. The job ID in the grading rule selects the relevant order. There are five distinct prompts and 15 jobs per prompt, hence 75 items. The 15 grades from one call share the same full answer and are dependent. Counting trace rows as independent conversations would overstate sample size.

## Source reconciliation

- The signed December 2026 context study contains 30 configurations and seven call slots per configuration. The five distinct prompts represent a single record, history, reversal, a changed date and approval exceptions. Two more slots reuse the exact history text. Trials 1, 2 and 3 identify history, repeat2 and repeat3. Execution order rotated. Provider caching is unknown.
- Of 210 slots, 205 yielded answers. Five missing calls for `qwen3.8:27b-mlx` have no response or grade. Retries before a returned answer are transport history. Nine returned answers failed JSON parsing. They contribute 135 incorrect decisions. There are 2,786 exact matches among 3,075 graded decisions.
- Among 29 configurations with three completed history calls, five had more than one total score. Seven of 435 configuration and job pairs changed between correct and incorrect. These repeated outcomes on a small group of orders cannot estimate reliability on unrelated jobs.
- The tests verify the Ed25519 receipt against a pinned key, check prompt and output digests, regrade the three fields, and reconcile every saved response and trace with its source. The separate retrieval pilot, expansion files, multi-turn core tasks and hotel renovation are outside this submission. The receipt also names artifacts outside this scope. Only its context-study digest is checked here.

## Subject identity and release

The requested label, access date, effort, local or subscription route, reported identifier and weights where present distinguish configurations. All returned calls were recorded on 2026-12-12 UTC. An absent provider-reported identifier remains absent. A subscription label alone cannot establish an exact backend. Four labels already have registry matches. The Llama 3.1 8B label uses the registry's existing family entry, with the reported quantization retained as a feature. The other 25 new labels use the registry's `Unknown` convention and keep separate identities pending substantiated mappings.

Utlyze maintains Workgrade and develops ofONE, which is evaluated in separate retrieval experiments. This is a contributor submission from the benchmark's publisher. The snapshot contains public synthetic orders and model replies. The repository's [data license](https://github.com/WorkgradeAI/workgrade-benchmarks/blob/a043f1d3202472d819db4fb97a0385347d6bc823/LICENSE-DATASET) identifies the open development cases. No separate license for these study traces was identified. The metadata therefore records `unknown`. The public release designation follows the Measurement Data Bank's source policy and grants no additional rights. The submission contains a builder and checks. It does not include model credentials, private cases, raw dumps or generated tables.

## Reproduce

From a checkout named `measurement_db` with the repository requirements installed, run

```sh
python benchmarks/workgrade_records/build.py
python tests/test_benchmark_datasets.py workgrade_records
```
