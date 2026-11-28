"""Apply the reviewed November 18 runtime/model update from pinned public sources."""
from pathlib import Path
from copy import deepcopy
import hashlib
import json
from llm_repository import load_repository, write_repository

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/llm'
SOURCES = DATA / 'sources/tables-2026-11-18'
DATE = '2026-11-18'


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


r = load_repository(DATA / 'v0.3.0/repository.json')
bindings = read(DATA / 'locales/record-bindings.json')
texts = {lang: read(DATA / ('locales/records.' + lang + '.json')) for lang in ['fa', 'en', 'es']}


def upsert(collection, item):
    previous = next((i for i, row in enumerate(r[collection]) if row['id'] == item['id']), None)
    if previous is None:
        r[collection].append(item)
    else:
        r[collection][previous] = item
    return item


def tr(collection, item, path, fa, en, es):
    target = item
    parts = path.split('/')
    for part in parts[:-1]:
        target = target[int(part)] if isinstance(target, list) else target[part]
    if isinstance(target, list):
        target[int(parts[-1])] = fa
    else:
        target[parts[-1]] = fa
    entity = 'repository.' + collection + '/' + item['id']
    message = 'atlas1118.' + hashlib.sha256((entity + '/' + path).encode()).hexdigest()[:14]
    bindings.setdefault(entity, {})[path] = message
    for lang, value in zip(['fa', 'en', 'es'], [fa, en, es]):
        texts[lang][message] = value


def evidence(key, url, title, organization, locator, revision=None):
    eid = 'evidence:atlas1118-' + key
    row = dict(id=eid, url=url, title=title, organization=organization, accessedOn=DATE,
               locator=locator, kind='documented-specification', sourceKind='primary',
               scope=title, limitations=[], presentationNotes=[])
    if revision:
        row['versionRevisionOrCommit'] = revision
    upsert('evidence', row)
    return eid


def known(value, eid, unit=None):
    return dict(state='known', value=value, evidenceIds=[eid], **({'unit': unit} if unit else {}))


def runtime(source, product, slug, name, organization, description, backend, caveat):
    meta = read(SOURCES / ('release-' + source + '.json'))
    version = meta['tag_name']
    eid = evidence(slug, meta['html_url'], name + ' ' + version + ' release', organization,
                   'Release notes and release-channel metadata', version)
    license_url = 'https://github.com/' + {'vllm': 'vllm-project/vllm', 'ollama': 'ollama/ollama', 'llama': 'ggml-org/llama.cpp'}[product] + '/blob/' + version + '/LICENSE'
    lid = evidence(slug + '-license', license_url, name + ' code license', organization, 'LICENSE', version)
    product_id = 'software-product:' + ('llama-cpp' if product == 'llama' else product)
    template = next(row for row in r['softwareReleases'] if row['productId'] == product_id)
    row = deepcopy(template)
    row.update(id='software-release:' + slug, version=version, releasedOn=meta['published_at'][:10],
               lastReviewedOn=DATE, releaseChannel='prerelease' if meta['prerelease'] else 'stable',
               isLatest=False, evidenceIds=[eid, lid],
               license=dict(name=known('Apache-2.0' if product == 'vllm' else 'MIT', lid),
                            url=known(license_url, lid), commercialUse=known('allowed', lid), restrictions=[], evidenceIds=[lid]),
               targetScenario=known('', eid), backendSummary=known('', eid))
    # A copied historical row must not leak its backend-specific claims.
    row.pop('documentedBackends', None)
    upsert('softwareReleases', row)
    tr('softwareReleases', row, 'targetScenario/value', *description)
    tr('softwareReleases', row, 'backendSummary/value', *backend)
    tr('softwareReleases', row, 'selectionCaveat', *caveat)
    if row.get('offlineOperation', {}).get('note'):
        inherited = bindings.get('repository.softwareReleases/' + template['id'], {}).get('offlineOperation/note')
        if inherited:
            tr('softwareReleases', row, 'offlineOperation/note', *[texts[lang][inherited] for lang in ['fa', 'en', 'es']])
        else:
            row['offlineOperation'].pop('note')
    return row, eid


vllm, vllm_eid = runtime('vllm034', 'vllm', 'vllm-v0-34-0', 'vLLM', 'vLLM project',
    ('نسخهٔ پایدار برای Mistral Large 4، MiniMax-M3.1-Flash و Nemotron Transcribe',
     'Stable support for Mistral Large 4, MiniMax-M3.1-Flash and Nemotron Transcribe',
     'Soporte estable para Mistral Large 4, MiniMax-M3.1-Flash y Nemotron Transcribe'),
    ('Model Runner V2 تنها مسیر GPU است. در CUDA و ROCm، ظرفیت KV cache به‌طور پیش‌فرض از حافظهٔ آزاد پس از ضبط گراف و warmup تعیین می‌شود.',
     'Model Runner V2 is the only GPU runner. On CUDA and ROCm, KV cache capacity defaults to memory free after graph capture and warmup.',
     'Model Runner V2 es el único ejecutor GPU. En CUDA y ROCm, la capacidad KV se determina por defecto a partir de la memoria libre tras capturar el grafo y el calentamiento.'),
    ('ظرفیت کش به مدل و اجرای warmup وابسته است؛ این تغییر ضریب ثابتی برای افزایش سرعت یا کاهش حافظه ایجاد نمی‌کند.',
     'Cache capacity depends on the model and warmup; this change supplies no fixed speed multiplier or memory reduction.',
     'La capacidad depende del modelo y del calentamiento; este cambio no aporta un multiplicador fijo de velocidad ni una reducción fija de memoria.'))
vllm['documentedBackends'] = ['CUDA', 'ROCm']

