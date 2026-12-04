"""Download optional Piper Hindi and English voices into /models/piper."""
import os, urllib.request
from pathlib import Path
root=Path(os.getenv('PIPER_DIR','/models/piper')); root.mkdir(parents=True,exist_ok=True)
voices={
 'hi_IN-pratham-medium':'https://huggingface.co/rhasspy/piper-voices/resolve/main/hi/hi_IN/pratham/medium/hi_IN-pratham-medium',
 'en_US-lessac-medium':'https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium'}
for voice,url in voices.items():
 for ext in ('.onnx','.onnx.json'):
  dest=root/(voice+ext)
  if not dest.exists(): print('Downloading',dest.name,flush=True); urllib.request.urlretrieve(url+ext,dest)
print('Optional Piper voice downloads complete.')
