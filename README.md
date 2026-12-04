# BhashaBridge — Deepgram + Groq + Piper

Dockerized Hindi ↔ English speech translation.

- **Deepgram Nova-3**: streaming speech recognition.
- **Groq**: translates finalized utterances through its OpenAI-compatible chat completions API.
- **Piper (optional)**: local Hindi/English text-to-speech.
- **FastAPI/WebSockets**: streams mono PCM16 audio from browser to Deepgram.
- **Browser JavaScript**: mic meter, transcript, translation, playback, and barge-in.

Translation is utterance-level: interim transcripts stream live, then Groq translates when Deepgram finalizes a phrase. This is not word-by-word simultaneous translation.

## Requirements

Docker + Compose, Deepgram API key, Groq API key, and a modern browser. No local GPU required. Use localhost or HTTPS for microphone access.

## Setup

```bash
cp .env.example .env
```

Edit `.env` and set `DEEPGRAM_API_KEY` and `GROQ_API_KEY`. Keep keys server-side; never place them in frontend JavaScript. The default is `openai/gpt-oss-20b`, a currently listed Groq production model. You can change `GROQ_MODEL` to another chat model enabled for your account.

```bash
docker compose build --no-cache
docker compose up -d
docker compose logs -f bhashabridge
```

Open http://localhost:8000 and check `curl http://localhost:8000/health`.

## Optional Piper voice download

Text translation works without voice files. For local spoken output, download optional Piper models into the named volume:

```bash
docker compose run --rm --no-deps -v bhashabridge_piper-voices:/models/piper bhashabridge python scripts/download_models.py
docker compose restart
```

If the volume name differs, check `docker volume ls` and use the actual volume name.

## Use

1. Start listening and allow microphone access.
2. Speak English or Hindi.
3. Watch the live transcript.
4. When the utterance is finalized, Groq returns the translation.
5. Enable Speak translation when Piper voices are installed.
6. Interrupt playback using the Interrupt button or by speaking during playback.

## Endpoints

- `GET /` browser UI
- `GET /health` service configuration status (not a credential validity check)
- `WS /ws/audio` PCM16 audio stream and JSON events
- `POST /api/tts` local Piper WAV output

## Data flow and privacy

Microphone audio is sent over secure WebSocket to Deepgram. Recognized text is sent over HTTPS to Groq for translation. API keys remain in backend environment variables. No audio recording is saved by default. Do not send sensitive conversations unless your provider and privacy requirements allow it.

## Troubleshooting

- **Missing API key**: check `.env`, then `docker compose up -d --force-recreate`.
- **Deepgram connection failure**: verify key, project/model access and region. Keep `global` unless your project is provisioned elsewhere.
- **Groq 401**: verify API key. **429**: check rate limits/usage and model access.
- **No mic activity**: grant browser permission; use localhost or HTTPS; inspect browser console.
- **No voice**: download Piper files or disable Speak translation.

## Limitations

Hindi and English are the target languages. Detection uses Deepgram word-level language tags with a Devanagari/Latin script fallback. Latency depends on network, speech endpointing, provider queues, and model availability. Browser interruption stops current playback and invalidates the current generation; it is not full acoustic echo cancellation. Live provider credentials and real microphone testing are not included.