ollama, _ = runtime('ollama4016', 'ollama', 'ollama-v0-40-16', 'Ollama', 'Ollama',
    ('اصلاح Responses API و حافظهٔ Qwen3.8 Flash Next روی Apple Silicon',
     'Responses API fix and Qwen3.8 Flash Next memory on Apple Silicon',
     'Corrección de Responses API y memoria de Qwen3.8 Flash Next en Apple Silicon'),
    ('مسیر /v1/responses گزینهٔ truncation را رعایت می‌کند و دیگر به‌طور پیش‌فرض ورودی را بی‌صدا کوتاه نمی‌کند. مصرف حافظهٔ Qwen3.8 Flash Next روی Apple Silicon حدود ۲۷ GiB کمتر شده است.',
     '/v1/responses respects truncation and no longer silently truncates by default. Qwen3.8 Flash Next uses about 27 GiB less memory on Apple Silicon.',
     '/v1/responses respeta truncation y ya no recorta silenciosamente por defecto. Qwen3.8 Flash Next consume unos 27 GiB menos en Apple Silicon.'),
    ('کاهش حافظه به همین مدل و مسیر Apple Silicon مربوط است و از برآورد عمومی VRAM کم نمی‌شود.',
     'The memory reduction is specific to this model and Apple Silicon route; it is not deducted from generic VRAM estimates.',
     'La reducción corresponde a este modelo y a Apple Silicon; no se descuenta de la estimación general de VRAM.'))
ollama['documentedBackends'] = ['Ollama runtime', 'MLX']

runtime('llama080', 'llama', 'llama-cpp-v0-8-0', 'llama.cpp', 'ggml-org',
    ('نسخهٔ پایدار 0.8.0؛ گسترش mtmd و رابط‌های صوتی', 'Stable 0.8.0: expanded mtmd and audio interfaces', 'Versión estable 0.8.0: ampliación de mtmd e interfaces de audio'),
    ('خانوادهٔ LFM3، رابط صوتی آزمایشی mtmd، مسیرهای /v1/realtime و /tts و کش SLRU برای expertهای مستقر در RAM اضافه شده‌اند.',
     'Adds LFM3, experimental mtmd audio streaming, /v1/realtime and /tts, and an SLRU cache for RAM-resident experts.',
     'Añade LFM3, audio experimental en mtmd, /v1/realtime y /tts, y caché SLRU para expertos en RAM.'),
    ('ردیف تاریخی پایدار است؛ اصلاح SOLVE_TRI در b12307 جداگانه ثبت شده است.',
     'Historical stable release; the b12307 SOLVE_TRI fix is recorded separately.',
     'Versión estable histórica; la corrección SOLVE_TRI de b12307 se registra por separado.'))
llama, llama_eid = runtime('llama100', 'llama', 'llama-cpp-v1-0-0', 'llama.cpp', 'ggml-org',
    ('نسخهٔ پایدار 1.0.0؛ API تازه، کش MoE و مسیرهای چندوجهی', 'Stable 1.0.0: updated API, MoE cache and multimodal routes', 'Versión estable 1.0.0: API renovada, caché MoE y rutas multimodales'),
    ('API منسوخ حذف و NextN به llama.h منتقل شده است؛ کش KV از نوع FP8، سهم CPU برای کش MoE و پشتیبانی MageVL-Cowork و بینایی Kimi-K3.1 در این نسخه آمده‌اند.',
     'Removes deprecated APIs and promotes NextN to llama.h; includes FP8 KV cache, CPU sharing for the MoE cache, MageVL-Cowork and Kimi-K3.1 vision.',
     'Elimina APIs obsoletas y traslada NextN a llama.h; incluye caché KV FP8, reparto CPU de la caché MoE, MageVL-Cowork y visión Kimi-K3.1.'),
    ('برنامه‌های متصل به API قدیمی به سازگارسازی نیاز دارند؛ پشتیبانی معماری، جای تطبیق فایل وزن و projector را نمی‌گیرد.',
     'Applications using the old API need migration; architecture support does not replace matching weights and projector files.',
     'Las aplicaciones con la API anterior requieren adaptación; el soporte de arquitectura no sustituye la compatibilidad de pesos y projector.'))
runtime('llama12307', 'llama', 'llama-cpp-b12307', 'llama.cpp', 'ggml-org',
    ('رفع خواندن خارج از محدوده در Metal SOLVE_TRI', 'Metal SOLVE_TRI out-of-bounds read fix', 'Corrección de lectura fuera de límites en SOLVE_TRI de Metal'),
    ('کرنل SOLVE_TRI در Metal از خواندن خارج از محدوده جلوگیری می‌کند؛ این اصلاح در پیش‌انتشار b12307 ثبت شده است.',
     'Prevents out-of-bounds reads in the Metal SOLVE_TRI kernel; recorded in prerelease b12307.',
     'Evita lecturas fuera de límites en el kernel SOLVE_TRI de Metal; registrada en la versión preliminar b12307.'),
    ('اصلاح به همین کرنل Metal مربوط است؛ افزایش سرعت عمومی از آن نتیجه نمی‌شود.',
     'This fix concerns the Metal kernel; it establishes no general speed increase.',
     'La corrección corresponde al kernel Metal; no implica una mejora general de velocidad.'))
kimi_vision, _ = runtime('llama12259', 'llama', 'llama-cpp-b12259', 'llama.cpp', 'ggml-org',
    ('Kimi-K3.1؛ مسیر بینایی در mtmd', 'Kimi-K3.1 vision route in mtmd', 'Ruta visual de Kimi-K3.1 en mtmd'),
    ('مسیر بینایی Kimi-K3.1 با اصلاح پیش‌پردازش و projector اضافه شده است؛ ردیف b12180 همچنان فقط مسیر متن را نشان می‌دهد.',
     'Adds Kimi-K3.1 vision with preprocessing and projector fixes; b12180 remains the text-only route.',
     'Añade visión Kimi-K3.1 con correcciones de preprocesado y projector; b12180 sigue siendo la ruta solo texto.'),
    ('آزمون گزارش‌شده برج بینایی را پوشش می‌دهد؛ اجرای سرتاسری مدل کامل در آن آزمون گزارش نشده است.',
     'The reported test covers the vision tower; it does not report an end-to-end run of the complete model.',
     'La prueba publicada cubre la torre visual; no documenta una ejecución completa de extremo a extremo.'))
