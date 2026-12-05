<script lang="ts">
  import { gpuRecords } from '$lib/gpu-data';
  import { gpuScenarioCopy } from '$lib/llm/gpu-scenario-copy';
  import { browser } from '$app/environment';
  import { page } from '$app/stores';
  export let locale = 'fa';
  // Only an internal LLM guide path can be used as a return destination.
  $: params = browser ? $page.url.searchParams : new URLSearchParams();
  $: candidate = params.get('llm-return') ?? '';
  $: safe = /^\/(?:en\/|es\/)?guides\/llm\/(?:models\/|gpu\/|deployment\/|benchmarks\/|notes\/)?(?:\?[^#]*)?(?:#[^]*)?$/.test(candidate) && candidate.length <= 16000 ? candidate : '';
  $: c = gpuScenarioCopy(locale);
  $: selected = gpuRecords.find(g => g.id === params.get('llm-gpu'));
  $: count = [1,2,4,8].includes(Number(params.get('llm-count'))) ? Number(params.get('llm-count')) : 1;
  $: numbers = new Intl.NumberFormat(locale === 'fa' ? 'fa-IR' : locale);
  $: label = locale === 'fa' ? 'بازگشت به مدل، کارت و سناریوی انتخابی' : locale === 'es' ? 'Volver al modelo, GPU y carga elegidos' : 'Return to your selected model, GPU and workload';
</script>
{#if safe}<p class="llm-return"><a href={safe}>{label}</a>{#if selected}<br /><bdi>{numbers.format(count)} × {selected.model}</bdi><br />{c('serverLimit')}{/if}</p>{/if}
<style>.llm-return{padding:14px;border-inline-start:3px solid var(--teal);background:var(--soft);font-size:14px}.llm-return a{color:var(--link-ink)}</style>
