# LLM workload and GPU selection — local review, 28 November 2026

Implemented in the existing static SvelteKit guide. These changes have **not been
deployed**. The previous public version is unchanged. The local preview serves
`build/` at <http://127.0.0.1:5191/>.

## Behavior

- Catalog minimum/preferred columns retain the reference workload: one active
  request and 4,096 total input/output tokens. Both column headers name that basis.
- The model infrastructure panel starts at the same workload. Shared URL state
  drives the workload controls, all GPU recommendations, selected-card results,
  quantization alternatives and server handoff.
- Internal component budgets use bytes. GiB is used for display. Runtime reserve
  is included once per device; headroom is capacity minus the complete budget.
  The existing preferred-card policy defines comfortable headroom as at least
  2 GiB or 20% of per-device capacity, whichever is greater.
- The existing nominal-capacity-as-GiB planning convention is made explicit.
  Deployment still needs runtime-reported free memory.
- A prominent inline catalog action reveals the GPU selector. Reverse matching
  evaluates actual model files and execution routes for the selected device,
  count, context and active requests. Model rows remain unique and enumerate
  fitting and nonfitting quantizations.
- Weight-only screens remain labelled and are excluded from execution matches.
  Publisher configurations match only their exact recorded GPU, device count,
  context and active-sequence workload. They do not supply fabricated minima or
  measured headroom.
- Multi-device estimates require a reviewed execution route and compatible cache
  partitioning. The llama.cpp K2 tensor-parallel restriction is preserved. Native
  multi-device plans require an explicit vLLM/SGLang route rather than inferring
  multi-GPU support from a generic Transformers guide. Interconnect and engine
  validation remain explicit conditions.
- Server guidance appears only after a card/configuration is selected and an
  execution estimate fits. It disappears when the scenario no longer fits. The
  exact card and count transfer to server filters only when a recorded, exact
  PCIe card profile exists. RTX 3060 and SXM modules do not acquire invented
  PCIe profiles. Return links retain model, panel, hardware, scenario and table
  filters. Existing manufacturer/BOM compatibility distinctions remain in force.
- The two existing GPU feature announcements retain their IDs and now open
  `panel=infrastructure`. Existing links without panel/scenario parameters work.
- Controls accept and display Persian digits, accept Arabic and Latin input,
  and preserve isolated Latin GPU, precision and unit identifiers. All new UI
  copy is available in Persian, English and Spanish.

## Numerical acceptance

Qwen3-8B; actual GGUF inventories, FP16 KV, one GPU and 2 GiB runtime reserve.
The full weight inventory is loaded once, regardless of active request count.

| Context tokens | Active requests | Q4_K_M required GiB | Q8_0 required GiB |
| ---: | ---: | ---: | ---: |
| 4,096 | 1 | 7.2450 | 10.6739 |
| 8,192 | 1 | 7.8075 | 11.2364 |
| 32,768 | 1 | 11.1825 | 14.6114 |
| 32,768 | 4 | 24.6825 | 28.1114 |

RTX 3060 12GB at 4,096/1: Q8 leaves 1.3261 GiB (display 1.33), limited
headroom. At 32,768/1 only Q4 fits, with limited headroom; Q8 is explicitly
insufficient. At 32,768/4 neither fits and the server-next-step prompt disappears.
An 8 GiB RTX 3070 is not the minimum for the 32,768-token workload.

Tests also cover BGE-M3 weight-only exclusion, full Qwen3-30B-A3B MoE weight files,
exact Hy4-flash publisher scope, incompatible native cache partitioning, invalid
URL/input values, explicit device counts and exact server-profile mapping.

## Verification

- `npm run check`: zero errors and zero warnings.
- A final additional `svelte-check` after localized numeric-input changes: zero
  errors and zero warnings.
- `npm run build`: static output, 671 sitemap URLs, 306 JSON-LD blocks and 368
  short-link destinations validated; 1,679 tracked static source entries unchanged.
- Full regression suite: **442 tests passed, zero failures**. The final targeted
  GPU/research/announcement/server checks also passed.
- Chromium checks on the static build: desktop 1440px, mobile 390px, light/dark,
  native Enter-key activation, selector focus, catalog matching, Q8/Q4 transitions,
  server-prompt removal, clipboard copy, browser back/forward and server round trip.