kimi_pr = evidence('kimi-vision-pr', 'https://github.com/ggml-org/llama.cpp/pull/31980', 'Kimi-K3.1 vision test scope', 'ggml-org', 'Overview: text-model slice and full vision tower')
kimi_vision['evidenceIds'].append(kimi_pr)
for product, stable in [('vllm', vllm), ('ollama', ollama), ('llama-cpp', llama)]:
    latest = read(SOURCES / (('llama' if product == 'llama-cpp' else product) + '-latest.json'))
    assert latest['tag_name'] == stable['version'] and not latest['prerelease']
    for row in r['softwareReleases']:
        if row['productId'] == 'software-product:' + product:
            row['isLatest'] = row['id'] == stable['id']

# Preserve the Mistral model, hardware conditions and other runtime routes.
profile = next(row for row in r['modelProfiles'] if row['modelVersionId'] == 'model:mistral-large-4-1t-a52b')
index = next(i for i, run in enumerate(profile['runGuides']) if run['engine'] == 'vLLM')
run = profile['runGuides'][index]
run.update(href='https://github.com/vllm-project/vllm/releases/tag/v0.34.0',
           softwareReleaseId=vllm['id'], compatibilityScope='model', instructions='docker pull vllm/vllm-openai:v0.34.0')
run['evidenceIds'] = list(dict.fromkeys(run['evidenceIds'] + [vllm_eid]))
profile['evidenceIds'] = list(dict.fromkeys(profile['evidenceIds'] + [vllm_eid]))
tr('modelProfiles', profile, 'runGuides/' + str(index) + '/label',
   'vLLM 0.34.0 — پشتیبانی مستند در نسخهٔ پایدار', 'vLLM 0.34.0 — documented stable support', 'vLLM 0.34.0 — soporte estable documentado')
tr('modelProfiles', profile, 'runGuides/' + str(index) + '/conditions/0',
   'وزن FP8 برای مسیر اصلی و NVFP4 برای Blackwell منتشر شده است؛ پشتیبانی پایدار این مسیر، تأیید اجرای همهٔ کوانتیزه‌ها نیست.',
   'FP8 weights are published for the main route and NVFP4 for Blackwell; stable support for this route does not certify every quantization.',
   'Se publican pesos FP8 para la ruta principal y NVFP4 para Blackwell; el soporte estable de esta ruta no acredita todas las cuantizaciones.')


def model_record(source, slug, family, publisher, name, total, active, kind, inputs, apps, attention, thinking=None):
    meta = read(SOURCES / (source + '-inventory.json'))
    repo, sha = meta['id'], meta['sha']
    card = 'https://huggingface.co/' + repo + '/blob/' + sha + '/README.md'
    eid = evidence(slug + '-card', card, name + ' official model card', publisher, 'Model description; architecture; usage and limitations', sha)
    lid = evidence(slug + '-license', 'https://huggingface.co/' + repo + '/blob/' + sha + '/LICENSE', name + ' license', publisher, 'LICENSE', sha)
    file_eid = evidence(slug + '-files', 'https://huggingface.co/api/models/' + repo + '/revision/' + sha + '?blobs=true', name + ' pinned weight inventory', publisher, 'sha; siblings[].rfilename and size; safetensors', sha)
    if not any(row['id'] == family for row in r['families']):
        upsert('families', dict(id=family, name='LongCat' if source == 'longcat' else 'QVAC', publisher=publisher, evidenceIds=[eid]))
    license_name = 'OpenMDW-1.1' if source == 'transcribe' else 'MIT' if source == 'longcat' else 'Apache-2.0'
    row = upsert('models', dict(id='model:' + slug, familyId=family, exactName=name, publisher=publisher,
        version=sha, aliases=[repo], stage='reasoning' if thinking == 'thinking-only' else 'instruct',
        architecture='dense' if active is None else 'moe', attentionArchitecture=attention,
        totalParametersB=known(total, eid, 'billion-parameters'),
        activeParametersB=known(active, eid, 'billion-parameters') if active is not None else {'state': 'not-applicable'},
        kind=kind, inputModalities=inputs, outputModalities=['text'], applications=apps,
        languages=[dict(language=lang, declared=known(True, eid)) for lang in (meta['cardData'].get('language') or [])],
        persianEvidenceStatus='not-evaluated', declaredContext={'state': 'unknown'}, evaluatedContext={'state': 'not-measured'},
        releaseStatus='available', lastReviewedOn=DATE, accessMode='public-weights', weightAccess='public',
        license=dict(name=known(license_name, lid), url=known('https://huggingface.co/' + repo + '/blob/' + sha + '/LICENSE', lid), commercialUse=known('allowed', lid), restrictions=[], evidenceIds=[lid]),
        evidenceIds=[eid, lid, file_eid]))
    if thinking:
        row['thinkingMode'] = thinking
    config = read(SOURCES / (source + '-config-audit.json'))
    context = config.get('max_position_embeddings', config.get('text_config', {}).get('max_position_embeddings'))
    if context:
        cid = evidence(slug + '-config', 'https://huggingface.co/' + repo + '/blob/' + sha + '/config.json', name + ' configuration', publisher, 'max_position_embeddings or text_config.max_position_embeddings', sha)
        row['configurationContext'] = known(context, cid, 'token')
        row['evidenceIds'].append(cid)
    files = [dict(path=f['rfilename'], url='https://huggingface.co/' + repo + '/resolve/' + sha + '/' + f['rfilename'], bytes=f['size']) for f in meta['siblings'] if f['rfilename'].endswith('.safetensors')]
    assert files and all(f['bytes'] > 0 for f in files)
    native = dict(id='artifact-listing:' + slug + '-bf16', modelVersionId=row['id'], baseModelRepository=repo, baseRevision=sha,
                  publisher=publisher, authority='official', format='safetensors', precision='BF16', variant='BF16',
                  repositoryUrl='https://huggingface.co/' + repo, filesUrl='https://huggingface.co/' + repo + '/tree/' + sha,
                  repositoryRevision=sha, files=files, totalBytes=sum(f['bytes'] for f in files), verifiedOn=DATE, evidenceIds=[file_eid])
    upsert('artifactListings', native)
    p = upsert('modelProfiles', dict(id='model-profile:' + slug, modelVersionId=row['id'], introduction='', roleSummary='',
                                   distinguishingFeatures=[], officialUrl='https://huggingface.co/' + repo, runGuides=[], evidenceIds=[eid]))
    return row, p, native, eid


