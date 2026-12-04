from fastapi.testclient import TestClient
from app.main import app

def test_health():
    with TestClient(app) as client:
        response=client.get('/health')
        assert response.status_code==200
        data=response.json()
        assert data['asr_provider']=='Deepgram'
        assert data['translation_provider']=='Groq'
        assert data['tts']=='local Piper (optional)'

def test_homepage():
    with TestClient(app) as client:
        response=client.get('/')
        assert response.status_code==200
        assert 'BhashaBridge' in response.text
