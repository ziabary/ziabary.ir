import { gpuRecords, type GpuRecord } from '../gpu-data';
import { createLlmResearch, type MemoryArtifact, type MemoryPlan } from './research';
import type { LlmI18n } from './i18n/runtime';
import type { ArtifactListing, LlmGuideRepository, ModelProfile, ModelVersion } from './schema';
import { type GpuScenario, referenceScenario } from './gpu-scenario';
import type { ViewValue } from './views';

export const catalogGpuWorkload = referenceScenario;
export const comfortableGpuMargin = (capacityBytes: number) => Math.max(2 * 2 ** 30, capacityBytes * .2);
/** Prefer an original supported format when both it and Q8 fit comfortably.
 * This preserves precision, not a measured task-quality ranking. */
export const gpuPrecisionPriority = (plan: CatalogGpuPlan) => /bf16|fp16|fp32|float|native/i.test(plan.artifact.quantization) ? 0 : plan.artifact.quantization === 'Q8_0' ? 1 : 2;
export function preferredGpuPlan(plans: CatalogGpuPlan[]) {
  return [...plans].filter(p=>p.basis==='memory-estimate'&&p.status!=='insufficient')
    .sort((a,b)=>(a.status==='comfortable'?0:1)-(b.status==='comfortable'?0:1)
      || gpuPrecisionPriority(a)-gpuPrecisionPriority(b) || a.bytes.required-b.bytes.required)[0];
}
export type GpuAdviceBasis = 'memory-estimate' | 'weight-capacity' | 'publisher' | 'service' | 'dependent' | 'validation' | 'platform' | 'inventory' | 'format' | 'capacity';
type CatalogArtifact = Pick<MemoryArtifact, 'id' | 'quantization' | 'repository' | 'repositoryRevision' | 'sourceIds' | 'weightFileBytes'>;
export interface CatalogGpuPlan {
  gpu: GpuRecord;
  count: number;
  artifact: MemoryArtifact | CatalogArtifact;
  memory: MemoryPlan & { recurrentGiB?: number };
  perDeviceGiB: number;
  basis: 'memory-estimate' | 'weight-capacity';
  engine: string;
  href: string;
  evidenceIds: string[];
  textOnly: boolean;
  bytes: { weights: number; kv: number; recurrent: number; reserve: number; required: number; capacity: number; remaining: number };
  status: 'comfortable' | 'tight' | 'insufficient';
}

// A CUDA route is not evidence for ROCm, MLX or an announced accelerator.
export const catalogGpus = gpuRecords.filter(g => g.vendor === 'NVIDIA'
  && ['current', 'legacy'].includes(g.status)
  && ['Ampere', 'Ada', 'Hopper', 'Blackwell'].some(a => g.architecture.includes(a))
  && ['consumer', 'workstation', 'server-pcie', 'datacenter'].includes(g.gpuClass)
  && /GDDR|HBM/.test(g.memoryType) && g.memoryGB > 0
  && (!g.productKind || ['کارت', 'ماژول'].includes(g.productKind)));

