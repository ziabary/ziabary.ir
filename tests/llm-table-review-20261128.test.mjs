import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {loadLlmModules} from './helpers/llm-modules.mjs';

const read = file => JSON.parse(readFileSync(file, 'utf8'));
const repository = read('data/llm/v0.3.0/repository.json');
const modules = await loadLlmModules();

test('November 28 runtime changes keep stable defaults separate from development fixes', () => {
  for (const [product, version] of [['ollama', 'v0.40.19'], ['llama-cpp', 'v1.0.0'], ['vllm', 'v0.34.0'], ['sglang', 'v0.5.23']]) {
    const snapshot = repository.softwareReleases.find(r => r.productId === 'software-product:' + product && r.version === version);
    assert.ok(snapshot, 'Preserve the reviewed historical release');
    const latest = repository.softwareReleases.filter(r => r.productId === 'software-product:' + product && r.isLatest);
    assert.equal(latest.length, 1, product);
    assert.ok(latest[0].releasedOn >= snapshot.releasedOn, product);
    assert.equal(latest[0].releaseChannel, 'stable');
  }
  for (const version of ['b12823', 'b12819', 'b12818', 'b12815', 'b12812']) {
    const release = repository.softwareReleases.find(r => r.version === version);
    assert.equal(release.releaseChannel, 'prerelease');
    assert.equal(release.isLatest, false);
  }
  assert.ok(repository.softwareReleases.some(r => r.version === 'v0.40.18' && !r.isLatest));
});

test('new MLX exports belong to their native model and retain their own pinned inventories', () => {
  for (const size of [2, 4]) {
    const models = repository.models.filter(m => m.id === `model:tencent-wepocketmodel-1-0-${size}b`);
    assert.equal(models.length, 1);
    const model = models[0];
    const listings = repository.artifactListings.filter(a => a.modelVersionId === model.id);
    assert.equal(listings.length, 2);
    const native = listings.find(a => !a.runtimeEngines), mlx = listings.find(a => a.runtimeEngines?.includes('MLX'));
    assert.ok(native && mlx);
    assert.notEqual(native.repositoryRevision, mlx.repositoryRevision);
    assert.equal(native.repositoryRevision, model.version);
    assert.equal(native.baseRevision, model.version);
    assert.equal(mlx.baseRevision, undefined, 'Do not invent the MLX export’s exact source revision');
    for (const listing of listings) {
      assert.equal(listing.totalBytes, listing.files.reduce((sum, f) => sum + f.bytes, 0));
      assert.ok(listing.files.every(f => f.url.includes('/resolve/' + listing.repositoryRevision + '/')));
    }
    const profile = repository.modelProfiles.find(p => p.modelVersionId === model.id);
    assert.ok(profile.runGuides.some(g => g.engine === 'MLX' && g.hardwareTarget === 'apple-silicon'));
    assert.ok(profile.runGuides.some(g => g.engine === 'Transformers' && !g.hardwareTarget));
  }
});

test('OmniEVIE is a retrieval component and multi-vector index memory is never presented as one vector per document', () => {
  const model = repository.models.find(m => m.id === 'model:tencent-omnievie-4b');
  assert.equal(model.kind, 'embedding');
  assert.deepEqual(model.inputModalities, ['text', 'image', 'video']);
  assert.equal(model.specializedSpecs.embeddingRepresentation, 'multi-vector');
  assert.equal(model.specializedSpecs.embeddingDimensions.value, 2048);
  assert.equal(model.persianEvidenceStatus, 'not-evaluated');
  const uses = repository.modelUseGuidance.filter(u => u.modelVersionId === model.id);
  assert.ok(uses.length && uses.every(u => u.role === 'retrieval'));
  const repo = modules.research.enrichResearchRepository(repository);
  const rows = modules['research-views'].enrichExistingRows(repo, modules.adapters.buildLlmViewRows(repo));
  const row = rows['specialized-models'].find(r => r.modelId === model.id);
  assert.ok(row);
  assert.equal(row.cells['vector-memory'].state, 'known');
  assert.equal(row.cells['vector-memory'].canonicalNumber, undefined);
  assert.notEqual(row.cells['quality-metric'].state, 'known');
  assert.equal(repository.specializedAssessments.find(a => a.modelVersionId === model.id).metricValue.state, 'not-measured');
});

test('recorded GPU geometry rejects missing provenance, mismatched revisions and invalid shapes', () => {
  assert.deepEqual(modules.adapters.validateLlmRepository(repository), []);
  for (const mutate of [g => g.kvHeads = 0, g => g.recurrentStateBytes = -1, g => g.revision = 'unrecorded', g => g.evidenceIds = []]) {
    const copy = structuredClone(repository);
    const p = copy.modelProfiles.find(p => p.gpuMemory);
    mutate(p.gpuMemory);
    assert.ok(modules.adapters.validateLlmRepository(copy).some(error => error.includes(p.id) && error.includes('GPU cache geometry')));
  }
});

test('the source review consists of checked public metadata captures, not downloaded weights', () => {
  const folder = 'data/llm/sources/tables-2026-11-28';
  const review = read(folder + '/review.json');
  assert.equal(review.reviewedOn, '2026-11-28');
  assert.ok(review.files.length > 100);
  for (const capture of review.files) {
    assert.ok(capture.url.startsWith('https://'));
    assert.doesNotMatch(capture.file, /\.(safetensors|bin|gguf|pdf|zip)$/);
    assert.equal(createHash('sha256').update(readFileSync(folder + '/' + capture.file)).digest('hex'), capture.sha256, capture.file);
  }
  const updates = read('content/guides/updates.json');
  for (const id of ['omnievie4b', 'wepmmlx', 'runtime1128', 'gpufit1128']) {
    const rows = updates.filter(u => u.id === id);
    assert.equal(rows.length, 1);
    assert.equal(rows[0].date, '2026-11-28');
    assert.deepEqual(Object.keys(rows[0].copy).sort(), ['en', 'es', 'fa']);
  }
});
