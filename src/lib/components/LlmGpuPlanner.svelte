<script lang="ts">
  import { browser } from '$app/environment';
  import { page } from '$app/stores';
  import { goto } from '$app/navigation';
  import type { LlmGuideRepository } from '$lib/llm/schema';
  import { catalogGpus, createCatalogGpuRecommendations } from '$lib/llm/gpu-recommendations';
  import { readGpuScenario, gpuScenarioUrl, type GpuScenario } from '$lib/llm/gpu-scenario';
  import { gpuScenarioCopy } from '$lib/llm/gpu-scenario-copy';
  import { getLlmI18n } from '$lib/llm/i18n/context';
  import LlmGpuScenarioControls from './LlmGpuScenarioControls.svelte';
  import LlmGpuPlan from './LlmGpuPlan.svelte';
  import LlmEvidence from './LlmEvidence.svelte';
  const i18n = getLlmI18n();
  const { locale, numberFormat, t } = i18n;
  const c = gpuScenarioCopy(locale);
  const advice = createCatalogGpuRecommendations(i18n);
  const numbers = new Intl.NumberFormat(numberFormat);
  const base = locale === 'fa' ? '' : `/${locale}`;
  export let repository: LlmGuideRepository;
  export let modelId: string;
  $: scenario = readGpuScenario(browser ? $page.url.searchParams : new URLSearchParams(), catalogGpus);
  $: model = repository.models.find(m => m.id === modelId);
  $: result = model ? advice.recommendations(repository, model, scenario) : undefined;
  $: selected = model ? advice.selectedGpu(repository, model, scenario) : undefined;
  $: status = model ? advice.basis(repository, model, result) : 'inventory';
  $: best = [...(selected?.executable ?? [])].sort((a,b) => (a.artifact.quantization === 'Q8_0' ? 0 : 1) - (b.artifact.quantization === 'Q8_0' ? 0 : 1) || a.bytes.required - b.bytes.required)[0];
  $: publisher = repository.modelProfiles.find(p => p.modelVersionId === modelId)?.gpuConfigurations ?? [];
  $: gpuHref = `${base}/guides/gpu-selection/?llm-return=${encodeURIComponent(browser ? $page.url.pathname + $page.url.search : $page.url.pathname)}#${scenario.gpu ? 'gpu-' + scenario.gpu : 'gpu-comparison-table'}`;
  $: serverHref = `${base}/guides/gpu-selection/?llm-return=${encodeURIComponent(browser ? $page.url.pathname + $page.url.search : $page.url.pathname)}&llm-gpu=${encodeURIComponent(scenario.gpu)}&llm-count=${scenario.count}#server-comparison-table`;
  function update(changes: Partial<GpuScenario>) { return goto(gpuScenarioUrl($page.url, changes), {noScroll:true,keepFocus:true}); }
</script>
<section class="gpu-planner" aria-label={c('scenario')}>
  <h3>{c('scenario')}</h3>
  <LlmGpuScenarioControls {scenario} onChange={update} />
  {#if scenario.gpu}
    <section class="selected-gpu" aria-label={c('card')} aria-live="polite">
      <h3>{c('card')}: <bdi>{catalogGpus.find(g => g.id === scenario.gpu)?.model}</bdi></h3>
      <div class="plans">{#each selected?.configurations ?? [] as plan}<LlmGpuPlan {plan} />{:else}<p>{c('unknown')}</p>{/each}</div>
      {#if selected?.publisher}<p>{c('publisher')}</p><a href={selected.publisher.href} target="_blank" rel="noopener noreferrer"><bdi>{selected.publisher.precision} · {selected.publisher.engine}</bdi></a>{/if}
    </section>
  {/if}
  {#if best && model}
    <aside class="next-step" data-server-next>
      <p>{c('nextIntro')} <bdi>{model.exactName} · {best.artifact.quantization} · {numbers.format(best.count)} × {best.gpu.model}</bdi>. {c('next')}</p>
      <div class="actions"><a href={serverHref}>{c('server')}</a><a href={gpuHref}>{c('compare')}</a></div>
      <p>{c('serverLimit')}</p>
    </aside>
  {/if}
  <div class="plans">
    {#if result?.minimum}<LlmGpuPlan plan={result.minimum} label={c('minimum')} onSelect={() => update({gpu:result!.minimum!.gpu.id,count:result!.minimum!.count})} />{/if}
    {#if result?.preferred}<LlmGpuPlan plan={result.preferred} label={c('preferred')} onSelect={() => update({gpu:result!.preferred!.gpu.id,count:result!.preferred!.count})} />{/if}
  </div>
  {#if !result?.minimum}<p>{t('gpuAdvice.reason.' + status)}</p>{/if}
  {#each publisher as configuration}
    <article class="publisher"><p>{c('publisher')}</p><strong><bdi>{numbers.format(configuration.count)} × {catalogGpus.find(g => g.id === configuration.gpuId)?.model} · {configuration.precision}</bdi></strong><p><bdi>{numbers.format(configuration.contextTokens)}</bdi> {c('context')} · <bdi>{numbers.format(configuration.activeSequences)}</bdi> {c('active')} · <bdi>{configuration.engine}</bdi></p><a href={configuration.href} target="_blank" rel="noopener noreferrer">{t('gpuAdvice.basis.publisher')}</a><LlmEvidence ids={configuration.evidenceIds} evidence={repository.evidence} /></article>
  {/each}
  <p>{c('margin')}</p><p>{c('capacityNote')}</p><p>{c('quality')} <a href={`${base}/articles/four-bit-model-quantization${locale === 'fa' ? '' : '-' + locale}/`}>{c('quantization')}</a></p>
  <LlmEvidence ids={[...new Set([...(result?.minimum?.evidenceIds ?? []), ...(result?.preferred?.evidenceIds ?? []), ...(selected?.configurations.flatMap(p=>p.evidenceIds) ?? [])])]} evidence={repository.evidence} />
</section>
<style>
.gpu-planner{font-size:14px;line-height:1.9;margin-bottom:24px}.plans{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.selected-gpu,.next-step,.publisher{padding:16px;border:1px solid var(--line);border-radius:9px;margin:16px 0}.next-step{background:var(--soft);border-inline-start:3px solid var(--teal)}h3{font-size:19px}.actions{display:flex;flex-wrap:wrap;gap:16px}a{color:var(--link-ink)}@media(max-width:650px){.plans{grid-template-columns:1fr}.selected-gpu,.next-step{padding:12px}}
</style>
