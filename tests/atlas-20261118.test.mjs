import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {loadLlmModules} from './helpers/llm-modules.mjs';

const read=path=>JSON.parse(readFileSync(path,'utf8'));
const canonical=read('data/llm/v0.3.0/repository.json');
const modules=await loadLlmModules();
const ids=['model:meituan-longcat-2-5','model:nvidia-nemotron-3-5-transcribe-30b-a4b','model:qvac-botpsy-0-8b'];
const releases=['vllm-v0-34-0','ollama-v0-40-16','llama-cpp-v0-8-0','llama-cpp-v1-0-0','llama-cpp-b12307','llama-cpp-b12259'];
const answers={task:'writing',writingTask:'summary',sourceLanguage:'en',outputLanguage:'en',format:'text',policy:'internal',deployment:'self',hardware:'gpu',vram:'192',ram:'256',upgrade:'existing',inputTokens:'512',outputTokens:'128',concurrency:'1',loadDefinition:'active'};
function edition(locale){
 const i=modules['i18n/runtime'].createLlmI18n(locale,read(`data/llm/locales/messages.${locale}.json`),modules['i18n/runtime'].resolveRecordTranslations(read(`data/llm/locales/records.${locale}.json`)));
 const repo=modules.research.createLlmResearch(i).enrichResearchRepository(modules['i18n/runtime'].localizeLlmRepository(canonical,i));
 const rows=modules['research-views'].createLlmResearchViews(i).enrichExistingRows(repo,modules.adapters.createLlmAdapters(i).buildLlmViewRows(repo),'all');
 return {repo,rows};
}

test('current stable releases and historical fixes remain distinct',()=>{
 for(const [product,version] of [['vllm','v0.34.0'],['ollama','v0.40.19'],['llama-cpp','v1.0.0']]){
  const latest=canonical.softwareReleases.filter(r=>r.productId==='software-product:'+product&&r.isLatest);
  assert.equal(latest.length,1);assert.equal(latest[0].version,version);assert.equal(latest[0].releaseChannel,'stable');
 }
 for(const version of ['b12259','b12307']){
  const release=canonical.softwareReleases.find(r=>r.version===version);
  assert.equal(release.releaseChannel,'prerelease');assert.equal(release.isLatest,false);
 }
 const historical=canonical.softwareReleases.find(r=>r.id==='software-release:llama-cpp-v0-8-0');
 assert.equal(historical.releaseChannel,'stable');assert.equal(historical.releasedOn,'2026-10-28');assert.equal(historical.isLatest,false);
 assert.match(canonical.softwareReleases.find(r=>r.version==='b12180').targetScenario.value,/متنی/);
 assert.ok(!canonical.models.some(m=>/minimax-m3-1-flash/i.test(m.id)));
});

test('parameter counts and inventories preserve complete model memory',()=>{
 const speech=canonical.models.find(m=>m.id===ids[1]);
 assert.equal(speech.totalParametersB.value,34);assert.equal(speech.activeParametersB.value,4.3);
 assert.equal(speech.kind,'other');assert.deepEqual(speech.inputModalities,['audio','text']);
 assert.equal(speech.license.name.value,'OpenMDW-1.1');assert.equal(speech.persianEvidenceStatus,'not-evaluated');
 const weights=canonical.artifactListings.find(a=>a.modelVersionId===speech.id&&a.format==='safetensors');
 assert.equal(weights.totalBytes,67496013734);assert.ok(weights.totalBytes/2**30>60);
 const cat=canonical.models.find(m=>m.id===ids[0]);
 assert.equal(cat.totalParametersB.value,1600);assert.equal(cat.activeParametersB.value,48);
 assert.equal(cat.localExecutionStatus,'requires-validation');
 const bot=canonical.models.find(m=>m.id===ids[2]);assert.deepEqual(bot.inputModalities,['text']);assert.deepEqual(bot.applications,['agents-tools']);
 const packages=canonical.artifactListings.filter(a=>a.modelVersionId===bot.id);
 assert.equal(packages.filter(a=>a.format==='safetensors').length,1);
 assert.equal(packages.filter(a=>a.format==='gguf').length,3);
 for(const row of packages)assert.equal(row.totalBytes,row.files.reduce((sum,f)=>sum+f.bytes,0));
 assert.equal(canonical.models.filter(m=>m.id==='model:mistral-large-4-1t-a52b').length,1);
 assert.equal(canonical.models.find(m=>m.id==='model:mistral-large-4-1t-a52b').totalParametersB.value,1000);
});

