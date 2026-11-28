<script lang="ts">
  import { catalogGpus } from '$lib/llm/gpu-recommendations';
  import { parseScenarioInteger, type GpuScenario } from '$lib/llm/gpu-scenario';
  import { gpuScenarioCopy } from '$lib/llm/gpu-scenario-copy';
  import { getLlmI18n } from '$lib/llm/i18n/context';
  const { locale, numberFormat } = getLlmI18n();
  const c = gpuScenarioCopy(locale);
  const numbers = new Intl.NumberFormat(numberFormat);
  export let scenario: GpuScenario;
  export let onChange: (changes: Partial<GpuScenario>) => void;
  export let showGpu = true;
  function edit(event: Event, field: 'context' | 'active', maximum: number) {
    const input = event.currentTarget as HTMLInputElement;
    const value = parseScenarioInteger(input.value, maximum);
    input.setCustomValidity(value === undefined ? `${numbers.format(1)}–${numbers.format(maximum)}` : '');
    if (value !== undefined) onChange({[field]:value}); else input.reportValidity();
  }
</script>
<div class="gpu-scenario-controls">
  {#if showGpu}<label>{c('card')}<select data-gpu-control="gpu" value={scenario.gpu} on:change={e => onChange({gpu:e.currentTarget.value})}><option value="">{c('noCard')}</option>{#each [...catalogGpus].sort((a,b) => a.memoryGB-b.memoryGB || a.model.localeCompare(b.model)) as gpu}<option value={gpu.id}>{gpu.model} · {numbers.format(gpu.memoryGB)} GiB</option>{/each}</select></label>{/if}
  <label>{c('count')}<select data-gpu-control="count" value={scenario.count} on:change={e => onChange({count:Number(e.currentTarget.value)})}>{#each [1,2,4,8] as n}<option value={n}>{numbers.format(n)}</option>{/each}</select></label>
  <label>{c('context')}<input data-gpu-control="context" type="text" inputmode="numeric" dir="auto" value={numbers.format(scenario.context)} on:input={e => e.currentTarget.setCustomValidity('')} on:change={e => edit(e,'context',2097152)} /></label>
  <label>{c('active')}<input data-gpu-control="active" type="text" inputmode="numeric" dir="auto" value={numbers.format(scenario.active)} on:input={e => e.currentTarget.setCustomValidity('')} on:change={e => edit(e,'active',128)} /></label>
</div>
{#if showGpu}<p class="support-note">{c('supported')}</p>{/if}
<style>
.support-note{font-size:14px;line-height:1.8;color:var(--muted)}.gpu-scenario-controls{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:16px 0}.gpu-scenario-controls label{display:flex;flex-direction:column;gap:7px;min-width:0;font-size:14px}select,input{box-sizing:border-box;width:100%;min-width:0;min-height:42px;font:inherit;color:var(--ink);background:var(--paper);border:1px solid var(--line);border-radius:7px;padding:8px}select{direction:ltr}input:focus-visible,select:focus-visible{outline:2px solid var(--teal);outline-offset:2px}@media(max-width:550px){.gpu-scenario-controls{grid-template-columns:1fr}}
</style>