longcat, lp, la, le = model_record('longcat', 'meituan-longcat-2-5', 'family:longcat', 'Meituan', 'LongCat-2.5', 1600, 48,
    'vision-language', ['text', 'image', 'video'], ['coding-assistant', 'agents-tools', 'document-vision', 'reasoning-analysis'], 'other', 'switchable')
longcat['localExecutionStatus'] = 'requires-validation'
la['runtimeEngines'] = ['SGLang-FluentLLM']
tr('modelProfiles', lp, 'introduction',
   'مدل چندوجهی MoE با ۱٫۶ تریلیون پارامتر کل و حدود ۴۸ میلیارد پارامتر فعال؛ برای کدنویسی و کارهای عامل‌محور طولانی عرضه شده است.',
   'Multimodal MoE with 1.6 trillion total and about 48 billion active parameters, released for coding and long-horizon agent tasks.',
   'MoE multimodal con 1,6 billones de parámetros totales y unos 48 mil millones activos, orientado a programación y agentes de larga duración.')
tr('modelProfiles', lp, 'roleSummary', 'کدنویسی و عامل‌های چندوجهی', 'Coding and multimodal agents', 'Programación y agentes multimodales')
lp['distinguishingFeatures'] = ['']
tr('modelProfiles', lp, 'distinguishingFeatures/0',
   'مسیر مستند W4A4 روی Atlas A2 با شاخهٔ longcat-2.5-npu از SGLang-FluentLLM است.',
   'The documented W4A4 route uses Atlas A2 and the longcat-2.5-npu branch of SGLang-FluentLLM.',
   'La ruta W4A4 documentada usa Atlas A2 y la rama longcat-2.5-npu de SGLang-FluentLLM.')
ne = evidence('longcat-npu', 'https://github.com/meituan-longcat/SGLang-FluentLLM/blob/longcat-2.5-npu/npu_test/ReadMe.md', 'LongCat-2.5 Atlas A2 deployment', 'Meituan', 'Deployment topology; supported hardware; branch and CANN setup', 'longcat-2.5-npu')
lp['runGuides'] = [dict(engine='SGLang-FluentLLM', label='Atlas A2 · longcat-2.5-npu', href='https://github.com/meituan-longcat/SGLang-FluentLLM/blob/longcat-2.5-npu/npu_test/ReadMe.md', conditions=[''], evidenceIds=[ne])]
lp['evidenceIds'].append(ne)
tr('modelProfiles', lp, 'runGuides/0/conditions/0',
   'نمونهٔ ناشر از خوشهٔ ۱۹۴‌کارت Atlas A2 و جداسازی Encoder، Prefill و Decode استفاده می‌کند؛ این مسیر به GPUهای عمومی یا SGLang اصلی تعمیم داده نمی‌شود.',
   'The publisher example uses 194 Atlas A2 cards with separate encoder, prefill and decode stages; it does not establish support on general GPUs or upstream SGLang.',
   'El ejemplo usa 194 tarjetas Atlas A2 y etapas separadas de encoder, prefill y decode; no acredita soporte en GPU generales ni SGLang principal.')

speech, sp, sa, se = model_record('transcribe', 'nvidia-nemotron-3-5-transcribe-30b-a4b', 'family:nemotron', 'NVIDIA',
    'Nemotron-3.5-Transcribe-30B-A4B', 34, 4.3, 'other', ['audio', 'text'], ['text-work', 'structured-extraction'], 'hybrid')
speech['declaredContext'] = known(65536, se, 'token')
speech['releasedOn'] = '2026-10-28'
sa['runtimeEngines'] = ['vLLM', 'Transformers']
tr('modelProfiles', sp, 'introduction',
   'مدل تخصصی رونویسی ضبط و تفکیک گوینده با ۳۴ میلیارد پارامتر کل و حدود ۴٫۳ میلیارد فعال، با احتساب رمزگذار صوت؛ ورودی صوت و متن را به متن تبدیل می‌کند.',
   'Recording transcription and speaker attribution model with 34 billion total and about 4.3 billion active parameters including the audio encoder; audio and text inputs produce text.',
   'Modelo de transcripción de grabaciones y atribución de hablantes: 34 mil millones de parámetros totales y unos 4,3 mil millones activos, incluido el encoder de audio; entradas de audio y texto, salida textual.')
tr('modelProfiles', sp, 'roleSummary', 'رونویسی ضبط و تفکیک گوینده', 'Recording transcription and speaker attribution', 'Transcripción de grabaciones y atribución de hablantes')
sp['distinguishingFeatures'] = ['']
tr('modelProfiles', sp, 'distinguishingFeatures/0',
   'ضبط تا یک ساعت و زمینهٔ ۶۵٬۵۳۶ توکنی؛ اندازهٔ 30B در نام، کل وزن‌های مدل را نشان نمی‌دهد.',
   'Recordings up to one hour and a 65,536-token context; 30B in the name is not the size of all model weights.',
   'Grabaciones de hasta una hora y contexto de 65.536 tokens; 30B en el nombre no representa todos los pesos.')
