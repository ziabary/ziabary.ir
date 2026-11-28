# GPU recommendations and table review — 28 November 2026

The local catalog contains 173 model identities, 66 GPU records and 60 server
records. The earlier November 18 and 24 edits are retained. No deployment was
performed. This review downloaded public metadata and source text, not weights.

## Recommendation behavior

Every model has an explicit advice status in Persian, English and Spanish:

| Basis | Models | Meaning |
| --- | ---: | --- |
| Text execution estimate | 56 | Reviewed weight bytes, FP16 KV, recorded recurrent state and 2 GiB reserve per device |
| Weight capacity only | 86 | GPU-resident weights plus reserve; KV, activations and media are not budgeted |
| Publisher configuration | 2 | Exact hardware and workload from a publisher recipe; minimum remains unmeasured |
| Unverified runtime or format | 9 | No generic GPU compatibility inferred |
| Missing pinned inventory | 5 | No invented weight size |
| Outside reviewed capacity | 5 | No suitable reviewed 1/2/4/8-device plan |
| Dependent adapter or drafter | 3 | Requires the base or target model |
| Commercial API service | 2 | Local GPU selection does not apply |
| Specialized route requiring validation | 5 | Existing deployment restrictions are retained |

The 144 concrete hardware suggestions include weight-capacity screens. They are
not 144 measured or fully budgeted deployments. All estimates use one active
request and 4,096 total input/output tokens. Native multimodal estimates cover
text input only and include the captured full weight inventory. Sliding-window
caches use a conservative full-attention bound; unknown MLA, Engram and recurrent
layouts do not receive that formula.

Sixty profiles carry cache geometry linked to their pinned configuration.
Qwen3.5 GatedDeltaNet states are budgeted separately from attention KV, using the
[Transformers 5.20.2 reference implementation](https://github.com/huggingface/transformers/blob/v5.20.2/src/transformers/models/qwen3_5/modeling_qwen3_5.py).
Multi-device plans replicate KV heads when the device count exceeds the KV-head
count; recurrent states are conservatively replicated per device. Sharding
support, interconnect, latency and throughput still require deployment testing.

The eligible CUDA set includes Hopper. Preferred plans prioritize fewer devices,
then precision and capacity, and require a current GPU with at least 20% or
2 GiB spare capacity. WePocket 4B also respects its publisher's 16 GB GPU-memory
recommendation. MLX packages cannot enter the CUDA weight-inventory pool.

The model profile's infrastructure tab shows the same GPU advice and evidence.
An advanced filter selects the advice basis. The initial model catalog renders
50 rows, with show-more and show-all controls. Search, facets, comparisons and
shared selections continue to use the complete catalog.

## Reviewed additions

- [Ollama 0.40.19](https://github.com/ollama/ollama/releases/tag/v0.40.19):
  Inkling history handling, Engram buffer compaction and a llama-server bump.
  Version 0.40.18 remains historical.
- llama.cpp development builds
  [b12823](https://github.com/ggml-org/llama.cpp/releases/tag/b12823),
  [b12819](https://github.com/ggml-org/llama.cpp/releases/tag/b12819),
  [b12818](https://github.com/ggml-org/llama.cpp/releases/tag/b12818),
  [b12815](https://github.com/ggml-org/llama.cpp/releases/tag/b12815) and
  [b12812](https://github.com/ggml-org/llama.cpp/releases/tag/b12812): scoped
  correctness and runtime changes. Stable 1.0.0 remains the default. Reviewed
  upstream vLLM 0.34.0 and SGLang 0.5.23 remain unchanged.
- [OmniEVIE-4B](https://huggingface.co/tencent/OmniEVIE-4B): a multimodal,
  multi-vector embedding model with a Sentence Transformers route, also present
  in the specialized-model table. Index capacity depends on vectors per document
  and compression; it is not calculated as one 2,048-dimensional vector per
  document. No independent Persian or hardware results were added.
- [WePocketModel 2B MLX](https://huggingface.co/tencent/WePocketModel1.0-2B-MLX)
  and [4B MLX](https://huggingface.co/tencent/WePocketModel1.0-4B-MLX): two native
  model identities, each with separate original and MLX inventories. The MLX
  source revision is not invented. The original custom CUDA runtime is distinct
  from the bundled Apple Silicon runtime.
- Seven previously missing native weight inventories are now pinned. Existing
  exact model revisions are retained; changed upstream revisions were not
  silently substituted. Gated or unavailable configs remain explicitly absent.

The 200 captures and their SHA-256 hashes are recorded in
`data/llm/sources/tables-2026-11-28/review.json`. The publisher scan covers 14
major upstream organizations, with new-repository screening since November 24.
This is a bounded review, not a claim to enumerate every public model release.
No unverified hardware announcement or forum benchmark was promoted to a GPU
specification or measured performance record. Historical benchmark records,
article relationships and article publication dates are preserved.

Reapply the data offline with:

```sh
python3 scripts/import-table-review-20261128.py
npm run prepare:llm
```

The importer is idempotent. New update announcements use fixed IDs and the
November 28 dataset-change date; earlier announcement IDs are retained.

## Validation

- `npm run check`: zero Svelte errors or warnings.
- `npm run verify:llm`: typed data, references, file manifests and all three
  locale catalogs validated.
- Initial LLM HTML is approximately 2.12 MB in Persian and 2.00 MB in English
  and Spanish; compressed output stays below 159 KB in every edition.
- `npm run build`: static output, sitemap, JSON-LD, short links and immutable
  static sources validated; no deploy command is part of this review.
- `node --test --test-concurrency=2 tests/*.test.mjs`: 436 passed, zero failed.
  Regression coverage includes KV-head replication, recurrent-state
  budgets, full-weight MoE sizing, package isolation, publisher workloads,
  complete localized advice status, source hashes and multi-vector index scope.
- Browser review covers all three languages: 50/100/173-row expansion, search
  for initially unrendered models, the 56-model execution-estimate filter,
  profile advice, multi-vector wording, desktop, and 390px light/dark layouts.
  No runtime exceptions or page-level horizontal overflow were observed.

Screenshots and browser logs are local review artifacts under
`/tmp/ziabary-gpu-browser-review/`, outside Git. Physical GPU execution and
performance, price and quality comparisons were not performed.
