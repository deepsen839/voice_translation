from __future__ import annotations
import asyncio, json, logging, os, time
from contextlib import asynccontextmanager
from urllib.parse import urlencode
import websockets
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from . import config
from .pipeline import pipeline

logging.basicConfig(level=logging.INFO)
log = logging.getLogger('bhashabridge')

@asynccontextmanager
async def lifespan(app):
    pipeline.load()
    yield

app = FastAPI(title='BhashaBridge · Deepgram Hybrid', version='3.0.0', lifespan=lifespan)
app.mount('/static', StaticFiles(directory='app/static'), name='static')

@app.get('/', response_class=HTMLResponse)
async def index():
    return open('app/static/index.html', encoding='utf8').read()

@app.get('/health')
async def health():
    return {'status':'ok', 'asr_provider':'Deepgram', 'asr_model':config.DEEPGRAM_MODEL,
            'language':'multi',
            'translation_provider':'Groq', 'translation_model':config.GROQ_MODEL,
            'tts':'local Piper (optional)', 'deepgram_key_configured':bool(config.DEEPGRAM_API_KEY),
            'groq_key_configured':bool(config.GROQ_API_KEY),
            'region':config.DEEPGRAM_REGION, 'audio_sample_rate':config.SAMPLE_RATE,
            'full_duplex':True, 'barge_in':'browser VAD + server generation invalidation'}