tr('modelProfiles', sp, 'languageSummary', '۴۰ زبان در کارت مدل آمده‌اند؛ فارسی در این فهرست نیست.', 'The model card lists 40 languages; Persian is not listed.', 'La ficha enumera 40 idiomas; el persa no figura en la lista.')
sp['runGuides'] = [dict(engine='vLLM', label='vLLM 0.34.0', href='https://github.com/vllm-project/vllm/releases/tag/v0.34.0', conditions=[''], softwareReleaseId=vllm['id'], compatibilityScope='model', evidenceIds=[vllm_eid, se])]
tr('modelProfiles', sp, 'runGuides/0/conditions/0',
   'انتشار پایدار 0.34.0 مسیر audio chat و /v1/audio/transcriptions را ثبت می‌کند. مدل برای پردازش ضبط معرفی شده است؛ اجرای جریانی و کیفیت فارسی در این ردیف ثبت نشده‌اند.',
   'Stable 0.34.0 documents audio chat and /v1/audio/transcriptions. The model is released for recordings; this row records neither streaming execution nor Persian quality.',
   'La versión estable 0.34.0 documenta audio chat y /v1/audio/transcriptions. El modelo se presenta para grabaciones; esta fila no registra ejecución en streaming ni calidad en persa.')

bot, bp, ba, be = model_record('botpsy', 'qvac-botpsy-0-8b', 'family:qvac', 'Tether AI Research / QVAC', 'BotPsy-0.8B', 0.8, None,
    'generative', ['text'], ['agents-tools'], 'hybrid', 'thinking-only')
ba['runtimeEngines'] = ['vLLM', 'Transformers']
tr('modelProfiles', bp, 'introduction',
   'مدل متنی کوچک برای فراخوانی ابزار، بر پایهٔ Qwen3.5-0.8B؛ خروجی ابزار را با قالب Qwen3.5 XML تولید می‌کند.',
   'Small text model for tool calling, based on Qwen3.5-0.8B; emits tool calls in Qwen3.5 XML format.',
   'Modelo textual pequeño para invocar herramientas, basado en Qwen3.5-0.8B; produce llamadas en formato XML de Qwen3.5.')
tr('modelProfiles', bp, 'roleSummary', 'فراخوانی ابزار در کارهای سبک', 'Tool calling for lightweight tasks', 'Invocación de herramientas en tareas ligeras')
bp['distinguishingFeatures'] = ['']
tr('modelProfiles', bp, 'distinguishingFeatures/0',
   'قالب پیش‌فرض غیرتفکری است، اما مدل در حالت enable_thinking=True آموزش و ارزیابی شده است.',
   'The template defaults to non-thinking, but training and evaluation use enable_thinking=True.',
   'La plantilla desactiva el razonamiento por defecto, pero entrenamiento y evaluación usan enable_thinking=True.')
tr('modelProfiles', bp, 'languageSummary', 'زبان اصلی آموزش و آزمون انگلیسی است؛ فارسی در ارزیابی گزارش‌شده نیست.', 'English is the main training and test language; Persian is absent from the reported evaluation.', 'El inglés es el idioma principal de entrenamiento y prueba; el persa no aparece en la evaluación publicada.')
gmeta = read(SOURCES / 'botpsy-gguf-inventory.json')
grepo, gsha = gmeta['id'], gmeta['sha']
ge = evidence('botpsy-gguf', 'https://huggingface.co/' + grepo + '/blob/' + gsha + '/README.md', 'BotPsy official GGUF exports and runtime examples', 'QVAC', 'Files; llama.cpp usage; thinking mode', gsha)
for f in gmeta['siblings']:
    if not f['rfilename'].endswith('.gguf'):
        continue
    precision = 'Q4_K_M' if 'q4_k_m' in f['rfilename'] else 'Q8_0' if 'q8_0' in f['rfilename'] else 'BF16'
    upsert('artifactListings', dict(id='artifact-listing:qvac-botpsy-0-8b-gguf-' + precision.lower().replace('_', '-'), modelVersionId=bot['id'],
        baseModelRepository='qvac/BotPsy-0.8B', publisher='QVAC', authority='official', format='gguf', precision=precision, variant=precision,
        repositoryUrl='https://huggingface.co/' + grepo, filesUrl='https://huggingface.co/' + grepo + '/tree/' + gsha, repositoryRevision=gsha,
        files=[dict(path=f['rfilename'], url='https://huggingface.co/' + grepo + '/resolve/' + gsha + '/' + f['rfilename'], bytes=f['size'])],
        totalBytes=f['size'], verifiedOn=DATE, runtimeEngines=['llama.cpp'], evidenceIds=[ge]))
bp['runGuides'] = [
    dict(engine='llama.cpp', label='llama.cpp · official GGUF', href='https://huggingface.co/' + grepo, conditions=[''],
         instructions='llama-server -m botpsy-0.8b-q8_0.gguf --jinja -c 32768 --temp 0.3 --top-p 0.95 --top-k 20 --presence-penalty 1.5 --chat-template-kwargs \'{"enable_thinking": true}\'', evidenceIds=[ge]),
    dict(engine='vLLM', label='vLLM · Qwen3.5 XML tools', href=bp['officialUrl'], conditions=[''],
         instructions='vllm serve qvac/BotPsy-0.8B --language-model-only --enable-auto-tool-choice --tool-call-parser qwen3_xml --reasoning-parser qwen3', evidenceIds=[be])]
