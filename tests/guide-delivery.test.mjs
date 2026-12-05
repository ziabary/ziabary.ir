import { articleFile } from '../scripts/content-files.mjs';
import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const read=path=>fs.readFileSync('build'+path+'index.html','utf8');
const base=locale=>locale==='fa'?'':'/'+locale;
const published=(slug,locale)=>!/^draft: true$/m.test(fs.readFileSync(articleFile(slug+(locale==='fa'?'':'-'+locale)),'utf8').split('---')[1]);
const slugs=['llms-on-rtx-4090-24gb-vs-48gb','enterprise-rag-model-embedding-reranker','ollama-vllm-sglang-or-llama-cpp','gpu-inference-latency-throughput'];
test('LLM landing stays light and notes deliver crawlable article links without full bodies',()=>{
 for(const locale of ['fa','en','es']){
  const html=read(base(locale)+'/guides/llm/');
  assert.ok(Buffer.byteLength(html)<100_000,locale+' initial HTML budget');
  assert.ok(fs.statSync('build'+base(locale)+'/guides/llm/index.html.gz').size < 30_000, locale+' compressed HTML budget');
  assert.doesNotMatch(html,/class="prose guide-prose/);
  assert.doesNotMatch(html,/data-loaded="true"/);
  assert.match(html,/id="model-catalog"/);assert.match(html,/id="hardware-feasibility"/);
  const notes=read(base(locale)+'/guides/llm/notes/');assert.doesNotMatch(notes,/class="prose guide-prose|data-loaded="true"/);
  for(const slug of slugs){if(!published(slug,locale))continue;const localized=slug+(locale==='fa'?'':'-'+locale);assert.ok(notes.includes(`href="${base(locale)}/articles/${localized}/"`));assert.ok(html.includes(`id="${localized}"`));assert.ok(!html.includes(`id="${localized}--`));}
 }
});
test('GPU closed chapters are lazy; standalone articles retain headings, math, tables and canonical',()=>{
 const gpu=read('/guides/gpu-selection/');assert.doesNotMatch(gpu,/data-loaded="true"/);
 for(const locale of ['fa','en','es'])for(const slug of slugs){
  if(!published(slug,locale))continue;
  const path=base(locale)+'/articles/'+slug+(locale==='fa'?'':'-'+locale)+'/';const html=read(path);
  assert.match(html,/<h2[^>]+id=/);assert.match(html,/<table/);assert.ok(html.includes(`rel="canonical" href="https://ziabary.ir${path}"`));
 }
 const math=read('/articles/llms-on-rtx-4090-24gb-vs-48gb/');assert.match(math,/katex/);
});
test('guide meta, reciprocal paths and independent contact controls survive prerendering',()=>{
 const description=JSON.parse(fs.readFileSync('content/guides/llm-overview.json','utf8')).editions.fa.intro;
 const fa=read('/guides/llm/');
 for(const name of ['name="description"','property="og:description"','name="twitter:description"'])assert.ok(fa.includes(`${name} content="${description}"`));
 for(const locale of ['fa','en','es'])for(const guide of ['llm','gpu-selection']){
  const path=base(locale)+'/guides/'+guide+'/';const html=read(path);
  assert.ok(html.includes(`rel="canonical" href="https://ziabary.ir${path}"`));
  for(const lang of ['fa','en','es'])assert.ok(html.includes(`hreflang="${lang}"`));
  const contactHtml=guide==='llm'?read(base(locale)+'/guides/llm/notes/'):html;
  assert.ok(contactHtml.includes(`data-contact-placement="${guide==='llm'?'llm':'gpu'}-guide"`));
  const crossLinkHtml=guide==='llm'?read(base(locale)+'/guides/llm/gpu/'):html;
  assert.ok(crossLinkHtml.includes(`${base(locale)}/guides/${guide==='llm'?'gpu-selection':'llm'}/`));
  assert.doesNotMatch(html,/mailto:sales@targoman/);
 }
});