- A fresh browser tab restores model, infrastructure panel, GPU, two-device count,
  32,768-token context and four requests. An empty result retains the filter and
  exposes workload-reduction actions. Exact RTX 4090/two-card selection reaches
  server filters. EN/ES planners have localized text and valid quantization links.
- Both browser runs reported zero runtime exceptions. No page/dialog horizontal
  overflow was observed at 390px. Screenshots and reports are local-only under
  `/tmp/ziabary-gpu-scenario-review/`; browser harnesses/logs have the same prefix.

Existing nonblocking build warnings about the community API export and large
chunks remain outside this change.

## Review URLs

- Default model infrastructure panel:
  <http://127.0.0.1:5191/guides/llm/?view=model-catalog&model=model%3Aqwen-qwen3-8b&panel=infrastructure>
- Qwen3-8B on RTX 3060 at 32,768 tokens:
  <http://127.0.0.1:5191/guides/llm/?view=model-catalog&model=model%3Aqwen-qwen3-8b&panel=infrastructure&llm-gpu=nvidia-rtx3060&llm-context=32768>
- RTX 3060 12GB reverse catalog filter, reference workload:
  <http://127.0.0.1:5191/guides/llm/?view=model-catalog&llm-gpu=nvidia-rtx3060#model-catalog>

Shared URL parameters are `model`, `panel`, `llm-gpu`, `llm-count`, `llm-context`
and `llm-active`, alongside existing serialized catalog filters. Default-valued
scenario parameters may be omitted. Back/forward navigation restores URL state.

## Data limits

The picker covers reviewed NVIDIA/CUDA cards, not every accelerator in the GPU
encyclopedia. Weight fit alone does not establish runtime viability. Multimodal
media buffers, unreviewed cache/context extensions, latency, throughput and
Persian/translation/JSON quality are not inferred. Publisher recipes are not
interpolated to other hardware or workloads. Server chassis, slot, power,
cooling and manufacturer validation cannot be inferred from VRAM capacity;
unrecorded card variants receive guidance rather than a compatibility label.

## Changed files

| File | Purpose |
| --- | --- |
| `src/lib/llm/gpu-recommendations.ts` | Scenario-aware byte budgets, per-card outcomes and evidence-scoped reverse matching |
| `src/lib/llm/gpu-scenario.ts` | Validated shared URL state, localized integer input and exact server-profile mapping |
| `src/lib/llm/gpu-scenario-copy.ts` | FA/EN/ES UI copy |
| `src/lib/llm/memory-planning.ts` | Byte-based KV calculation with existing GiB API retained |
| `src/lib/llm/research.ts` | Byte-based full memory arithmetic |
| `src/lib/components/LlmGpuScenarioControls.svelte` | Reusable GPU/count/context/request controls |
| `src/lib/components/LlmGpuPlan.svelte` | Per-device status, memory decomposition and precision explanation |
| `src/lib/components/LlmGpuPlanner.svelte` | Model workload, recommendations, current GPU and conditional server guidance |
| `src/lib/components/LlmDataView.svelte` | Inline discovery, actual GPU filtering, version results and fixed-reference column labels |
| `src/lib/components/LlmGuidePage.svelte` | Supply the real repository to catalog matching |
| `src/lib/components/LlmModelProfile.svelte` | Use the shared planner in the existing infrastructure panel |
| `src/lib/components/LlmModelResearch.svelte` | Remove the disconnected 8,192-token calculator; retain research sources/routes |
| `src/lib/components/LlmHardwareReturn.svelte` | Validated internal return link and selected hardware context |
| `src/lib/components/GpuComparison.svelte` | Return path from GPU comparison |
| `src/lib/components/ServerComparison.svelte` | Exact linked card/count filters and return path |
| `src/lib/guide-updates.mjs` | Optional infrastructure-panel link for model announcements |
| `content/guides/updates.json` | Point existing GPU feature announcements at the memory panel |
| `tests/llm-gpu-scenario.test.mjs` | Numerical, matching, evidence, URL and localized-input regressions |
| `tests/guide-updates.test.mjs` | Feature-announcement deep-link regression |
| `docs/content-reviews/llm-gpu-scenarios-2026-11-28.md` | This local review record |
