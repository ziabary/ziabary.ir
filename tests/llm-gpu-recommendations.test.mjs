import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createServer } from 'vite';

const read = path => JSON.parse(readFileSync(path, 'utf8'));
const server = await createServer({ server: { middlewareMode: true }, appType: 'custom', logLevel: 'error' });
const { createCatalogGpuRecommendations, catalogGpus } = await server.ssrLoadModule('/src/lib/llm/gpu-recommendations.ts');
const { createLlmI18n } = await server.ssrLoadModule('/src/lib/llm/i18n/runtime.ts');
const { createLlmAdapters } = await server.ssrLoadModule('/src/lib/llm/adapters.ts');
const { createLlmViews } = await server.ssrLoadModule('/src/lib/llm/views.ts');
const { createLlmResearch } = await server.ssrLoadModule('/src/lib/llm/research.ts');
await server.close();
const repository = read('data/llm/v0.3.0/repository.json');
const model = name => repository.models.find(m => m.aliases?.includes(name));

for (const locale of ['fa', 'en', 'es']) {
  const i18n = createLlmI18n(locale, read(`data/llm/locales/messages.${locale}.json`));
  const advice = createCatalogGpuRecommendations(i18n);
  test(`${locale}: 8B minimum and preferred plans pair GPUs with actual quantized files`, () => {
    const result = advice.recommendations(repository, model('Qwen/Qwen3-8B'));
    assert.ok(result.minimum && result.preferred);
    assert.equal(result.minimum.artifact.quantization, 'Q4_K_M');
    assert.equal(result.minimum.count, 1);
    assert.equal(result.minimum.gpu.memoryGB, 8);
    assert.equal(result.preferred.artifact.quantization, 'Q8_0');
    assert.equal(result.preferred.gpu.status, 'current');
    assert.ok(result.preferred.gpu.memoryGB - result.preferred.perDeviceGiB >= Math.max(2, result.preferred.gpu.memoryGB * .2));
    const actual = createLlmResearch(i18n).calculateMemory(result.minimum.artifact, 4096, 1);
    assert.equal(result.minimum.memory.budgetGiB, actual.budgetGiB);
    assert.equal(result.minimum.memory.weightGiB, result.minimum.artifact.files.reduce((n, f) => n + f.bytes, 0) / 2 ** 30);
    assert.ok(result.minimum.memory.budgetGiB > result.minimum.memory.weightGiB);
  });
  test(`${locale}: both advice columns and assumptions reach the model catalog`, () => {
    const enriched = createLlmResearch(i18n).enrichResearchRepository(repository);
    const row = createLlmAdapters(i18n).buildLlmViewRows(enriched)['model-catalog'].find(r => r.id === model('Qwen/Qwen3-8B').id);
    for (const key of ['minimum-gpu', 'preferred-gpu']) {
      assert.equal(row.cells[key].state, 'known');
      assert.equal(row.details[key].state, 'known');
      assert.match(row.cells[key].display, /Q[48]/);
      assert.match(row.cells[key].href, /huggingface.co\/.*\/tree\/[0-9a-f]{40}$/);
      assert.ok(row.cells[key].evidenceIds.every(id => row.sourceIds.includes(id) && enriched.evidence.some(e => e.id === id)));
      const config = createLlmViews(i18n).llmViewConfigs.find(c => c.id === 'model-catalog');
      assert.ok(config.defaultColumns.some(c => c.key === key));
    }
    assert.ok(row.details['gpu-assumptions'].display.length > 100);
    if (locale !== 'fa') assert.doesNotMatch(JSON.stringify(Object.values(advice.cells(repository, model('Qwen/Qwen3-8B')))), /[\u0600-\u06ff]/);
  });
}

const i18n = createLlmI18n('en', read('data/llm/locales/messages.en.json'));
const advice = createCatalogGpuRecommendations(i18n);
test('API, dependent and validation-only models expose reasons instead of invented hardware', () => {
  for (const [name, status] of [
    ['meituan-longcat/LongCat-2.5', 'validation'],
    ['LiquidAI/LFM2.5-VL-3B-DSpark', 'dependent']
  ]) {
    const m = model(name);
    assert.ok(m, name);
    assert.deepEqual(advice.recommendations(repository, m), { minimum: undefined, preferred: undefined });
    const cells = advice.cells(repository, m);
    assert.equal(cells['gpu-status'].raw, status);
    assert.equal(cells['minimum-gpu'].raw, status);
    assert.ok(cells['minimum-gpu'].caveat.length > 30);
  }
  const service = repository.models.find(m => m.accessMode === 'commercial-service');
  assert.equal(advice.cells(repository, service)['gpu-status'].raw, 'service');
  assert.ok(!advice.plans(repository, service).length);
  assert.ok(!catalogGpus.some(g => ['announced', 'unofficial', 'system-only'].includes(g.status)));
  assert.ok(!catalogGpus.some(g => /spark|rubin|groq|mi250/i.test(g.id)));
  assert.ok(catalogGpus.some(g => g.architecture === 'Hopper'));
});

test('encoder weight capacity is explicitly distinct from a full runtime estimate', () => {
  const m = model('BAAI/bge-m3');
  const result = advice.recommendations(repository, m);
  assert.equal(result.minimum.basis, 'weight-capacity');
  assert.equal(result.minimum.memory.kvGiB, 0);
  assert.equal(result.minimum.memory.weightGiB, 2273250020 / 2 ** 30);
  const cells = advice.cells(repository, m);
  assert.match(cells['minimum-gpu'].caveat, /not a full execution minimum/);
  assert.equal(cells['gpu-status'].raw, 'weight-capacity');
});

