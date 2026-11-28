<script lang="ts">
  import type { CatalogGpuPlan } from '$lib/llm/gpu-recommendations';
  import { gpuScenarioCopy } from '$lib/llm/gpu-scenario-copy';
  import { getLlmI18n } from '$lib/llm/i18n/context';
  const { locale, numberFormat, t } = getLlmI18n();
  const c = gpuScenarioCopy(locale);
  const numbers = new Intl.NumberFormat(numberFormat, {maximumFractionDigits:2});
  export let plan: CatalogGpuPlan;
  export let label = '';
  export let onSelect: (() => void) | undefined = undefined;
</script>
<article class="gpu-plan" class:insufficient={plan.status === 'insufficient'} data-quantization={plan.artifact.quantization} data-status={plan.basis === 'weight-capacity' ? 'unknown' : plan.status}>
  {#if label}<h4>{label}</h4>{/if}
  <strong><bdi>{numbers.format(plan.count)} × {plan.gpu.model} · {plan.artifact.quantization}</bdi></strong>
  <p class="status">{plan.basis === 'weight-capacity' ? c('weightOnly') : c(plan.status)}</p>
  <p>{c('capacity')}: <bdi>{numbers.format(plan.gpu.memoryGB)} GiB</bdi> · <bdi>{plan.engine}</bdi></p>
  {#if plan.basis === 'memory-estimate'}
    <p>{c('estimate')} · {c('required')}: <bdi>{numbers.format(plan.bytes.required / 2 ** 30)} GiB</bdi> · {c('remaining')}: <bdi>{numbers.format(plan.bytes.remaining / 2 ** 30)} GiB</bdi></p>
  {/if}
  <dl>{#each [{label:'weights',value:plan.bytes.weights},{label:'kv',value:plan.bytes.kv},{label:'recurrent',value:plan.bytes.recurrent},{label:'reserve',value:plan.bytes.reserve}] as part}<div><dt>{c(part.label as 'weights' | 'kv' | 'recurrent' | 'reserve')}</dt><dd><bdi>{numbers.format(part.value / 2 ** 30)} GiB</bdi></dd></div>{/each}</dl>
  {#if plan.artifact.quantization === 'Q4_K_M'}<p>{c('q4')}</p>{:else if plan.artifact.quantization === 'Q8_0' && plan.status === 'comfortable'}<p>{c('q8')}</p>{:else if plan.artifact.quantization === 'Q8_0' && plan.status === 'tight'}<p>{c('q8tight')}</p>{/if}
  {#if plan.textOnly}<p>{t('gpuAdvice.textOnly')}</p>{/if}
  {#if plan.count > 1}<p>{c('partition')}</p>{/if}
  <a href={plan.href} target="_blank" rel="noopener noreferrer"><bdi>{plan.artifact.quantization}</bdi> · {c('weights')}</a>
  {#if onSelect && plan.basis === 'memory-estimate' && plan.status !== 'insufficient'}<button type="button" on:click={onSelect}>{c('use')}</button>{/if}
</article>
<style>
.gpu-plan{padding:16px;border:1px solid var(--line);border-radius:9px;background:var(--soft);min-width:0;font-size:14px;line-height:1.9;overflow-wrap:anywhere}.gpu-plan h4{margin:0 0 8px;font-size:16px}.gpu-plan p{margin:8px 0}.status{font-weight:700;color:var(--link-ink)}.insufficient .status{color:var(--ink)}dl{margin:12px 0}dl>div{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px}dd{margin:0}dt{color:var(--muted)}a{color:var(--link-ink)}button{display:block;margin-top:12px;font:inherit;border:1px solid var(--line);border-radius:7px;padding:8px 12px;color:var(--link-ink);background:var(--paper);cursor:pointer}button:focus-visible,a:focus-visible{outline:2px solid var(--teal);outline-offset:3px}
</style>