@app.websocket('/ws/audio')
async def audio_stream(client: WebSocket):
    await client.accept()
    if not config.DEEPGRAM_API_KEY:
        await client.send_json({'type':'error','message':'DEEPGRAM_API_KEY is not configured on the server.'})
        await client.close(code=1011)
        return

    generation = 0
    final_segments: list[str] = []
    language_word_counts = {'hi': 0, 'en': 0}
    closed = asyncio.Event()
    send_lock = asyncio.Lock()
    translation_task: asyncio.Task | None = None

    async def send(payload):
        async with send_lock:
            if not closed.is_set():
                await client.send_json(payload)

    headers = {'Authorization': f'Token {config.DEEPGRAM_API_KEY}'}
    dg_url = config.deepgram_ws_url()
    log.info('Opening Deepgram stream model=%s region=%s sample_rate=%s', config.DEEPGRAM_MODEL, config.DEEPGRAM_REGION, config.SAMPLE_RATE)
    audio_frames = 0
    audio_bytes = 0
    try:
        async with websockets.connect(dg_url, extra_headers=headers,
                                      ping_interval=20, ping_timeout=20, max_size=8_000_000,
                                      open_timeout=20) as dg:
            await send({'type':'ready','message':'Deepgram connected · Hindi + English · Groq translation and local voice'})

            async def browser_to_deepgram():
                nonlocal generation, translation_task, audio_frames, audio_bytes
                try:
                    while True:
                        message = await client.receive()
                        if message.get('type') == 'websocket.disconnect':
                            break
                        if message.get('text'):
                            try: command = json.loads(message['text'])
                            except ValueError: continue
                            action = command.get('action')
                            if action == 'barge_in':
                                generation += 1
                                final_segments.clear()
                                language_word_counts.update({'hi': 0, 'en': 0})
                                if translation_task and not translation_task.done():
                                    translation_task.cancel()
                                await send({'type':'barge_in_ack','generation':generation})
                            elif action == 'ping':
                                await send({'type':'pong'})
                            continue
                        pcm = message.get('bytes')
                        if pcm:
                            if len(pcm) % 2:
                                await send({'type':'error','message':'Expected signed PCM16 audio frames.'})
                                continue
                            await dg.send(pcm)
                            audio_frames += 1
                            audio_bytes += len(pcm)
                            if audio_frames == 1 or audio_frames % 100 == 0:
                                log.info('Audio forwarded to Deepgram: frames=%d bytes=%d', audio_frames, audio_bytes)
                except WebSocketDisconnect:
                    pass
                finally:
                    closed.set()

            async def deepgram_to_browser():
                nonlocal translation_task
                try:
                    async for raw in dg:
                        if closed.is_set(): break
                        try: event = json.loads(raw)
                        except (TypeError, ValueError): continue
                        kind = event.get('type')
                        if kind == 'Results':
                            channel = event.get('channel') or {}
                            alternatives = channel.get('alternatives') or []
                            alt = alternatives[0] if alternatives else {}
                            transcript = (alt.get('transcript') or '').strip()
                            if not transcript: continue
                            words = alt.get('words') or []
                            langs = {}
                            for word in words:
                                language = (word.get('language') or '').lower()
                                if language.startswith('hi'):
                                    langs['hi'] = langs.get('hi', 0) + 1
                                    language_word_counts['hi'] += 1
                                elif language.startswith('en'):
                                    langs['en'] = langs.get('en', 0) + 1
                                    language_word_counts['en'] += 1
                            await send({'type':'interim' if not event.get('is_final') else 'partial_final',
                                        'transcript':transcript, 'languages':event.get('languages') or list(langs),
                                        'generation':generation})
                            if event.get('is_final'):
                                final_segments.append(transcript)
                            if event.get('speech_final'):
                                utterance = ' '.join(final_segments).strip() or transcript
                                final_segments.clear()
                                source_lang = ('hi' if language_word_counts['hi'] > language_word_counts['en'] else 'en') if sum(language_word_counts.values()) else 'auto'
                                language_word_counts.update({'hi': 0, 'en': 0})
                                if utterance:
                                    current_generation = generation
                                    started = time.perf_counter()
                                    try:
                                        result = await asyncio.to_thread(pipeline.translate, utterance, source_lang)
                                    except Exception as exc:
                                        log.exception('Groq translation failed')
                                        await send({'type':'error','message':f'Groq translation failed: {type(exc).__name__}: {exc}'})
                                        continue
                                    if result and current_generation == generation:
                                        await send({'type':'translation','source_text':result.source_text,
                                            'translated_text':result.translated_text,'source_language':result.source_language,
                                            'target_language':result.target_language,'translation_ms':round(result.translation_ms,1),
                                            'server_turn_ms':round((time.perf_counter()-started)*1000,1),
                                            'deepgram_request_id':event.get('metadata',{}).get('request_id'),
                                            'generation':current_generation})
                        elif kind == 'SpeechStarted':
                            await send({'type':'speech_started'})
                        elif kind == 'UtteranceEnd':
                            await send({'type':'utterance_end'})
                except websockets.ConnectionClosed as exc:
                    log.warning('Deepgram websocket closed: %s', exc)
                    await send({'type':'error','message':'Deepgram stream closed. Restart listening to reconnect.'})
                finally:
                    closed.set()

            tasks = [asyncio.create_task(browser_to_deepgram()), asyncio.create_task(deepgram_to_browser())]
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            closed.set()
            for task in pending: task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
    except Exception as exc:
        log.exception('Could not establish/process Deepgram stream')
        detail = str(exc)[:500] or repr(exc)
        await send({'type':'error','message':f'Deepgram connection failed ({type(exc).__name__}): {detail}'})
    finally:
        closed.set()
        try: await client.close()
        except Exception: pass

@app.post('/api/tts')
async def tts(payload: dict):
    text = str(payload.get('text','')).strip()
    lang = str(payload.get('language','English'))
    if not text or len(text) > 1500:
        return Response('Text required (max 1500 chars)', status_code=400)
    try:
        audio = await asyncio.to_thread(pipeline.synthesize, text, lang)
        return Response(audio, media_type='audio/wav')
    except FileNotFoundError as exc:
        return Response(str(exc), status_code=503)
    except Exception as exc:
        log.exception('TTS failed')
        return Response(f'Local TTS failed: {type(exc).__name__}', status_code=500)
