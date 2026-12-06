"""Disposable browser-test server seeded with an actual, explicitly recorded sample."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.main import create_app

if __name__ == '__main__':
    with TemporaryDirectory(prefix='market-browser-') as directory:
        app=create_app(Path(directory)/'browser.sqlite3',live=False)
        for line in Path('docs/evidence/yahoo-recording.jsonl').read_text().splitlines():
            record=json.loads(line)
            app.state.store.ingest(record['message'],record['receipt_ms'])
        uvicorn.run(app,host='127.0.0.1',port=8000)
