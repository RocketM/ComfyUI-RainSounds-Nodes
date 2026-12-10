"""Read the plugin's bundled tables independently of ComfyUI's working directory."""
import gzip
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def load_json(relative_path):
    path = ROOT / relative_path
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt', encoding='utf-8') as stream:
        return json.load(stream)