test('PCIe chassis, integrated node and cloud instance carry their own capacities',()=>{
 const servers=read('data/servers/records.json');
 const pcie=servers.find(s=>s.id==='lenovo-sr755-v5');
 assert.equal(pcie.acceleratorForm,'pcie-card');assert.equal(pcie.maxDoubleWidthGpus,2);assert.equal(pcie.maxSingleWidthGpus,2);
 assert.deepEqual(pcie.validatedGpuIds,[]);assert.equal(pcie.maxGpuPowerW,null);assert.equal(pcie.gpuTopology,'unknown');
 const nvl8=servers.find(s=>s.id==='lenovo-hgx-rubin-nvl8');
 assert.equal(nvl8.integratedGpuCount,8);assert.equal(nvl8.maxDoubleWidthGpus,0);assert.equal(nvl8.status,'announced');assert.match(nvl8.model,/7DQLCTO1WW/);
 const cloud=servers.find(s=>s.id==='google-cloud-a5x');
  assert.equal(cloud.deploymentKind,'cloud');
 assert.equal(cloud.acceleratorForm,'integrated');assert.equal(cloud.integratedGpuCount,4);assert.equal(cloud.maxDoubleWidthGpus,0);
 assert.match(cloud.systemType,/ابری/);assert.match(cloud.memory,/4 × 288/);
 assert.ok(servers.some(s=>s.id==='lenovo-vera-rubin-nvl72'&&s.integratedGpuCount===72));
});

for(const locale of ['fa','en','es']){
 test(`new rows and Mistral runtime render in ${locale} with scoped support`,()=>{
  const {repo,rows}=edition(locale);
  const selected=[...rows['model-catalog'].filter(row=>ids.includes(row.id)),...rows['software-products'].filter(row=>releases.map(id=>'software-release:'+id).includes(row.id))];
  assert.equal(selected.length,9);
  if(locale!=='fa')assert.doesNotMatch(JSON.stringify(selected.map(row=>[row.cells,row.details])),/[\u0600-\u06ff]/);
  const mistral=repo.modelProfiles.find(p=>p.modelVersionId==='model:mistral-large-4-1t-a52b');
  const route=mistral.runGuides.find(g=>g.engine==='vLLM');
  assert.equal(route.softwareReleaseId,'software-release:vllm-v0-34-0');
  assert.match(route.label,/0\.34\.0/);assert.match(route.conditions.join(' '),/FP8/);assert.match(route.conditions.join(' '),/NVFP4/);assert.match(route.conditions.join(' '),/Blackwell/);
  for(const id of ids)if(locale!=='fa')assert.doesNotMatch(JSON.stringify(repo.modelProfiles.find(p=>p.modelVersionId===id)),/[\u0600-\u06ff]/);
 });
 test(`wizard keeps NPU and audio roles separate and shows BotPsy thinking (${locale})`,()=>{
  const {repo}=edition(locale);
  const review=modules.wizard.assessWizardCatalog(repo,answers,locale);
  for(const id of ids.slice(0,2))assert.equal(review.find(r=>r.model.id===id).status,'excluded',id);
  const onlyBot={...repo,models:repo.models.filter(m=>m.id===ids[2])};
  const result=modules.wizard.buildWizardResult(onlyBot,{...answers,task:'operations',audience:'personal',hardware:'cpu',ram:'16'},locale);
  assert.equal(result.candidates.length,1);
  const thinking=result.decisions.find(d=>d.id==='botpsy-thinking-template');assert.ok(thinking);assert.match(thinking.conclusion,/enable_thinking=True/);
  assert.equal(result.candidates[0].runtime,'llama.cpp');
  const shared=modules.wizard.buildWizardResult(repo,{...answers,audience:'team'},locale);
  assert.ok(shared.decisions.some(d=>d.id==='vllm034-kv-after-warmup'));
  if(locale!=='fa')assert.doesNotMatch(thinking.conclusion,/[\u0600-\u06ff]/);
 });
}
