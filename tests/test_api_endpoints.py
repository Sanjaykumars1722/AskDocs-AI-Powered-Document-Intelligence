"""End-to-end API integration tests for Auth, Documents, RAG Chat, Interview, Dashboard, and Error Handling."""

import io
import math
import struct
import wave


def _register_and_get_headers(client, email: str, name: str = "Test User") -> dict:
    res = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": name, "password": "password123"},
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _make_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(8000)
        samples = b"".join(
            struct.pack("<h", int(8000 * math.sin(2 * math.pi * 300 * i / 8000)))
            for i in range(8000)
        )
        wf.writeframes(samples)
    return buf.getvalue()


def test_auth_and_error_handling(client):
    # Unauthenticated request must return 401
    unauth = client.get("/api/documents")
    assert unauth.status_code == 401

    headers = _register_and_get_headers(client, "alice@example.com", "Alice")

    # Duplicate email returns 409
    dup = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "full_name": "Alice 2", "password": "password123"},
    )
    assert dup.status_code == 409

    # Wrong password returns 401
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds
    good_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "password123"},
    )
    assert good_login.status_code == 200
    assert good_login.json()["user"]["email"] == "alice@example.com"


def test_document_upload_rag_qa_and_user_isolation(client):
    alice_headers = _register_and_get_headers(client, "alice_rag@example.com", "Alice")
    bob_headers = _register_and_get_headers(client, "bob_rag@example.com", "Bob")

    # Invalid file extension rejected with 400
    bad_upload = client.post(
        "/api/documents/upload",
        headers=alice_headers,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_upload.status_code == 400

    # Alice uploads a TXT document
    doc_bytes = (
        b"AskDocs Platform Architecture Specification.\n\n"
        b"The vector database uses FAISS IndexFlatIP with L2-normalized embeddings. "
        b"Each user has an isolated storage directory to prevent cross-tenant data leakage."
    )
    upload_res = client.post(
        "/api/documents/upload",
        headers=alice_headers,
        files={"file": ("architecture.txt", doc_bytes, "text/plain")},
    )
    assert upload_res.status_code == 201, upload_res.text
    doc_id = upload_res.json()["document"]["id"]
    assert upload_res.json()["document"]["chunk_count"] >= 1

    # Bob cannot see Alice's document or query it
    bob_docs = client.get("/api/documents", headers=bob_headers)
    assert bob_docs.status_code == 200
    assert bob_docs.json()["total"] == 0

    bob_ask = client.post(
        "/api/chat/ask",
        headers=bob_headers,
        json={"question": "What vector database does AskDocs use?"},
    )
    assert bob_ask.status_code == 200
    assert bob_ask.json()["assistant_message"]["grounded"] is False

    # Alice asks a relevant question -> gets grounded answer with source citation
    alice_ask = client.post(
        "/api/chat/ask",
        headers=alice_headers,
        json={"question": "What vector database does AskDocs use?"},
    )
    assert alice_ask.status_code == 200, alice_ask.text
    ask_data = alice_ask.json()
    assert ask_data["assistant_message"]["grounded"] is True
    assert len(ask_data["assistant_message"]["sources"]) >= 1
    assert ask_data["assistant_message"]["sources"][0]["document_name"] == "architecture.txt"

    conv_id = ask_data["conversation_id"]

    # Chat history returns conversation
    hist = client.get("/api/chat/history", headers=alice_headers)
    assert hist.status_code == 200
    assert hist.json()["total"] == 1

    # Delete conversation & document
    del_conv = client.delete(f"/api/chat/{conv_id}", headers=alice_headers)
    assert del_conv.status_code == 200

    del_doc = client.delete(f"/api/documents/{doc_id}", headers=alice_headers)
    assert del_doc.status_code == 200


def test_interview_assessment_and_dashboard_stats(client):
    headers = _register_and_get_headers(client, "candidate@example.com", "Candidate")

    audio_res = client.post(
        "/api/interview/audio",
        headers=headers,
        files={"file": ("response.wav", _make_wav_bytes(), "audio/wav")},
    )
    assert audio_res.status_code == 201, audio_res.text
    audio_id = audio_res.json()["media_id"]

    analyze_res = client.post(
        "/api/interview/analyze",
        headers=headers,
        json={
            "audio_id": audio_id,
            "question_prompt": "Describe a system you optimized.",
        },
    )
    assert analyze_res.status_code == 201, analyze_res.text
    report = analyze_res.json()
    assert report["speech_metrics"]["word_count"] > 0
    assert report["facial_analysis"]["video_analyzed"] is False
    report_id = report["id"]

    # Download markdown report
    dl_res = client.get(f"/api/interview/reports/{report_id}/download", headers=headers)
    assert dl_res.status_code == 200
    assert "AskDocs AI — Interview Assessment Report" in dl_res.text

    # Dashboard stats reflect interview
    stats_res = client.get("/api/dashboard/stats", headers=headers)
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_interviews"] == 1
    assert stats["average_wpm"] > 0

    # Delete report cleans up cleanly
    del_rep = client.delete(f"/api/interview/reports/{report_id}", headers=headers)
    assert del_rep.status_code == 200


def test_missing_openai_key_returns_503_when_mock_disabled(client, monkeypatch):
    monkeypatch.setenv("ENABLE_MOCK_AI", "false")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    from app.core.config import get_settings
    get_settings.cache_clear()

    headers = _register_and_get_headers(client, "nokey@example.com", "NoKey")
    res = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("test.txt", b"Hello AskDocs world", "text/plain")},
    )
    assert res.status_code == 503
    assert "OPENAI_API_KEY" in res.json()["detail"]