test('native Qwen3.5 geometry counts only attention layers and includes FP32 recurrent state', () => {
  const m = model('Qwen/Qwen3.5-4B');
  const p = repository.modelProfiles.find(p => p.modelVersionId === m.id);
  const geometry = p.gpuMemory;
  assert.equal(geometry.attentionLayers, 8);
  assert.equal(geometry.recurrentStateBytes, 24 * (32 * 128 * 128 + (2 * 16 * 128 + 32 * 128) * 4) * 4);
  const result = advice.recommendations(repository, m);
  assert.equal(result.minimum.basis, 'memory-estimate');
  assert.equal(result.minimum.textOnly, true);
  assert.equal(result.minimum.memory.kvGiB, 2 * 8 * 4 * 256 * 4096 * 2 / 2 ** 30);
  assert.equal(result.minimum.memory.recurrentGiB, geometry.recurrentStateBytes / 2 ** 30);
  assert.match(advice.cells(repository, m)['minimum-gpu'].caveat, /Text input only/);
  assert.ok(advice.recommendations(repository, model('qvac/BotPsy-0.8B')).minimum);
});

test('tensor parallel plans replicate KV heads and recurrent state rather than dividing blindly', () => {
  const copy = structuredClone(repository);
  const m = copy.models.find(m => m.aliases.includes('Qwen/Qwen3.5-4B'));
  const geometry = copy.modelProfiles.find(p => p.modelVersionId === m.id).gpuMemory;
  geometry.kvHeads = 1;
  const single = advice.plans(copy, m).find(p => p.count === 1);
  const sharded = advice.plans(copy, m).find(p => p.count === 8);
  assert.ok(single && sharded);
  assert.equal(sharded.memory.kvGiB, single.memory.kvGiB * 8);
  assert.equal(sharded.memory.recurrentGiB, single.memory.recurrentGiB * 8);
  assert.equal(sharded.perDeviceGiB, single.memory.weightGiB / 8 + single.memory.kvGiB + single.memory.recurrentGiB + 2);
});

test('publisher examples retain exact precision and workload without inventing minima', () => {
  for (const [name, gpuId, count, context, active] of [
    ['tencent/Hy4-flash', 'nvidia-h200-sxm', 8, 8192, 4],
    ['thinkingmachines/Inkling-2-Mini', 'nvidia-h100-sxm', 1, 262144, 1]
  ]) {
    const m = model(name), cells = advice.cells(repository, m);
    assert.equal(cells['gpu-status'].raw, 'publisher');
    assert.equal(cells['minimum-gpu'].display, 'Minimum not measured');
    assert.ok(cells['preferred-gpu'].raw.startsWith(gpuId + '|' + count + '|'));
    assert.match(cells['preferred-gpu'].note, new RegExp(new Intl.NumberFormat('en-US').format(context)));
    assert.match(cells['preferred-gpu'].note, new RegExp(active + ' active'));
    assert.match(cells['preferred-gpu'].caveat, /not a measured minimum/);
  }
});

test('missing or partial inventories and MLX packages cannot certify a CUDA plan', () => {
  const copy = structuredClone(repository), m = copy.models.find(m => m.aliases.includes('BAAI/bge-m3'));
  const listings = copy.artifactListings.filter(a => a.modelVersionId === m.id && ['pytorch', 'safetensors'].includes(a.format));
  for (const listing of listings) listing.totalBytes += 1;
  assert.equal(advice.plans(copy, m).length, 0);
  for (const listing of listings) { listing.totalBytes -= 1; listing.runtimeEngines = ['MLX']; }
  assert.equal(advice.plans(copy, m).length, 0);
  const wepm = model('tencent/WePocketModel1.0-4B');
  const result = advice.recommendations(repository, wepm);
  assert.ok(result.minimum && result.preferred);
  assert.ok(result.preferred.gpu.memoryGB >= 16);
  assert.ok(!result.minimum.artifact.id.endsWith('-mlx'));
});

test('every model has localized advice status and source-backed recommendations in all editions', () => {
  for (const locale of ['fa', 'en', 'es']) {
    const localAdvice = createCatalogGpuRecommendations(createLlmI18n(locale, read(`data/llm/locales/messages.${locale}.json`)));
    for (const m of repository.models) {
      const cells = localAdvice.cells(repository, m);
      assert.equal(cells['gpu-status'].state, 'known', m.id);
      for (const key of ['minimum-gpu', 'preferred-gpu']) {
        assert.equal(cells[key].state, 'known', m.id);
        assert.ok(cells[key].display && cells[key].caveat, m.id);
        assert.ok(cells[key].evidenceIds.every(id => repository.evidence.some(e => e.id === id) || id.startsWith('evidence:research-v02-')));
      }
      if (locale !== 'fa') assert.doesNotMatch(JSON.stringify(cells), /[\u0600-\u06ff]/, m.id);
    }
  }
});

test('MoE budgets include complete weight files and sharding remains conditional', () => {
  const m = model('Qwen/Qwen3-30B-A3B');
  const plans = advice.plans(repository, m);
  assert.ok(plans.length);
  assert.ok(plans.every(p => p.memory.weightGiB > 15));
  const sharded = plans.find(p => p.count > 1);
  assert.ok(sharded);
  assert.equal(sharded.memory.reserveGiB, sharded.count * 2);
  assert.equal(sharded.perDeviceGiB, sharded.memory.budgetGiB / sharded.count);
  assert.ok(plans.every(p => p.perDeviceGiB <= p.gpu.memoryGB));
});
