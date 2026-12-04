from app import config

def test_deepgram_url_has_multilingual_pcm16():
    url=config.deepgram_ws_url()
    assert 'language=multi' in url and 'encoding=linear16' in url and 'sample_rate=16000' in url

def test_groq_defaults():
    assert config.GROQ_CHAT_COMPLETIONS_URL.startswith('https://')
    assert config.GROQ_MODEL
