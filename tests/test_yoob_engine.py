import importlib
import sys
from pathlib import Path
from unittest import mock

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

OPTIONAL_MODULES = [
    "azure", "azure.cognitiveservices", "azure.cognitiveservices.speech", "boto3", "pvcheetah", "pvleopard",
    "sherpa_onnx", "torch", "torchaudio", "wenet", "whisper", "amazon_transcribe", "amazon_transcribe.client",
    "amazon_transcribe.handlers", "amazon_transcribe.model", "google", "google.cloud", "google.cloud.speech",
    "huggingface_hub", "ibm_cloud_sdk_core", "ibm_cloud_sdk_core.authenticators", "ibm_watson", "moonshine_voice",
    "paddlespeech", "paddlespeech.cli", "paddlespeech.cli.asr", "pywhispercpp", "pywhispercpp.model", "vosk",
    "nemo", "nemo.collections", "nemo.collections.asr", "nemo.collections.asr.parts",
    "nemo.collections.asr.parts.utils", "nemo.collections.asr.parts.utils.streaming_utils",
]


@pytest.fixture(scope="module")
def engine():
    for name in OPTIONAL_MODULES:
        try:
            importlib.import_module(name)
        except Exception:
            sys.modules[name] = mock.MagicMock()
    return importlib.import_module("engine")


def _response(status_code, payload=None):
    response = mock.Mock(status_code=status_code)
    response.json.return_value = payload or {}
    if status_code >= 400:
        response.raise_for_status.side_effect = RuntimeError(status_code)
    return response


def test_yoob_engine_is_registered(engine):
    assert engine.Engines.YOOB_ASR_PRO.value == "YOOB_ASR_PRO"
    assert engine.Engines.YOOB_ASR_PRO not in engine.StreamingEngines


def test_yoob_engine_transcribes_and_caches(engine, tmp_path):
    audio = tmp_path / "sample.flac"
    audio.write_bytes(b"fLaC")
    x = engine.Engine.create(engine.Engines.YOOB_ASR_PRO, language=engine.Languages.DE, yoob_api_key="test-key")
    with mock.patch.object(x._session, "post", return_value=_response(200, {"text": " Guten Tag "})) as post:
        assert x.transcribe(str(audio)) == "Guten Tag"
        assert x.transcribe(str(audio)) == "Guten Tag"
    assert post.call_count == 1
    kwargs = post.call_args.kwargs
    assert kwargs["headers"] == {"Authorization": "Bearer test-key"}
    assert kwargs["data"] == {"model": "yoob-asr-pro-v1", "language": "de", "response_format": "json"}
    assert (tmp_path / "sample.yoob").read_text() == "Guten Tag"


def test_yoob_engine_retries_rate_limits(engine, tmp_path):
    audio = tmp_path / "sample.flac"
    audio.write_bytes(b"fLaC")
    x = engine.YoobASRProEngine(yoob_api_key="test-key", language=engine.Languages.EN)
    responses = [_response(429), _response(200, {"text": "hello"})]
    with mock.patch.object(x._session, "post", side_effect=responses), mock.patch.object(engine.time, "sleep"):
        assert x.transcribe(str(audio)) == "hello"


def test_yoob_engine_requires_key(engine):
    with pytest.raises(ValueError):
        engine.YoobASRProEngine(yoob_api_key="", language=engine.Languages.EN)