for i in range(2):
    tr('modelProfiles', bp, 'runGuides/' + str(i) + '/conditions/0',
       'enable_thinking=True را در chat template فعال کنید و parser ابزار Qwen3.5 XML را نگه دارید؛ مدل برای کارهای کم‌ تا میان‌پیچیدگی عرضه شده است.',
       'Enable enable_thinking=True in the chat template and retain the Qwen3.5 XML tool parser; the model targets low-to-medium complexity tasks.',
       'Active enable_thinking=True en la plantilla y mantenga el parser XML de Qwen3.5; el modelo se orienta a tareas de complejidad baja o media.')

# Task-specific entries prevent audio transcription or a tool model becoming general prose advice.
for model, profile, apps, role in [(longcat, lp, longcat['applications'], 'vision'), (speech, sp, ['text-work'], 'structured-output'), (bot, bp, ['agents-tools'], 'tool-use')]:
    for app in apps:
        u = upsert('modelUseGuidance', dict(id='model-use:' + model['id'][6:] + ':' + app, modelVersionId=model['id'], applicationId=app,
            role=role if app != 'coding-assistant' else 'coding', summary='', description='', distinguishingFeature='', conditions=[], basis='publisher-summary', evidenceIds=profile['evidenceIds']))
        for field, source_field in [('summary', 'roleSummary'), ('description', 'introduction'), ('distinguishingFeature', 'distinguishingFeatures/0')]:
            entity = 'repository.modelProfiles/' + profile['id']
            message = bindings[entity][source_field]
            tr('modelUseGuidance', u, field, *[texts[lang][message] for lang in ['fa', 'en', 'es']])

r['updatedOn'] = DATE
write_repository(DATA / 'v0.3.0/repository.json', r)
write(DATA / 'locales/record-bindings.json', bindings)
for lang, value in texts.items():
    write(DATA / ('locales/records.' + lang + '.json'), value)
manifest = read(DATA / 'v0.3.0/manifest.json')
manifest['asOf'] = DATE
manifest['update20261118'] = dict(models=[longcat['id'], speech['id'], bot['id']], runtimeReleases=6,
    preservedModel='model:mistral-large-4-1t-a52b', sourceDirectory='../sources/tables-2026-11-18')
write(DATA / 'v0.3.0/manifest.json', manifest)
print('Updated 6 runtime releases, existing Mistral route, 3 models and official weight inventories in fa/en/es.')

servers = read(ROOT / 'data/servers/records.json')
hardware_copy = {lang: read(ROOT / ('data/gpu/locales/' + lang + '.json')) for lang in ['en', 'es']}


def h(fa, en, es):
    hardware_copy['en'][fa] = en
    hardware_copy['es'][fa] = es
    return fa


h('نامشخص', 'Not specified', 'No especificada')
h('ملاحظات سرویس ابری', 'Cloud service considerations', 'Consideraciones del servicio en la nube')
h('دسترسی به ظرفیت', 'Capacity access', 'Acceso a la capacidad')
sr755 = dict(id='lenovo-sr755-v5', vendor='Lenovo', model='ThinkSystem SR755 V5', status='current',
    acceleratorForm='pcie-card', heightU=2, depthMm=None, pcieGeneration=6, gpuTopology='unknown',
    maxDoubleWidthGpus=2, maxSingleWidthGpus=2, maxTripleWidthGpus=0, maxGpuPowerW=None,
    cardCooling=[], systemCooling=['air'], validatedGpuIds=[],
    systemType=h('سرور PCIe تک‌سوکت', 'Single-socket PCIe server', 'Servidor PCIe de un socket'),
    cpu=h('یک AMD EPYC 9006؛ تا ۲۵۶ هسته', 'One AMD EPYC 9006; up to 256 cores', 'Un AMD EPYC 9006; hasta 256 núcleos'),
    memory=h('تا 4TB؛ شانزده شیار DDR5 RDIMM / MRDIMM', 'Up to 4 TB; 16 DDR5 RDIMM / MRDIMM slots', 'Hasta 4 TB; 16 ranuras DDR5 RDIMM / MRDIMM'),
    storage=h('تا شانزده E3.S و دو M.2 برای راه‌اندازی', 'Up to 16 E3.S and two boot M.2 drives', 'Hasta 16 E3.S y dos M.2 de arranque'),
    expansion='6 × PCIe Gen6 x16/x8; 2 × OCP 3.0 Gen5 x8', power='1+1 CRPS; Titanium / Platinum',
    acceleratorSummary=h('حداکثر دو کارت دو‌اسلاته یا دو کارت تک‌اسلاته', 'Up to two double-width or two single-width cards', 'Hasta dos tarjetas de doble ancho o dos de ancho simple'),
    topologyNote=h('چیدمان اتصال GPU در دیتاشیت مشخص نشده است.', 'The datasheet does not specify the GPU connection layout.', 'La ficha no especifica la topología de conexión GPU.'),
    bestFor=h('استنتاج و پردازش داده در شاسی 2U تک‌سوکت با توسعهٔ PCIe Gen6.', 'Inference and data processing in a single-socket 2U chassis with PCIe Gen6 expansion.', 'Inferencia y procesamiento de datos en un chasis 2U de un socket con expansión PCIe Gen6.'),
    caution=h('دو کارت، ظرفیت فیزیکی اعلام‌شده است؛ دیتاشیت نام GPUهای تأییدشده یا سقف توان هر کارت را نمی‌دهد.', 'Two cards is the declared physical capacity; the datasheet does not name approved GPUs or a per-card power limit.', 'Dos tarjetas es la capacidad física declarada; la ficha no identifica GPU homologadas ni un límite de potencia por tarjeta.'),
    availabilityNote=h('دیتاشیت رسمی منتشرشده در ۱۰ نوامبر ۲۰۲۶.', 'Official datasheet published November 10, 2026.', 'Ficha oficial publicada el 10 de noviembre de 2026.'),
    sourceLabel='Lenovo Press — ThinkSystem SR755 V5 datasheet', sourceTier='سازنده',
    sourceUrl='https://lenovopress.lenovo.com/datasheet/ds0214-thinksystem-sr755-v5')
