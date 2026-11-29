"""TEST ONLY Uvicorn factory. Never use for real model demonstrations or deployment."""
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.api.app import create_app,Settings
from test_inference_api import FakeDetector


def create_fake_app():
    print('SYNTHETIC TEST SERVER: fake model; no real detection performance.',flush=True)
    return create_app(Settings(Path(os.environ['THERMA_TEST_CHECKPOINT'])),model_loader=lambda path:FakeDetector())
