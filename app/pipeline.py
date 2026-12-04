"""Groq translation and optional local Piper TTS."""
from __future__ import annotations
import os, subprocess, tempfile, time
from dataclasses import dataclass
from typing import Optional
import httpx
from . import config

@dataclass
class TranslationResult:
    source_text: str
    translated_text: str
    source_language: str
    target_language: str
    translation_ms: float

class VoicePipeline:
    def __init__(self):
        self._client=httpx.Client(timeout=httpx.Timeout(35.0,connect=10.0))
    def load(self): return self
    @staticmethod
    def _language(source_language, text):
        v=(source_language or '').lower()
        if v.startswith('hi') or v=='hindi': return 'hi'
        if v.startswith('en') or v=='english': return 'en'
        dev=sum('\u0900' <= c <= '\u097f' for c in text)
        lat=sum('a' <= c.lower() <= 'z' for c in text)
        return 'hi' if dev>lat else 'en'
    def translate(self,text,source_language)->Optional[TranslationResult]:
        text=(text or '').strip()
        if not text: return None
        if not config.GROQ_API_KEY: raise RuntimeError('GROQ_API_KEY is not configured on the server.')
        lang=self._language(source_language,text)
        source,target=('Hindi','English') if lang=='hi' else ('English','Hindi')
        prompt=(f"Translate the user text from {source} into natural, faithful {target}. "
                'Preserve meaning, names, numbers, tone and intent. Do not answer questions or add explanations. '
                'Return only the translated text in the target script.')
        started=time.perf_counter()
        resp=self._client.post(config.GROQ_CHAT_COMPLETIONS_URL,
            headers={'Authorization':f'Bearer {config.GROQ_API_KEY}','Content-Type':'application/json'},
            json={'model':config.GROQ_MODEL,'messages':[{'role':'system','content':prompt},
                  {'role':'user','content':text}],'temperature':0.1,'max_tokens':512})
        if resp.is_error: raise RuntimeError(f'Groq API returned HTTP {resp.status_code}: {resp.text[:800]}')
        data=resp.json(); translated=(data.get('choices',[{}])[0].get('message',{}).get('content') or '').strip()
        if not translated: raise RuntimeError('Groq returned an empty translation.')
        return TranslationResult(text,translated,source,target,(time.perf_counter()-started)*1000)
    def synthesize(self,text,language):
        model=config.PIPER_HI_MODEL if language.lower().startswith('h') else config.PIPER_EN_MODEL
        if not os.path.isfile(model): raise FileNotFoundError(f'Piper voice not installed: {model}')
        with tempfile.NamedTemporaryFile(suffix='.wav') as out:
            subprocess.run(['python','-m','piper','--model',model,'--output_file',out.name],input=text,
                           text=True,check=True,capture_output=True,timeout=45)
            out.seek(0); return out.read()
pipeline=VoicePipeline()