nvl8 = dict(id='lenovo-hgx-rubin-nvl8', vendor='Lenovo', model='NVIDIA HGX Rubin NVL8 (7DQLCTO1WW)', status='announced',
    acceleratorForm='integrated', integratedGpuCount=8, heightU=2, depthMm=None, pcieGeneration=6, gpuTopology='baseboard',
    maxDoubleWidthGpus=0, maxSingleWidthGpus=0, maxTripleWidthGpus=0, maxGpuPowerW=None,
    cardCooling=[], systemCooling=['dlc'], validatedGpuIds=[],
    systemType=h('سرور یکپارچهٔ هشت‌GPU', 'Integrated eight-GPU server', 'Servidor integrado de ocho GPU'),
    cpu='2 × Intel Xeon 6776P, 64 cores each',
    memory=h('2TB DDR5-6400؛ قابل پیکربندی تا 4TB', '2 TB DDR5-6400; configurable up to 4 TB', '2 TB DDR5-6400; configurable hasta 4 TB'),
    storage='8 × E1.S NVMe + 2 × M.2', expansion='NVLink 6 / ConnectX-9 / PCIe Gen6',
    power=h('ورودی 54V DC از باس‌بار رک MGX', '54 V DC input from the MGX rack busbar', 'Entrada de 54 V CC desde la barra de alimentación del rack MGX'),
    acceleratorSummary='8 × NVIDIA Rubin',
    topologyNote=h('هشت GPU در سینی HGX؛ اتصال درون‌سامانه‌ای NVLink', 'Eight GPUs per HGX tray; internal NVLink connection', 'Ocho GPU por bandeja HGX; conexión NVLink interna'),
    bestFor=h('زیرساخت Rubin هشت‌GPU با میزبان x86 و خنک‌کاری مایع رک MGX.', 'Eight-GPU Rubin infrastructure with an x86 host and MGX rack liquid cooling.', 'Infraestructura Rubin de ocho GPU con host x86 y refrigeración líquida del rack MGX.'),
    caution=h('شناسهٔ سفارش این سامانه 7DQLCTO1WW است؛ شمار هشت GPU مربوط به هر سرور NVL8 است.', 'The ordering identifier is 7DQLCTO1WW; eight GPUs refers to each NVL8 server.', 'El identificador de pedido es 7DQLCTO1WW; las ocho GPU corresponden a cada servidor NVL8.'),
    availabilityNote=h('راهنمای پیکربندی منتشر شده است؛ تاریخ تحویل عمومی در این سند نیامده است.', 'A configuration guide is published; this document gives no general delivery date.', 'La guía de configuración está publicada; no indica una fecha de entrega general.'),
    sourceLabel='Lenovo Press — HGX Rubin NVL8 product guide', sourceTier='راهنمای فنی سازنده',
    sourceUrl='https://lenovopress.lenovo.com/lp2528-lenovo-nvidia-hgx-rubin-nvl8')
a5x = dict(id='google-cloud-a5x', vendor='Google Cloud', model='A5X (a5x-highgpu-4g-metal)', status='current',
    deploymentKind='cloud',
    acceleratorForm='integrated', integratedGpuCount=4, heightU=None, depthMm=None, pcieGeneration=None, gpuTopology='baseboard',
    maxDoubleWidthGpus=0, maxSingleWidthGpus=0, maxTripleWidthGpus=0, maxGpuPowerW=None,
    cardCooling=[], systemCooling=[], validatedGpuIds=[],
    systemType=h('نمونهٔ ابری bare-metal', 'Bare-metal cloud instance', 'Instancia bare-metal en la nube'),
    cpu='2 × NVIDIA Vera, 88 cores each; 176 physical cores',
    memory='1,440 GB RAM; 1,152 GB HBM4 (4 × 288 GB)', storage='48,000 GiB Local SSD (4 × 12,000 GiB)',
    expansion='8 × ConnectX-9 + 2 × 400 Gbps Titanium NIC',
    power=h('توان برق در مشخصات نمونه درج نشده است.', 'Instance specifications do not state electrical power.', 'Las especificaciones de la instancia no indican potencia eléctrica.'),
    acceleratorSummary=h('چهار Rubin با 288GB HBM4 برای هر GPU', 'Four Rubin GPUs with 288 GB HBM4 each', 'Cuatro GPU Rubin con 288 GB HBM4 cada una'),
    topologyNote=h('دامنهٔ NVLink 6: تا هجده نمونه و ۷۲ GPU', 'NVLink 6 domain: up to 18 instances and 72 GPUs', 'Dominio NVLink 6: hasta 18 instancias y 72 GPU'),
    bestFor=h('آموزش و استنتاج خوشه‌ای Rubin در Google Cloud با رزرو ظرفیت.', 'Clustered Rubin training and inference in Google Cloud through capacity reservations.', 'Entrenamiento e inferencia Rubin en clúster en Google Cloud mediante reservas de capacidad.'),
    caution=h('ظرفیت این ردیف چهار GPU در هر نمونهٔ ابری است؛ عدد ۷۲ به دامنهٔ متشکل از هجده نمونه مربوط می‌شود. دریافت آن از مسیر رزرو سرویس ابری است.', 'This row has four GPUs per cloud instance; 72 is the domain of 18 instances. Access is through cloud capacity reservations.', 'La fila tiene cuatro GPU por instancia; 72 corresponde al dominio de 18 instancias. El acceso requiere reserva de capacidad en la nube.'),
    availabilityNote=h('رزرو از طریق تیم حساب Google Cloud انجام می‌شود؛ SLA معمول Compute Engine شامل A5X نمی‌شود.', 'Reservations are arranged with the Google Cloud account team; the standard Compute Engine SLA does not apply to A5X.', 'Las reservas se gestionan con el equipo de cuenta de Google Cloud; el SLA habitual de Compute Engine no cubre A5X.'),
    sourceLabel='Google Cloud — A5X machine series', sourceTier='سازنده',
    sourceUrl='https://docs.cloud.google.com/compute/docs/accelerator-optimized-machines#a5x_machine_series')