export function createCatalogGpuRecommendations(i18n: LlmI18n) {
  const { t, numberFormat } = i18n;
  const { research, researchModel, calculateMemory, researchEvidenceId } = createLlmResearch(i18n);
  const numbers = new Intl.NumberFormat(numberFormat, { maximumFractionDigits: 1 });
  const counts = [1, 2, 4, 8];
  const profile = (repository: LlmGuideRepository, model: ModelVersion) => repository.modelProfiles.find(p => p.modelVersionId === model.id);
  const nativeFiles = (repository: LlmGuideRepository, model: ModelVersion) => repository.artifactListings.filter(a =>
    a.modelVersionId === model.id && a.authority === 'official' && ['safetensors', 'pytorch'].includes(a.format)
    && !a.runtimeEngines?.includes('MLX') && !/MLX/i.test(a.variant)
    && a.inventoryStatus !== 'not-recorded' && /^[a-f0-9]{40}$/.test(a.repositoryRevision ?? '')
    && a.files.length > 0 && a.files.every(f => Number.isSafeInteger(f.bytes) && (f.bytes ?? 0) > 0)
    && a.totalBytes === a.files.reduce((sum, f) => sum + (f.bytes ?? 0), 0)
    && !a.files.some(f => /(?:^|\/)adapter_model\./.test(f.path)));

  function constraint(repository: LlmGuideRepository, model: ModelVersion): GpuAdviceBasis | undefined {
    if (model.accessMode === 'commercial-service') return 'service';
    if (model.dependency || repository.artifactListings.some(a => a.modelVersionId === model.id && a.files.some(f => /(?:^|\/)adapter_model\./.test(f.path)))) return 'dependent';
    if (model.localExecutionStatus === 'requires-validation') return 'validation';
    return undefined;
  }

  // KV heads can be replicated when TP exceeds their count. Never divide a
  // one-head cache by eight simply because eight devices have been selected.
  function fit(artifact: MemoryArtifact | CatalogArtifact, memory: MemoryPlan, kvHeads: number, count: number,
    basis: CatalogGpuPlan['basis'], engine: string, href: string, evidenceIds: string[], textOnly: boolean, recurrentGiB = 0, scenario?: GpuScenario): CatalogGpuPlan[] {
    const weights = artifact.weightFileBytes / count;
    const kv = kvHeads > 0 ? memory.kvGiB * 2 ** 30 * Math.ceil(kvHeads / count) / kvHeads : 0;
    const recurrent = recurrentGiB * 2 ** 30;
    const reserve = 2 * 2 ** 30;
    const required = weights + kv + recurrent + reserve;
    const perDeviceGiB = required / 2 ** 30;
    const totalMemory = { ...memory, kvGiB: kv * count / 2 ** 30, recurrentGiB: recurrent * count / 2 ** 30,
      reserveGiB: count * 2, budgetGiB: required * count / 2 ** 30 };
    return catalogGpus.filter(gpu => (!scenario?.gpu || gpu.id === scenario.gpu)
      && (scenario?.gpu || gpu.memoryGB * 2 ** 30 >= required)
      && (!/NVFP4|MXFP4/i.test(artifact.quantization) || gpu.architecture.includes('Blackwell'))
      && (!/FP8/i.test(artifact.quantization) || /Ada|Hopper|Blackwell/.test(gpu.architecture)))
      .map(gpu => {
        // Catalog VRAM capacities follow the project's binary device-capacity convention.
        const capacity = gpu.memoryGB * 2 ** 30, remaining = capacity - required;
        return { gpu, count, artifact, memory: totalMemory, perDeviceGiB, basis, engine, href, evidenceIds, textOnly,
          bytes: { weights, kv, recurrent, reserve, required, capacity, remaining },
          status: remaining < 0 ? 'insufficient' : remaining < comfortableGpuMargin(capacity) ? 'tight' : 'comfortable' };
      });
  }

  function nativeArtifact(listing: ArtifactListing): CatalogArtifact {
    return { id: listing.id, quantization: listing.precision && /^[\x20-\x7e]+$/.test(listing.precision) ? listing.precision : 'native', repository: listing.baseModelRepository,
      repositoryRevision: listing.repositoryRevision!, sourceIds: listing.evidenceIds, weightFileBytes: listing.totalBytes! };
  }

  function plans(repository: LlmGuideRepository, model: ModelVersion, scenario: GpuScenario = referenceScenario, requestedCounts?: number[]): CatalogGpuPlan[] {
    if (!Number.isSafeInteger(scenario.context) || scenario.context < 1 || scenario.context > 2 ** 21
      || !Number.isSafeInteger(scenario.active) || scenario.active < 1 || scenario.active > 128
      || !counts.includes(scenario.count)) return [];
    const deviceCounts = requestedCounts ?? (scenario.gpu ? [scenario.count] : counts);
    if (constraint(repository, model)) return [];
    const p = profile(repository, model);
    if (p?.gpuConfigurations?.length) return [];
    const estimates: CatalogGpuPlan[] = [];
    if (model.kind === 'generative' && model.inputModalities.every(m => m === 'text')) {
      for (const artifact of research.artifacts.filter(a => researchModel(repository, a.modelRepository)?.id === model.id
        && ['Q4_K_M', 'Q8_0'].includes(a.quantization))) {
        for (const count of deviceCounts) {
          const memory = calculateMemory(artifact, scenario.context, scenario.active, count);
          if (count > 1 && (artifact.layers < count || artifact.kvHeads > 1 && artifact.kvHeads % count !== 0)) continue;
          if (memory) estimates.push(...fit(artifact, memory, artifact.kvHeads, count, 'memory-estimate', 'llama.cpp / CUDA',
            `https://huggingface.co/${artifact.repository}/tree/${artifact.repositoryRevision}`, artifact.sourceIds.map(researchEvidenceId), false, 0, scenario));
        }
      }
    }
    const listings = nativeFiles(repository, model);
    const route = p?.runGuides.find(g => !g.hardwareTarget && ['Transformers', 'vLLM', 'SGLang', 'Sentence Transformers', 'FlagEmbedding'].includes(g.engine));
    const geometry = p?.gpuMemory;
    if (route && geometry && ['generative', 'vision-language'].includes(model.kind) && geometry.contextLimitTokens >= scenario.context) {
      for (const listing of listings.filter(a => a.repositoryRevision === geometry.revision
        && (/^(bf16|bfloat16|fp16|float16|f16)$/i.test(a.precision ?? '') || a.precision === 'mixed' && geometry.nativeComputePrecision))) {
        const artifact = nativeArtifact(listing);
        if (listing.precision === 'mixed') artifact.quantization = `native / ${geometry.nativeComputePrecision} compute`;
        const kvGiB = 2 * geometry.attentionLayers * geometry.kvHeads * geometry.headDim * scenario.context * scenario.active * 2 / 2 ** 30;
        const memory = { weightGiB: listing.totalBytes! / 2 ** 30, kvGiB, reserveGiB: 2, budgetGiB: 0 };
        for (const count of deviceCounts) {
          // Multi-device estimates require an explicit serving route and partitionable cache geometry.
          const parallelRoute = p?.runGuides.find(g => !g.hardwareTarget && ['vLLM', 'SGLang'].includes(g.engine));
          if (count > 1 && (!parallelRoute || geometry.attentionLayers < count || geometry.kvHeads > 1 && geometry.kvHeads % count !== 0)) continue;
          estimates.push(...fit(artifact, memory, geometry.kvHeads, count, 'memory-estimate', count > 1 ? parallelRoute!.engine : route.engine,
          listing.filesUrl, [...new Set([...listing.evidenceIds, ...geometry.evidenceIds, ...route.evidenceIds])],
          model.inputModalities.some(m => m !== 'text'), geometry.recurrentStateBytes * scenario.active / 2 ** 30, scenario));
        }
      }
    }
    if (estimates.length) return estimates;
    // A known cache beyond its reviewed context must not silently become a weight-only execution result.
    if (geometry && scenario.context > geometry.contextLimitTokens) return [];
    // This is only a weight-capacity screen, never a fabricated KV/activation
    // estimate for an encoder, a multimodal workload or an unreviewed cache.
    if (!route) return [];
    return listings.flatMap(listing => deviceCounts.filter(count => count === 1).flatMap(count => fit(nativeArtifact(listing),
      { weightGiB: listing.totalBytes! / 2 ** 30, kvGiB: 0, reserveGiB: 2, budgetGiB: 0 }, 0, count,
      'weight-capacity', route.engine, listing.filesUrl, [...new Set([...listing.evidenceIds, ...route.evidenceIds])], false, 0, scenario)));
  }

  const order = (a: CatalogGpuPlan, b: CatalogGpuPlan) => a.count - b.count
    || a.gpu.memoryGB - b.gpu.memoryGB || (a.gpu.powerW ?? Infinity) - (b.gpu.powerW ?? Infinity)
    || a.gpu.id.localeCompare(b.gpu.id) || a.artifact.id.localeCompare(b.artifact.id);
  // Keep the established purchase-card search; prefer native precision when
  // it also fits comfortably on that same chosen device.
  const precisionOrder = (p:CatalogGpuPlan) => p.artifact.quantization==='Q8_0'?0:/bf16|fp16|fp32|float|native/i.test(p.artifact.quantization)?1:2;
  function recommendations(repository: LlmGuideRepository, model: ModelVersion, scenario?: GpuScenario, searchAllCounts=false) {
    const candidates = plans(repository, model, { ...(scenario ?? referenceScenario), gpu: '' }, scenario && !searchAllCounts ? [scenario.count] : undefined).filter(p => p.status !== 'insufficient');
    const publisherFloor = profile(repository, model)?.gpuMemoryRecommendation?.perDeviceGB ?? 0;
    const minimum = [...candidates].sort(order)[0];
    const firstPreferred = candidates.filter(p => p.gpu.status === 'current' && p.gpu.memoryGB >= publisherFloor
      && p.status === 'comfortable')
      .sort((a, b) => a.count - b.count || precisionOrder(a) - precisionOrder(b) || order(a, b))[0];
    const sameDevice=firstPreferred?candidates.filter(p=>p.gpu.id===firstPreferred.gpu.id&&p.count===firstPreferred.count&&p.status==='comfortable'):[];
    const preferred=preferredGpuPlan(sameDevice)??firstPreferred;
    return { minimum, preferred };
  }

  function basis(repository: LlmGuideRepository, model: ModelVersion, result = recommendations(repository, model)): GpuAdviceBasis {
    const blocked = constraint(repository, model);
    if (blocked) return blocked;
    if (profile(repository, model)?.gpuConfigurations?.length) return 'publisher';
    if (result.minimum) return result.minimum.basis;
    if (profile(repository, model)?.runGuides.length && profile(repository, model)!.runGuides.every(g => g.hardwareTarget === 'apple-silicon' || g.engine === 'MLX')) return 'platform';
    if (!nativeFiles(repository, model).length) return 'inventory';
    return profile(repository, model)?.runGuides.some(g => !g.hardwareTarget && ['Transformers', 'vLLM', 'SGLang', 'Sentence Transformers', 'FlagEmbedding'].includes(g.engine)) ? 'capacity' : 'format';
  }

  function value(plan: CatalogGpuPlan): ViewValue {
    const weightOnly = plan.basis === 'weight-capacity';
    return {
      state: 'known',
      display: `${numbers.format(plan.count)} × ${plan.gpu.model} · ${plan.artifact.quantization}`,
      raw: `${plan.gpu.id}|${plan.count}|${plan.artifact.quantization}`,
      badge: t('gpuAdvice.basis.' + plan.basis),
      caveat: [weightOnly ? t('gpuAdvice.weightsOnly') : t('gpuAdvice.memory', numbers.format(plan.perDeviceGiB), numbers.format(plan.gpu.memoryGB)),
        plan.textOnly ? t('gpuAdvice.textOnly') : '', plan.count > 1 ? t('gpuAdvice.sharding') : '',
        plan.gpu.status === 'legacy' ? t('gpuAdvice.legacy') : ''].filter(Boolean).join(' '),
      note: [weightOnly ? t('gpuAdvice.weightBudget', numbers.format(plan.memory.weightGiB), numbers.format(plan.gpu.memoryGB)) : t('gpuAdvice.workload'),
        t('gpuAdvice.engine', plan.engine), (plan.memory.recurrentGiB ?? 0) > 0 ? t('gpuAdvice.recurrent') : '', t('gpuAdvice.unmeasured')].filter(Boolean).join(' '),
      href: plan.href, evidenceIds: plan.evidenceIds
    };
  }

  function publisherValue(config: NonNullable<ModelProfile['gpuConfigurations']>[number]): ViewValue | undefined {
    const gpu = catalogGpus.find(g => g.id === config.gpuId);
    if (!gpu || !Number.isSafeInteger(config.count) || config.count < 1) return undefined;
    return { state: 'known', display: `${numbers.format(config.count)} × ${gpu.model} · ${config.precision}`,
      raw: `${gpu.id}|${config.count}|${config.precision}`, badge: t('gpuAdvice.basis.publisher'),
      caveat: t('gpuAdvice.publisherCaveat'),
      note: [t('gpuAdvice.publisherWorkload', numbers.format(config.contextTokens), numbers.format(config.activeSequences), config.engine),
        config.hostOffload ? t('gpuAdvice.hostOffload') : ''].filter(Boolean).join(' '),
      href: config.href, evidenceIds: config.evidenceIds };
  }

  function cells(repository: LlmGuideRepository, model: ModelVersion) {
    const result = recommendations(repository, model);
    const status = basis(repository, model, result);
    const p = profile(repository, model);
    const unavailable = (reason = status): ViewValue => ({ state: 'known', display: t('gpuAdvice.basis.' + reason),
      raw: reason, caveat: t('gpuAdvice.reason.' + reason), href: p?.officialUrl, evidenceIds: p?.evidenceIds ?? model.evidenceIds });
    const publisher = status === 'publisher' ? p?.gpuConfigurations?.map(publisherValue).find(Boolean) : undefined;
    let preferred = publisher ?? (result.preferred ? value(result.preferred) : unavailable(result.minimum ? 'capacity' : status));
    if (result.preferred && p?.gpuMemoryRecommendation && preferred.state === 'known') preferred = { ...preferred,
      caveat: [preferred.caveat, t('gpuAdvice.publisherFloor', numbers.format(p.gpuMemoryRecommendation.perDeviceGB))].filter(Boolean).join(' '),
      evidenceIds: [...new Set([...(preferred.evidenceIds ?? []), ...p.gpuMemoryRecommendation.evidenceIds])] };
    return {
      'minimum-gpu': result.minimum ? value(result.minimum) : publisher ? { ...unavailable(), display: t('gpuAdvice.minimumUnmeasured') } : unavailable(),
      'preferred-gpu': preferred,
      'gpu-status': { state: 'known', display: t('gpuAdvice.basis.' + status), raw: status } as ViewValue,
      'gpu-assumptions': { state: 'known', display: t('gpuAdvice.policy'), note: t('gpuAdvice.reason.' + status) } as ViewValue
    };
  }
  function selectedGpu(repository: LlmGuideRepository, model: ModelVersion, scenario: GpuScenario) {
    const configurations = scenario.gpu ? plans(repository, model, scenario) : [];
    const executable = configurations.filter(p => p.basis === 'memory-estimate' && p.status !== 'insufficient');
    const publisher = !constraint(repository, model) && catalogGpus.some(g => g.id === scenario.gpu)
      ? profile(repository, model)?.gpuConfigurations?.find(c => c.gpuId === scenario.gpu
      && c.count === scenario.count && c.contextTokens === scenario.context && c.activeSequences === scenario.active) : undefined;
    return { configurations, executable, publisher, matches: executable.length > 0 || !!publisher };
  }
  return { plans, recommendations, cells, basis, selectedGpu };
}
