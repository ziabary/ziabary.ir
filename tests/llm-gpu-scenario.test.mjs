import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createServer } from 'vite';

// Assertions live inside the parent test so a failed module load cannot silently skip cases.
await test('GPU workload, reverse matching, URL state and evidence boundaries', async t => {
  const server = await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});
  try {
    const { createCatalogGpuRecommendations, catalogGpus } = await server.ssrLoadModule('/src/lib/llm/gpu-recommendations.ts');
    const { readGpuScenario, gpuScenarioUrl, serverProfileForGpu, parseScenarioInteger, findNamedGpu } = await server.ssrLoadModule('/src/lib/llm/gpu-scenario.ts');
    const { createLlmI18n } = await server.ssrLoadModule('/src/lib/llm/i18n/runtime.ts');
    const repository = JSON.parse(readFileSync('data/llm/v0.3.0/repository.json','utf8'));
    const i18n = createLlmI18n('fa',JSON.parse(readFileSync('data/llm/locales/messages.fa.json','utf8')));
    const advice = createCatalogGpuRecommendations(i18n);
    const model = name => repository.models.find(m=>m.aliases.includes(name));
    const qwen = model('Qwen/Qwen3-8B');
    const scenario = {gpu:'nvidia-rtx3060',count:1,context:4096,active:1};
    assert.ok(catalogGpus.some(g=>g.id===scenario.gpu), 'exact 12GB GPU ID');
    await t.test('Qwen3-8B acceptance values, weights loaded once, byte decomposition',()=>{
      for(const [context,active,q4,q8] of [[4096,1,7.24,10.67],[8192,1,7.81,11.24],[32768,1,11.18,14.61],[32768,4,24.68,28.11]]) {
        const selected=advice.selectedGpu(repository,qwen,{...scenario,context,active});
        for (const [quantization,expected] of [['Q4_K_M',q4],['Q8_0',q8]]) {
          const plan=selected.configurations.find(p=>p.artifact.quantization===quantization);
          assert.ok(plan,quantization);
          assert.ok(Math.abs(plan.perDeviceGiB-expected)<.015,`${context}/${active}/${quantization}: ${plan.perDeviceGiB}`);
          assert.equal(plan.bytes.required,plan.bytes.weights+plan.bytes.kv+plan.bytes.recurrent+plan.bytes.reserve);
          assert.equal(plan.bytes.weights,plan.artifact.weightFileBytes);
          assert.equal(plan.bytes.remaining,plan.bytes.capacity-plan.bytes.required);
        }
      }
      const minimum=advice.recommendations(repository,qwen,{...scenario,context:32768}).minimum;
      assert.ok(minimum.gpu.memoryGB>=12);
      assert.notEqual(minimum.gpu.id,'nvidia-rtx3070');
      const two=advice.recommendations(repository,qwen,{...scenario,count:2});
      assert.equal(two.minimum.count,2);
      assert.equal(two.preferred.count,2);
    });
    await t.test('3060 matches actual Q8 file with limited headroom, then only Q4',()=>{
      const initial=advice.selectedGpu(repository,qwen,scenario);
      const q8=initial.executable.find(p=>p.artifact.quantization==='Q8_0');
      assert.equal(q8.status,'tight');
      assert.ok(Math.abs(q8.bytes.remaining/2**30-1.33)<.015);
      const long=advice.selectedGpu(repository,qwen,{...scenario,context:32768});
      assert.equal(long.matches,true);
      assert.deepEqual(long.executable.map(p=>p.artifact.quantization),['Q4_K_M']);
      assert.equal(long.configurations.find(p=>p.artifact.quantization==='Q8_0').status,'insufficient');
      assert.equal(advice.selectedGpu(repository,qwen,{...scenario,context:32768,active:4}).matches,false);
    });
    await t.test('weight-only, MoE, publisher and unsupported sharding stay in evidence scope',()=>{
      const encoder=advice.selectedGpu(repository,model('BAAI/bge-m3'),scenario);
      assert.ok(encoder.configurations.some(p=>p.basis==='weight-capacity'));
      assert.equal(encoder.matches,false);
      const moe=advice.selectedGpu(repository,model('Qwen/Qwen3-30B-A3B'),scenario);
      assert.ok(moe.configurations.length);
      assert.ok(moe.configurations.every(p=>p.bytes.weights/2**30>15));
      const publisher={...scenario,gpu:'nvidia-h200-sxm',count:8,context:8192,active:4};
      assert.equal(advice.selectedGpu(repository,model('tencent/Hy4-flash'),publisher).matches,true);
      for(const changes of [{context:4096},{active:1},{count:4},{gpu:scenario.gpu}])
        assert.equal(advice.selectedGpu(repository,model('tencent/Hy4-flash'),{...publisher,...changes}).matches,false);
      assert.equal(advice.selectedGpu(repository,qwen,{...scenario,context:2097152}).matches,false);
      const bad=structuredClone(repository); const geometry=bad.modelProfiles.find(p=>p.modelVersionId===qwen.id).gpuMemory;
      geometry.kvHeads=3;
      assert.ok(advice.selectedGpu(bad,qwen,{...scenario,count:8}).configurations.every(p=>p.engine==='llama.cpp / CUDA'), 'native incompatible KV partition is excluded');
      const k2=model('inclusionAI/K2-Horizon');
      if(k2) assert.equal(advice.selectedGpu(repository,k2,{...scenario,count:8}).matches,false);
    });
    await t.test('URL round trip retains unrelated filters and validates untrusted input',()=>{
      const start=new URL('https://example.test/guides/llm/?model='+qwen.id+'&panel=infrastructure&s_model-catalog=%7B%22q%22%3A%22Qwen%22%7D');
      assert.equal(parseScenarioInteger('۳۲٬۷۶۸',2097152),32768);
      assert.equal(parseScenarioInteger('٤',128),4);
      assert.equal(parseScenarioInteger('32.768',2097152),32768);
      assert.equal(parseScenarioInteger('3.5',128),undefined);
      assert.equal(parseScenarioInteger('-1',128),undefined);
      assert.equal(parseScenarioInteger('129',128),undefined);
      assert.equal(findNamedGpu('RTX3060',catalogGpus)?.id,'nvidia-rtx3060');
      assert.equal(findNamedGpu('NVIDIA GeForce RTX 4090',catalogGpus)?.id,'nvidia-rtx4090');
      assert.equal(findNamedGpu('H100',catalogGpus),undefined);
      assert.equal(findNamedGpu('A100 PCIe',catalogGpus),undefined);
      assert.equal(serverProfileForGpu('nvidia-rtx3060'),undefined);
      assert.equal(serverProfileForGpu('nvidia-h200-sxm'),undefined);
      assert.equal(serverProfileForGpu('nvidia-rtx4090'),'rtx-4090');
      const url=gpuScenarioUrl(start,{...scenario,count:2,context:32768,active:4});
      assert.deepEqual(readGpuScenario(url.searchParams,catalogGpus),{...scenario,count:2,context:32768,active:4});
      const cleared=gpuScenarioUrl(url,{gpu:''});
      assert.ok(cleared.searchParams.has('s_model-catalog'));
      assert.equal(cleared.searchParams.get('panel'),'infrastructure');
      assert.equal(readGpuScenario(new URLSearchParams('llm-context=-1&llm-active=Infinity&llm-count=3&llm-gpu=invalid'),catalogGpus).context,4096);
    });
  } finally {await server.close();}
});
