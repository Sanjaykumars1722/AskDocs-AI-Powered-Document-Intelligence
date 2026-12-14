# AskDocs AI – Document Intelligence & Interview Assessment Platform

A full-stack AI SaaS platform built with **React, Vite, Tailwind CSS, FastAPI, MongoDB, FAISS, OpenAI, Whisper, and OpenCV/DeepFace** that combines two end-to-end modules:

1. **AskDocs RAG Document Intelligence**: Upload PDF, DOCX, and TXT documents, chunk and embed them into user-isolated FAISS vector indexes, and ask grounded questions with inline source and page citations.
2. **AI Interview Assessment Lab**: Record or upload interview audio and optional video to analyze speech transcription, speaking pace (WPM), pauses, filler words, fluency score, pronunciation notes, and visual camera-framing indicators—with downloadable Markdown reports.

---

## Project Execution Links

| Resource | URL | Description |
| :--- | :--- | :--- |
| **GitHub Repository** | [Sanjaykumars1722/AskDocs-AI-Powered-Document-Intelligence](https://github.com/Sanjaykumars1722/AskDocs-AI-Powered-Document-Intelligence) | Source code, tests, and documentation |
| **Frontend App (Local)** | [http://localhost:5173](http://localhost:5173) | React + Vite SaaS Dashboard (when running `npm run dev`) |
| **Backend API Docs (Swagger)** | [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) | Interactive OpenAPI UI (when running `uvicorn`) |
| **Backend ReDoc** | [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc) | Alternative FastAPI reference docs |
| **Backend Health Check** | [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health) | Live API, database, and OpenAI status JSON |

> **Live Cloud Deployment**: Not yet deployed to a remote host — start locally with the commands in [Running the Application](#running-the-application) to open the execution links above.

---

## Architecture Diagram

```mermaid
flowchart LR
    U[React + Vite Frontend] -->|JWT Auth & REST API| API[FastAPI Backend]
    API --> AUTH[Auth & User Isolation]
    API --> DOC[Document Extractor & Chunker]
    DOC --> EMB[OpenAI Embeddings]
    EMB --> FAISS[(Per-User FAISS Vector Index)]
    API --> RAG[RAG Retrieval & Grounded Q&A]
    FAISS --> RAG
    RAG --> LLM[OpenAI Chat Completions]
    API --> SPEECH[Whisper Transcription & Speech Metrics]
    API --> VISION[OpenCV + Optional DeepFace Frame Analysis]
    API --> DB[(MongoDB / Local JSON Dev Fallback)]
```

---

## Features

### Module 1: AskDocs – Document-Based Question Answering (RAG)
- **Multi-format Document Ingestion**: Upload `.pdf`, `.docx`, and `.txt` files with extension and size validation.
- **Text Extraction & Chunking**: Page-aware extraction (`pypdf`, `python-docx`) cleaned and split via LangChain `RecursiveCharacterTextSplitter` while preserving document and page metadata.
- **Isolated Vector Search**: Per-user FAISS `IndexFlatIP` vector indexes with L2-normalized embeddings and instant document deletion/re-indexing.
- **Grounded Q&A & Chat History**: Multi-conversation ChatGPT-style interface with document scope filtering, source snippets, page numbers, similarity scores, and explicit refusal when answers are absent from uploaded documents.

### Module 2: AI Interview Assessment
- **Browser Recording & File Upload**: Record microphone audio or webcam video+audio directly in the browser (`MediaRecorder`) or upload WAV/MP3/M4A/WEBM audio and MP4/WEBM/MOV video.
- **Speech & Fluency Analytics**: Transcription via OpenAI Whisper API (or optional local Whisper), Words Per Minute (WPM), speaking duration vs. pause detection, filler-word breakdown, fluency score (0–100), and pronunciation/clarity feedback.
- **Ethical Visual Framing Indicators**: OpenCV frame sampling (with optional DeepFace emotion summary when installed) estimates face visibility ratio, head centering, and eye-region alignment. Displays an explicit limitations notice clarifying that visual appearance does **not** measure actual emotions, personality, or inner confidence.
- **Coaching & Exportable Reports**: Generates strengths, improvement suggestions, historical trend charts, and downloadable `.md` assessment reports.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, Vite, JavaScript, Tailwind CSS, Axios, React Router, Recharts, Lucide React |
| **Backend** | Python 3.10+, FastAPI, Uvicorn, Pydantic, PyJWT, bcrypt |
| **AI / ML** | OpenAI API (Chat + Embeddings + Whisper), FAISS (`faiss-cpu`), LangChain Text Splitters, PyPDF, python-docx, OpenCV, optional DeepFace |
| **Database & Storage** | MongoDB (`motor` / `pymongo`) with optional local JSON persistence for offline dev, local isolated file storage |
| **Testing** | Pytest, FastAPI TestClient, httpx |

---

## Project Structure

```text
askdocs-ai/
├── frontend/
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── rag/
│   │   ├── services/
│   │   ├── speech/
│   │   ├── utils/
│   │   ├── vision/
│   │   └── main.py
│   ├── .env.example
│   └── requirements.txt
├── tests/
├── screenshots/
├── .gitignore
├── LICENSE
├── pytest.ini
└── README.md
```

---

## Installation & Environment Setup

### 1. Clone the Repository
```bash
git clone https://github.com/Sanjaykumars1722/AskDocs-AI-Powered-Document-Intelligence.git
cd AskDocs-AI-Powered-Document-Intelligence
```

### 2. Backend Setup
```bash
cd backend
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and configure:
- `OPENAI_API_KEY`: Your OpenAI API key for live embeddings, RAG answers, Whisper transcription, and coaching.
- `ENABLE_MOCK_AI`: Set to `false` for live OpenAI API calls, or `true` to test the full UI pipeline without an API key.
- `JWT_SECRET_KEY`: Set a strong random secret string for JWT signing.
- `MONGODB_URI`: Your MongoDB connection string (defaults to `mongodb://localhost:27017`). If MongoDB is not running locally and `ALLOW_LOCAL_DB_FALLBACK=true`, the backend automatically uses local JSON persistence in `backend/storage/local_db/` for development.

> **Optional Heavy ML Extras**: To enable DeepFace facial attribute analysis or local offline Whisper, install `deepface`, `tf-keras`, and `openai-whisper` in your virtual environment.

### 3. Frontend Setup
```bash
cd ../frontend
npm install
```

---

## Running the Application

### Start the Backend Server
```bash
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```
- Backend API Base: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- Interactive Swagger Docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Health Endpoint: [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)

### Start the Frontend Dev Server
```bash
cd frontend
npm run dev
```
- Open the Application: [http://localhost:5173](http://localhost:5173)

---

## API Documentation

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service, database, and OpenAI configuration health check |
| `POST` | `/api/auth/register` | Register a new user account and receive JWT |
| `POST` | `/api/auth/login` | Authenticate user and receive JWT |
| `GET` / `PATCH` | `/api/auth/me` | Fetch or update current user profile |
| `POST` | `/api/documents/upload` | Upload, extract, chunk, and index PDF/DOCX/TXT |
| `GET` | `/api/documents` | List user's uploaded documents |
| `DELETE` | `/api/documents/{document_id}` | Delete document file and rebuild FAISS index |
| `POST` | `/api/chat/ask` | Ask a question using RAG with citations |
| `GET` | `/api/chat/history` | List user's chat conversations |
| `DELETE` | `/api/chat/{conversation_id}` | Delete a conversation |
| `POST` | `/api/interview/audio` | Upload interview audio recording |
| `POST` | `/api/interview/video` | Upload optional interview video recording |
| `POST` | `/api/interview/analyze` | Transcribe and evaluate speech + visual indicators |
| `GET` | `/api/interview/reports` | List assessment reports |
| `GET` | `/api/interview/reports/{report_id}/download` | Download assessment report as Markdown |
| `DELETE` | `/api/interview/reports/{report_id}` | Delete assessment report and associated media |
| `GET` | `/api/dashboard/stats` | Retrieve workspace KPIs and interview trends |

---

## Running Tests

From the project root (`askdocs-ai/`):
```bash
.\backend\.venv\Scripts\pytest.exe -v tests
```

Tests cover:
- PDF, DOCX, and TXT text extraction
- Metadata-preserving text chunking
- Embedding generation, FAISS similarity search, and document deletion
- Audio transcription and WAV pause/silence detection
- Speech metrics (WPM, filler words, fluency score, pronunciation feedback)
- Synthetic video frame analysis via OpenCV
- Full FastAPI endpoint integration, user isolation, and error handling (`400`, `401`, `409`, `503`)

---

## Screenshots

> Add captured application screenshots inside `screenshots/`:
> - `screenshots/dashboard.png` — Workspace KPIs & interview performance trends
> - `screenshots/documents.png` — Document upload & FAISS indexing status
> - `screenshots/chat.png` — Grounded RAG Q&A with page citations
> - `screenshots/interview.png` — Speech metrics, filler chart & visual framing report

---

## Security Practices

- API keys and JWT secrets are loaded strictly from environment variables (`.env` is gitignored).
- Passwords are hashed using `bcrypt` and authenticated via signed JWTs.
- Uploaded files are validated by extension, non-empty content, and maximum byte limits.
- Every user has isolated document storage, media storage, and FAISS vector index directories.
- Users can permanently delete uploaded documents, conversations, and interview media reports.

---

## Future Enhancements

- Hybrid BM25 + dense vector re-ranking for improved technical term retrieval
- Multi-speaker diarization for panel interview recordings
- Real-time streaming Server-Sent Events (SSE) for chat responses
- Docker Compose configuration with MongoDB and Nginx reverse proxy

---

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for details.
