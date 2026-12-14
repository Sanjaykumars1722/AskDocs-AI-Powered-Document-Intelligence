"""Tests for audio transcription, speech metrics, and OpenCV video framing analysis."""

import math
import struct
import wave
from pathlib import Path

import cv2
import numpy as np

from app.speech.metrics import compute_speech_metrics
from app.speech.transcriber import transcribe_audio
from app.vision.video_processor import analyze_interview_video


def _create_test_wav_with_pause(path: Path, sample_rate: int = 8000) -> None:
    """Create a 4-second WAV file: 1.5s tone, 1.0s silence pause, 1.5s tone."""
    frames = bytearray()
    # 1.5s tone
    for i in range(int(sample_rate * 1.5)):
        val = int(12000 * math.sin(2 * math.pi * 440 * i / sample_rate))
        frames.extend(struct.pack("<h", val))
    # 1.0s silence
    frames.extend(b"\x00\x00" * sample_rate)
    # 1.5s tone
    for i in range(int(sample_rate * 1.5)):
        val = int(12000 * math.sin(2 * math.pi * 440 * i / sample_rate))
        frames.extend(struct.pack("<h", val))

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))


def test_audio_transcription_mock_mode(isolated_env: Path, tmp_path: Path):
    wav_path = tmp_path / "sample.wav"
    _create_test_wav_with_pause(wav_path)

    result = transcribe_audio(wav_path)
    assert result["mode"] == "mock"
    assert result["duration_seconds"] == 4.0
    assert len(result["transcript"]) > 20


def test_speech_metrics_calculation(tmp_path: Path):
    wav_path = tmp_path / "speech_pause.wav"
    _create_test_wav_with_pause(wav_path)

    transcript = (
        "Um, in my last backend project I, like, optimized the database index "
        "which basically cut query latency in half for our API users."
    )
    metrics = compute_speech_metrics(
        transcript=transcript,
        duration_seconds=10.0,
        audio_path=wav_path,
    )

    assert metrics["word_count"] == 23
    assert metrics["words_per_minute"] == 138.0
    assert metrics["pace_label"] == "Balanced / Optimal"
    assert metrics["pause_count"] >= 1
    assert metrics["estimated_pause_seconds"] >= 0.8
    assert metrics["filler_word_count"] == 3  # um, like, basically
    assert metrics["filler_words_breakdown"]["um"] == 1
    assert metrics["filler_words_breakdown"]["like"] == 1
    assert metrics["filler_words_breakdown"]["basically"] == 1
    assert 0 < metrics["fluency_score"] <= 100
    assert len(metrics["pronunciation_feedback"]) >= 1


def test_video_analysis_handles_synthetic_video(tmp_path: Path):
    video_path = tmp_path / "test_cam.avi"
    fourcc = cv2.VideoWriter_fourcc(*"MJPG")
    writer = cv2.VideoWriter(str(video_path), fourcc, 10.0, (320, 240))
    frame = np.full((240, 320, 3), 200, dtype=np.uint8)
    for _ in range(15):
        writer.write(frame)
    writer.release()

    result = analyze_interview_video(video_path, max_frames=5)
    assert result["video_analyzed"] is True
    assert result["frames_sampled"] >= 1
    assert "do NOT measure actual emotions" in result["limitations_notice"]
