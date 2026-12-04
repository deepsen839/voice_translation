import os
SAMPLE_RATE=int(os.getenv('SAMPLE_RATE','16000'))
DEEPGRAM_API_KEY=os.getenv('DEEPGRAM_API_KEY','').strip()
DEEPGRAM_MODEL=os.getenv('DEEPGRAM_MODEL','nova-3')
DEEPGRAM_REGION=os.getenv('DEEPGRAM_REGION','global').lower()
DEEPGRAM_ENDPOINTING_MS=int(os.getenv('DEEPGRAM_ENDPOINTING_MS','350'))
DEEPGRAM_UTTERANCE_END_MS=max(1000,int(os.getenv('DEEPGRAM_UTTERANCE_END_MS','1200')))
GROQ_API_KEY=os.getenv('GROQ_API_KEY','').strip()
GROQ_MODEL=os.getenv('GROQ_MODEL','openai/gpt-oss-20b')
GROQ_CHAT_COMPLETIONS_URL=os.getenv('GROQ_CHAT_COMPLETIONS_URL','https://api.groq.com/openai/v1/chat/completions')
PIPER_HI_MODEL=os.getenv('PIPER_HI_MODEL','/models/piper/hi_IN-pratham-medium.onnx')
PIPER_EN_MODEL=os.getenv('PIPER_EN_MODEL','/models/piper/en_US-lessac-medium.onnx')
def deepgram_ws_url():
    base='wss://api.deepgram.com/v1/listen'
    if DEEPGRAM_REGION in {'in','india'}: base='wss://api.in.deepgram.com/v1/listen'
    elif DEEPGRAM_REGION in {'eu','europe'}: base='wss://api.eu.deepgram.com/v1/listen'
    from urllib.parse import urlencode
    params=[('model',DEEPGRAM_MODEL),('language','multi'),('encoding','linear16'),('sample_rate',str(SAMPLE_RATE)),
      ('channels','1'),('interim_results','true'),('smart_format','true'),('endpointing',str(DEEPGRAM_ENDPOINTING_MS)),
      ('utterance_end_ms',str(DEEPGRAM_UTTERANCE_END_MS)),('vad_events','true')]
    return base+'?'+urlencode(params)
