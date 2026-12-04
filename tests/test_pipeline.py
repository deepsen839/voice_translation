from app.pipeline import VoicePipeline

def test_language_script_fallback():
    assert VoicePipeline._language('', 'नमस्ते दुनिया') == 'hi'
    assert VoicePipeline._language('', 'hello world') == 'en'

def test_explicit_language():
    assert VoicePipeline._language('hi', 'hello') == 'hi'
    assert VoicePipeline._language('en', 'नमस्ते') == 'en'
