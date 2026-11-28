import { gpuRecords, type GpuRecord } from '../gpu-data';
import { createLlmResearch, type MemoryArtifact, type MemoryPlan } from './research';
import type { LlmI18n } from './i18n/runtime';
import type { ArtifactListing, LlmGuideRepository, ModelProfile, ModelVersion } from './schema';
import type { ViewValue } from './views';

export const catalogGpuWorkload = { context: 4096, active: 1 } as const;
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
    basis: CatalogGpuPlan['basis'], engine: string, href: string, evidenceIds: string[], textOnly: boolean, recurrentGiB = 0): CatalogGpuPlan[] {
    const cachePerDevice = kvHeads > 0 ? memory.kvGiB * Math.ceil(kvHeads / count) / kvHeads : 0;
    const perDeviceGiB = memory.weightGiB / count + cachePerDevice + recurrentGiB + 2;
    const totalMemory = { ...memory, kvGiB: cachePerDevice * count, recurrentGiB: recurrentGiB * count,
      reserveGiB: count * 2, budgetGiB: memory.weightGiB + (cachePerDevice + recurrentGiB + 2) * count };
    return catalogGpus.filter(gpu => gpu.memoryGB >= perDeviceGiB
      && (!/NVFP4|MXFP4/i.test(artifact.quantization) || gpu.architecture.includes('Blackwell'))
      && (!/FP8/i.test(artifact.quantization) || /Ada|Hopper|Blackwell/.test(gpu.architecture)))
      .map(gpu => ({ gpu, count, artifact, memory: totalMemory, perDeviceGiB, basis, engine, href, evidenceIds, textOnly }));
  }

  function nativeArtifact(listing: ArtifactListing): CatalogArtifact {
    return { id: listing.id, quantization: listing.precision && /^[\x20-\x7e]+$/.test(listing.precision) ? listing.precision : 'native', repository: listing.baseModelRepository,
      repositoryRevision: listing.repositoryRevision!, sourceIds: listing.evidenceIds, weightFileBytes: listing.totalBytes! };
  }

  function plans(repository: LlmGuideRepository, model: ModelVersion): CatalogGpuPlan[] {
    if (constraint(repository, model)) return [];
    const p = profile(repository, model);
    if (p?.gpuConfigurations?.length) return [];
    const estimates: CatalogGpuPlan[] = [];
    if (model.kind === 'generative' && model.inputModalities.every(m => m === 'text')) {
      for (const artifact of research.artifacts.filter(a => researchModel(repository, a.modelRepository)?.id === model.id
        && ['Q4_K_M', 'Q8_0'].includes(a.quantization))) {
        for (const count of counts) {
          const memory = calculateMemory(artifact, catalogGpuWorkload.context, catalogGpuWorkload.active, count);
          if (memory) estimates.push(...fit(artifact, memory, artifact.kvHeads, count, 'memory-estimate', 'llama.cpp / CUDA',
            `https://huggingface.co/${artifact.repository}/tree/${artifact.repositoryRevision}`, artifact.sourceIds.map(researchEvidenceId), false));
        }
      }
    }
    const listings = nativeFiles(repository, model);
    const route = p?.runGuides.find(g => !g.hardwareTarget && ['Transformers', 'vLLM', 'SGLang', 'Sentence Transformers', 'FlagEmbedding'].includes(g.engine));
    const geometry = p?.gpuMemory;
    if (route && geometry && ['generative', 'vision-language'].includes(model.kind) && geometry.contextLimitTokens >= catalogGpuWorkload.context) {
      for (const listing of listings.filter(a => a.repositoryRevision === geometry.revision
        && (/^(bf16|bfloat16|fp16|float16|f16)$/i.test(a.precision ?? '') || a.precision === 'mixed' && geometry.nativeComputePrecision))) {
        const artifact = nativeArtifact(listing);
        if (listing.precision === 'mixed') artifact.quantization = `native / ${geometry.nativeComputePrecision} compute`;
        const kvGiB = 2 * geometry.attentionLayers * geometry.kvHeads * geometry.headDim * catalogGpuWorkload.context * catalogGpuWorkload.active * 2 / 2 ** 30;
        const memory = { weightGiB: listing.totalBytes! / 2 ** 30, kvGiB, reserveGiB: 2, budgetGiB: 0 };
        for (const count of counts) estimates.push(...fit(artifact, memory, geometry.kvHeads, count, 'memory-estimate', route.engine,
          listing.filesUrl, [...new Set([...listing.evidenceIds, ...geometry.evidenceIds, ...route.evidenceIds])],
          model.inputModalities.some(m => m !== 'text'), geometry.recurrentStateBytes * catalogGpuWorkload.active / 2 ** 30));
      }
    }
    if (estimates.length) return estimates;
    // This is only a weight-capacity screen, never a fabricated KV/activation
    // estimate for an encoder, a multimodal workload or an unreviewed cache.
    if (!route) return [];
    return listings.flatMap(listing => counts.flatMap(count => fit(nativeArtifact(listing),
      { weightGiB: listing.totalBytes! / 2 ** 30, kvGiB: 0, reserveGiB: 2, budgetGiB: 0 }, 0, count,
      'weight-capacity', route.engine, listing.filesUrl, [...new Set([...listing.evidenceIds, ...route.evidenceIds])], false)));
  }

  const order = (a: CatalogGpuPlan, b: CatalogGpuPlan) => a.count - b.count
    || a.gpu.memoryGB - b.gpu.memoryGB || (a.gpu.powerW ?? Infinity) - (b.gpu.powerW ?? Infinity)
    || a.gpu.id.localeCompare(b.gpu.id) || a.artifact.id.localeCompare(b.artifact.id);
  const precisionOrder = (p: CatalogGpuPlan) => p.artifact.quantization === 'Q8_0' ? 0 : /bf16|fp16|fp32|float/i.test(p.artifact.quantization) ? 1 : 2;
  function recommendations(repository: LlmGuideRepository, model: ModelVersion) {
    const candidates = plans(repository, model);
    const publisherFloor = profile(repository, model)?.gpuMemoryRecommendation?.perDeviceGB ?? 0;
    const minimum = [...candidates].sort(order)[0];
    const preferred = candidates.filter(p => p.gpu.status === 'current' && p.gpu.memoryGB >= publisherFloor
      && p.gpu.memoryGB - p.perDeviceGiB >= Math.max(2, p.gpu.memoryGB * .2))
      .sort((a, b) => a.count - b.count || precisionOrder(a) - precisionOrder(b) || order(a, b))[0];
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
  return { plans, recommendations, cells, basis };
}
