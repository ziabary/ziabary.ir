<script lang="ts">
  import { getLlmI18n } from '$lib/llm/i18n/context';
  import { createLlmResearch } from '$lib/llm/research';
  import { createLlmGuide } from '$lib/llm/guide';
  import { createLlmAdapters } from '$lib/llm/adapters';
  import { createLlmViews } from '$lib/llm/views';
  import { createLlmResearchViews } from '$lib/llm/research-views';
  import { localizeLlmRepository } from '$lib/llm/i18n/runtime';
  import { readScoreScope } from '$lib/llm/score-scope';
  import { llmWorkspaceHref, type LlmDestination } from '$lib/llm/navigation';
  import { workspaceCopy } from '$lib/llm/workspace-copy';
  import { page } from '$app/stores';
  import { browser } from '$app/environment';
  import { goto } from '$app/navigation';
  import { tick } from 'svelte';
  import LlmModelProfile from './LlmModelProfile.svelte';
  import LlmDataView from './LlmDataView.svelte';
  import LlmResearchView from './LlmResearchView.svelte';
  import LlmQualityComparison from './LlmQualityComparison.svelte';
  import LlmReferenceComparisons from './LlmReferenceComparisons.svelte';
  import LlmScoreSelector from './LlmScoreSelector.svelte';
  import LlmTaskStartingPoints from './LlmTaskStartingPoints.svelte';
  import GuideUpdates from './GuideUpdates.svelte';
  import LlmRelatedReading from './LlmRelatedReading.svelte';
  import LlmSearchSelect from './LlmSearchSelect.svelte';
  import { selectedDeploymentModel,deploymentModelUrl } from '$lib/llm/model-selection';
  export let destination: LlmDestination = 'models';
  const i18n=getLlmI18n(), {locale,t}=i18n, c=workspaceCopy(locale);
  const repository=createLlmResearch(i18n).enrichResearchRepository(localizeLlmRepository(createLlmGuide(i18n).llmRepository,i18n));
  const {buildLlmViewRows,adaptModelUseMatrix}=createLlmAdapters(i18n);
  const {llmViewConfigs,modelUseViewConfig}=createLlmViews(i18n);
  const {enrichExistingRows,enrichExistingConfig}=createLlmResearchViews(i18n);
  const baseRows=buildLlmViewRows(repository);
  $: params=browser?$page.url.searchParams:new URLSearchParams();
  $: allowedViews=destination==='models'?['model-catalog','model-suitability','specialized-models']:['software-products','deployment-compatibility'];
  $: view=allowedViews.includes(params.get('view')??'')?params.get('view')!:destination==='deployment'&&modelId?'deployment-compatibility':allowedViews[0];
  $: targetLanguage=['all','fa','en','es','ar','de','fr','zh'].includes(params.get('target-language')??'')?params.get('target-language')!:locale;
  $: rows=enrichExistingRows(repository,baseRows,targetLanguage,readScoreScope(params.get('score'),locale),$page.url);
  $: matrix=params.get('usage')==='matrix';
  $: config=enrichExistingConfig(view==='model-suitability'?modelUseViewConfig(matrix):llmViewConfigs.find(v=>v.id===view)!);
  $: quality=params.get('benchmark-view')!=='performance'&&!params.get('research-model');
  $: modelId=destination==='deployment'?selectedDeploymentModel(params):params.get('model')??'';
  $: profileModelId=params.has('panel')?modelId:'';
  $: panel=params.get('panel')??'overview';
  $: returnToGpu=/^\/(?:en\/|es\/)?guides\/llm\/gpu\/(?:[?#]|$)/.test(params.get('return-to-gpu')??'')?params.get('return-to-gpu'):null;
  $: deploymentGuides=repository.modelProfiles.find(p=>p.modelVersionId===modelId)?.runGuides.filter(g=>/Q[48]/.test(params.get('llm-quant')??'')?['llama.cpp','Ollama'].includes(g.engine):['Transformers','vLLM','SGLang'].includes(g.engine)).slice(0,3)??[];
  let copyStatus='';
  async function copySelection(){try{await navigator.clipboard.writeText(location.href);copyStatus=c('copied');}catch{copyStatus=c('copyError');}}
  let previousFocus: HTMLElement|null=null;
  function openModel(id:string,panel='overview') {
    previousFocus=document.activeElement instanceof HTMLElement?document.activeElement:null;
    if(destination==='deployment'){const url=deploymentModelUrl($page.url,id);url.searchParams.set('panel',panel);return goto(url,{noScroll:true,keepFocus:true});}
    return goto(llmWorkspaceHref($page.url,destination,{model:id,panel}),{noScroll:true,keepFocus:true});
  }
  async function closeModel(){const back=params.get('return-to-gpu');if(back&&/^\/(?:en\/|es\/)?guides\/llm\/gpu\/(?:[?#]|$)/.test(back)){await goto(back,{keepFocus:true});await tick();const id=decodeURIComponent(new URL(back,$page.url).hash.slice(1));document.getElementById(id)?.querySelector<HTMLButtonElement>('.row-action button')?.focus({preventScroll:true});return;}await goto(llmWorkspaceHref($page.url,destination,{model:destination==='deployment'?modelId:null,panel:null}),{noScroll:true,keepFocus:true});await tick();previousFocus?.focus({preventScroll:true});}
  function changePanel(panel:string){return goto(llmWorkspaceHref($page.url,destination,{panel}),{noScroll:true,keepFocus:true,replaceState:true});}
  function selectView(view:string){return goto(llmWorkspaceHref($page.url,destination,{view}),{noScroll:true,keepFocus:true});}
  function benchmarkView(value:string){return goto(llmWorkspaceHref($page.url,'benchmarks',{'benchmark-view':value,'research-model':null}),{noScroll:true,keepFocus:true});}
  function changeDeploymentModel(model:string){return goto(deploymentModelUrl($page.url,model),{noScroll:true,keepFocus:true});}
</script>
{#if returnToGpu}<p class="gpu-return"><a href={returnToGpu}>{c('openTool')}</a></p>{/if}
{#if destination==='deployment'}
  <div class="deployment-model-control">
    <LlmSearchSelect id="deployment-model" label={c('selectedModel')} value={modelId} options={repository.models.map(model=>({value:model.id,label:model.exactName}))} onChange={changeDeploymentModel}/>
    {#if modelId}<button class="clear-model" type="button" on:click={()=>changeDeploymentModel('')}>{c('clearModel')}</button>{/if}
  </div>
{/if}
{#if destination==='benchmarks'}
  <nav class="internal-tabs" aria-label={c('benchmarks')}><button type="button" class:active={quality} aria-pressed={quality} on:click={()=>benchmarkView('quality')}>{t('benchmarks.quality')}</button><button type="button" class:active={!quality} aria-pressed={!quality} on:click={()=>benchmarkView('performance')}>{t('benchmarks.performance')}</button></nav>
  <div class="benchmark-copy"><button type="button" on:click={copySelection}>{c('copy')}</button><span role="status">{copyStatus}</span></div>
  <section id="benchmarks">{#if quality}<LlmReferenceComparisons {targetLanguage} {repository} onOpenModel={openModel}/><LlmQualityComparison {targetLanguage} {repository} onOpenModel={openModel}/>{:else}<LlmResearchView {repository} id="benchmarks" anchorId="benchmark-performance" onOpenModel={openModel}/>{/if}</section>
{:else}
  <label class="view-picker">{c('selectView')}<select value={view} on:change={e=>selectView(e.currentTarget.value)}>{#each llmViewConfigs.filter(v=>allowedViews.includes(v.id)) as item}<option value={item.id}>{item.title}</option>{/each}</select></label>
  {#if destination==='deployment'&&modelId}<p class="selected-model">{c('selected')}: <bdi>{repository.models.find(m=>m.id===modelId)?.exactName??modelId}</bdi>{#if params.get('llm-quant')} · <bdi>{params.get('llm-quant')}</bdi>{/if} · <a href={llmWorkspaceHref($page.url,'gpu',{'gpu-mode':'model',panel:null})}>{c('openTool')}</a></p><div class="deployment-guides">{#each deploymentGuides as guide}<a href={guide.href} target="_blank" rel="noopener noreferrer">{c('deploymentLink')} · <bdi>{guide.engineLabel??guide.engine}</bdi></a>{/each}</div>{/if}
  {#if view==='deployment-compatibility'}<LlmResearchView {repository} id="deployment-compatibility" sharedModelSelection presetId={params.get('preset')??''} onOpenModel={openModel}/>
  {:else}
    {#if view==='model-suitability'}<div class="internal-tabs"><button type="button" class:active={!matrix} on:click={()=>goto(llmWorkspaceHref($page.url,'models',{usage:null}),{noScroll:true})}>{t('LlmGuidePage.1041')}</button><button type="button" class:active={matrix} on:click={()=>goto(llmWorkspaceHref($page.url,'models',{usage:'matrix'}),{noScroll:true})}>{t('LlmGuidePage.1042')}</button></div>{/if}
    {#key view}<LlmDataView {config} {repository} compactGpuSummary evidence={repository.evidence} rows={view==='model-suitability'&&matrix?adaptModelUseMatrix(repository):rows[view as keyof typeof rows]} presetId={params.get('preset')??''} onOpenModel={openModel}>
      {#snippet controlsContent()}<LlmScoreSelector results={repository.publishedEvaluations}/>{#if view==='model-suitability'}<LlmTaskStartingPoints {targetLanguage} {repository} onOpenModel={openModel}/>{/if}{/snippet}
    </LlmDataView>{/key}
  {/if}
{/if}
<LlmRelatedReading {locale} view={destination==='benchmarks'?'benchmarks':view}/>
{#if destination==='models'}{#each ['model-catalog','model-suitability','specialized-models'].filter(id=>id!==view) as id}<span {id} hidden></span>{/each}{/if}
{#if destination==='deployment'}<span id="serving-software" hidden></span>{#each ['software-products','deployment-compatibility'].filter(id=>id!==view) as id}<span {id} hidden></span>{/each}{/if}
{#if destination==='benchmarks'&&quality}<span id="benchmark-performance" hidden></span>{/if}
<LlmModelProfile {repository} modelId={profileModelId} {panel} onClose={closeModel} onPanel={changePanel}/>
<GuideUpdates guide="llm" {locale}/>
<style>
.benchmark-copy{display:flex;gap:10px;font-size:14px;justify-content:flex-end}.benchmark-copy button{font:inherit;border:0;color:var(--link-ink);background:transparent;cursor:pointer}
.gpu-return{font-size:15px}.gpu-return a{color:var(--link-ink);text-decoration:underline;text-underline-offset:4px}

.deployment-guides{display:flex;flex-wrap:wrap;gap:10px 20px;font-size:14px}.deployment-guides a{color:var(--link-ink);text-decoration:underline}
.deployment-model-control{display:flex;flex-wrap:wrap;gap:12px;align-items:end;margin:18px 0}.deployment-model-control :global(.search-select){flex:1 1 260px;max-width:540px}.clear-model{min-height:44px;font:inherit;font-size:14px;padding:8px 14px;border:1px solid var(--line);border-radius:7px;background:var(--paper);color:var(--link-ink);cursor:pointer}.clear-model:focus-visible{outline:2px solid var(--teal);outline-offset:3px}

.view-picker{display:flex;align-items:center;gap:12px;font-size:14px;margin:16px 0;flex-wrap:wrap}select{min-height:42px;max-width:100%;font:inherit;padding:8px 12px;color:var(--ink);background:var(--paper);border:1px solid var(--line);border-radius:7px}.internal-tabs{display:flex;flex-direction:row;inset:auto;padding:0;border:0;background:transparent;position:static;flex-wrap:wrap;gap:8px;margin:14px 0}.internal-tabs button{font:inherit;font-size:14px;padding:8px 14px;background:var(--paper);border:1px solid var(--line);color:var(--ink);border-radius:7px;cursor:pointer}.internal-tabs button.active{border-color:var(--teal);background:var(--soft);color:var(--link-ink)}.selected-model{font-size:14px}.selected-model a{color:var(--link-ink)}
</style>
