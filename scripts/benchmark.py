"""Benchmark Deepgram multilingual ASR + local MarianMT on 5+ WAV utterances."""
import argparse, asyncio, csv, os, platform, subprocess, time
from pathlib import Path
import httpx
from app import config
from app.pipeline import pipeline

async def run(files, output):
    if len(files) < 5:
        raise SystemExit('Provide at least five WAV files (Hindi, English and mixed Hindi-English).')
    if not config.DEEPGRAM_API_KEY:
        raise SystemExit('Set DEEPGRAM_API_KEY in the environment before benchmarking.')
    base = 'https://api.deepgram.com/v1/listen'
    if config.DEEPGRAM_REGION in {'in','india'}: base = 'https://api.in.deepgram.com/v1/listen'
    elif config.DEEPGRAM_REGION in {'eu','europe'}: base = 'https://api.eu.deepgram.com/v1/listen'
    params = [('model',config.DEEPGRAM_MODEL),('language','multi'),('smart_format','true')]
    headers = {'Authorization':f'Token {config.DEEPGRAM_API_KEY}','Content-Type':'audio/wav'}
    pipeline.load()
    rows=[]
    async with httpx.AsyncClient(timeout=120) as client:
        for path in files:
            wav = subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-f','wav','-acodec','pcm_s16le','-ac','1','-ar','16000','pipe:1'])
            t0=time.perf_counter()
            response=await client.post(base,params=params,headers=headers,content=wav)
            response.raise_for_status()
            asr_ms=(time.perf_counter()-t0)*1000
            data=response.json(); channel=data.get('results',{}).get('channels',[{}])[0]
            alt=(channel.get('alternatives') or [{}])[0]
            transcript=alt.get('transcript','').strip()
            words=alt.get('words') or []
            counts={'hi':0,'en':0}
            for word in words:
                language=(word.get('language') or '').lower()
                if language.startswith('hi'): counts['hi']+=1
                elif language.startswith('en'): counts['en']+=1
            source='hi' if counts['hi']>counts['en'] else 'en'
            t1=time.perf_counter()
            translated=pipeline.translate(transcript,source) if transcript else None
            mt_ms=(time.perf_counter()-t1)*1000
            rows.append({'file':str(path),'source_language':translated.source_language if translated else '',
                'target_language':translated.target_language if translated else '', 'transcript':transcript,
                'translation':translated.translated_text if translated else '', 'deepgram_round_trip_ms':round(asr_ms,1),
                'local_translation_ms':round(mt_ms,1),'asr_plus_translation_ms':round(asr_ms+mt_ms,1),
                'language_word_counts':f"hi:{counts['hi']},en:{counts['en']}"})
            print(f"{path}: cloud ASR {asr_ms:.0f} ms + local MT {mt_ms:.0f} ms | {transcript}")
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    with open(output,'w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    values=[r['asr_plus_translation_ms'] for r in rows]
    print('Platform:',platform.platform());print('CPU:',platform.processor() or 'record output of lscpu')
    print(f'Mean ASR+MT: {sum(values)/len(values):.1f} ms; max: {max(values):.1f} ms')
    print('Saved:',output)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('files',nargs='+');parser.add_argument('--output',default='results/deepgram-benchmark.csv')
    args=parser.parse_args();asyncio.run(run(args.files,args.output))