for item in [sr755, nvl8, a5x]:
    index = next((i for i, row in enumerate(servers) if row['id'] == item['id']), None)
    if index is None:
        servers.append(item)
    else:
        servers[index] = item
write(ROOT / 'data/servers/records.json', servers)
write(ROOT / 'data/servers/reviewed.json', dict(iso=DATE, fa='۲۷ آبان ۱۴۰۵', gregorian='18 November 2026'))
for lang, value in hardware_copy.items():
    write(ROOT / ('data/gpu/locales/' + lang + '.json'), value)

updates = read(ROOT / 'content/guides/updates.json')


def announce(uid, guide, kind, target, fa, en, es):
    row = dict(id=uid, guide=guide, date=DATE, kind=kind, target=target,
               copy={lang: dict(title=copy[0], summary=copy[1]) for lang, copy in zip(['fa', 'en', 'es'], [fa, en, es])})
    index = next((i for i, item in enumerate(updates) if item['id'] == uid), None)
    if index is None:
        updates.insert(0, row)
    else:
        updates[index] = row


announce('vllm034', 'llm', 'software', 'vLLM',
    ('vLLM 0.34.0 پایدار', 'پشتیبانی پایدار Mistral Large 4 و Nemotron Transcribe؛ مسیر GPU به V2 منتقل شده و KV پس از warmup اندازه‌گذاری می‌شود.'),
    ('Stable vLLM 0.34.0', 'Stable Mistral Large 4 and Nemotron Transcribe support; GPU execution uses V2 and KV is sized after warmup.'),
    ('vLLM 0.34.0 estable', 'Soporte estable para Mistral Large 4 y Nemotron Transcribe; GPU usa V2 y KV se dimensiona tras el calentamiento.'))
announce('ollama4016', 'llm', 'software', 'Ollama',
    ('Ollama 0.40.16؛ اصلاح API و حافظه', 'رفتار truncation در Responses اصلاح شد و مصرف حافظهٔ Qwen3.8 Flash Next روی Apple Silicon کاهش یافت.'),
    ('Ollama 0.40.16: API and memory fixes', 'Corrected Responses truncation and reduced Qwen3.8 Flash Next memory use on Apple Silicon.'),
    ('Ollama 0.40.16: API y memoria', 'Corregido truncation en Responses y reducido el consumo de Qwen3.8 Flash Next en Apple Silicon.'))
announce('llama100', 'llm', 'software', 'llama.cpp',
    ('llama.cpp 1.0.0 پایدار', 'نسخهٔ جاری 1.0.0، ردیف تاریخی 0.8.0 و مسیرهای نسخه‌مند Metal و بینایی Kimi اضافه شدند.'),
    ('Stable llama.cpp 1.0.0', 'Added current 1.0.0, historical 0.8.0 and versioned Metal and Kimi vision routes.'),
    ('llama.cpp 1.0.0 estable', 'Añadidas la versión actual 1.0.0, la histórica 0.8.0 y rutas versionadas de Metal y visión Kimi.'))
announce('longcat25', 'llm', 'model', longcat['id'],
    ('LongCat-2.5؛ مسیر Atlas A2', 'مدل چندوجهی ۱٫۶ تریلیونی با ۴۸ میلیارد پارامتر فعال و مسیر مستند NPU اضافه شد.'),
    ('LongCat-2.5: Atlas A2 route', 'Added the multimodal 1.6-trillion-parameter model with 48 billion active parameters and its documented NPU route.'),
    ('LongCat-2.5: ruta Atlas A2', 'Añadido el modelo multimodal de 1,6 billones, 48 mil millones activos y ruta NPU documentada.'))
announce('nemo35asr', 'llm', 'model', speech['id'],
    ('Nemotron 3.5 Transcribe برای ضبط صوت', 'رونویسی و تفکیک گوینده با ۳۴ میلیارد پارامتر کل؛ مسیر پایدار vLLM 0.34.0 ثبت شد.'),
    ('Nemotron 3.5 Transcribe for recordings', 'Added transcription and speaker attribution with 34 billion total parameters and stable vLLM 0.34.0 support.'),
    ('Nemotron 3.5 Transcribe para grabaciones', 'Transcripción y atribución de hablantes con 34 mil millones de parámetros totales y soporte vLLM 0.34.0 estable.'))
announce('botpsy08', 'llm', 'model', bot['id'],
    ('BotPsy-0.8B برای فراخوانی ابزار', 'مدل متنی کوچک و GGUF رسمی با شرط فعال‌بودن thinking در راهنمای اجرا اضافه شدند.'),
    ('BotPsy-0.8B for tool calling', 'Added the small text model and official GGUF files, with thinking required in the execution guidance.'),
    ('BotPsy-0.8B para invocar herramientas', 'Añadidos el modelo textual pequeño y GGUF oficiales, con razonamiento activado en la guía de ejecución.'))
announce('servers1118', 'gpu-selection', 'server', sr755['id'],
    ('سه پیکربندی تازه در جدول سرورها', 'Lenovo SR755 V5، سامانهٔ هشت‌GPU Lenovo NVL8 و نمونهٔ ابری چهار‌GPU Google A5X جداگانه ثبت شدند.'),
    ('Three server configurations added', 'Lenovo SR755 V5, eight-GPU Lenovo NVL8 and four-GPU Google A5X cloud instances are recorded separately.'),
    ('Tres configuraciones añadidas', 'Lenovo SR755 V5, Lenovo NVL8 de ocho GPU e instancia Google A5X de cuatro GPU se registran por separado.'))
write(ROOT / 'content/guides/updates.json', updates)
print('Added 3 distinct server configurations and 7 stable-ID announcements with fa/en/es copy.')
