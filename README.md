# SignBridge Backend

The FastAPI & computer vision backend powering **[SignBridge](https://github.com/RealFSN/Bridge)** — a bidirectional sign language translation system supporting **American Sign Language (ASL)** and **Arabic Sign Language (ArSL)**.

---

## Key Features

- **Real-Time Sign Recognition (WebSocket):** Receives live JPEG/raw camera frames over `/ws/sl/{sl_id}` and runs Ultralytics **YOLOv8** object detection (`ASL_Model.pt` / `ArSL_Model.pt`) to return predicted signs, confidence scores, and bounding boxes.
- **Video-to-Text Inference:** Accepts uploaded sign language videos via `/upload-video/{sign_lang_id}` and applies frame-confirmation smoothing to produce translated text.
- **Speech, Translation & TTS Pipeline:** Combines **OpenAI Whisper** (`whisper-1`) for speech-to-text, **Google Gemini** (`gemini-2.0-flash`) for multilingual translation, and **Microsoft Edge TTS** (`edge-tts`) for neural voice synthesis served from `/static`.
- **Text-to-Sign Sequence Lookup:** Maps input text to sign alphabet image sequences stored in MySQL (`sl_alphabet`) and served as static assets.
- **Pooled MySQL Database Access:** Uses `mysql-connector-python` connection pooling for sign language metadata, model paths, and alphabet image mappings.

---

## Architecture

```mermaid
flowchart LR
    Client["SignBridge Flutter App"] -- "WSS /ws/sl/{sl_id}" --> API["FastAPI Server (main.py)"]
    Client -- "REST /upload-video, /process-bridge, /get-sign-sequence" --> API
    API --> Vision["YOLOv8 Vision Pipeline (vision.py)"]
    API --> AI["Whisper STT + Gemini + Edge TTS"]
    API --> DB["MySQL Connection Pool (database.py)"]
```

---

## Tech Stack

- **API & Streaming:** FastAPI, Uvicorn, WebSockets, Pydantic Settings
- **Computer Vision:** Ultralytics YOLOv8 (`Models/ASL_Model.pt`, `Models/ArSL_Model.pt`), OpenCV, NumPy
- **AI & Audio:** OpenAI Python SDK (Whisper), Google GenAI SDK (`google-genai`), `edge-tts`
- **Database:** MySQL (`mysql-connector-python`)

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/get-sl-lang-names` | Fetch available sign languages (`LanguageID` → `LanguageName`) from MySQL. |
| `WS` | `/ws/sl/{sl_id}` | Stream binary camera frames and receive JSON sign predictions (`label`, `conf`, `bbox`). |
| `POST` | `/upload-video/{sign_lang_id}` | Upload a recorded sign language video file and return recognized text. |
| `GET` | `/get-sign-sequence/{language}/{text}` | Return the sequence of sign alphabet image URLs for the given text. |
| `POST` | `/process-bridge/` | Accept `language` + either `text` or `audio` upload; returns `original_text`, `translated_text`, and synthesized `audio_url`. |
| `GET` | `/static/{path}` | Serve generated TTS audio files and sign language alphabet images. |

---

## Project Structure

```text
├── main.py             # FastAPI app, REST & WebSocket endpoints, AI/TTS orchestration
├── vision.py           # YOLOv8 model loading, live frame detection, and video file inference
├── database.py         # MySQL connection pool and query execution helpers
├── config.py           # Pydantic BaseSettings loading credentials from .env
├── Models/             # Pre-trained YOLOv8 weights (ASL_Model.pt, ArSL_Model.pt)
├── ASL/                # Sign language alphabet reference images (A–Z)
└── tests/
    └── test_api.py     # API test suite
```

---

## Getting Started

### Prerequisites
- Python 3.10+
- MySQL server with a `sl_project` database containing:
  - `sign_language` (`LanguageID`, `LanguageName`, `ModelPath`)
  - `sl_alphabet` (`Letter`, `LanguageID`, `ImagePath`)
- OpenAI API key and Google Gemini API key

### Setup & Run

1. **Clone the repository:**
   ```bash
   git clone https://github.com/RealFSN/Bridge-Backend.git
   cd Bridge-Backend
   ```

2. **Create a virtual environment and install dependencies:**
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # macOS/Linux: source .venv/bin/activate
   pip install fastapi uvicorn python-multipart pydantic-settings mysql-connector-python ultralytics opencv-python numpy openai google-genai edge-tts
   ```

3. **Create a `.env` file in the project root:**
   ```env
   DB_HOST=localhost
   DB_USER=root
   DB_PASSWORD=your_mysql_password
   DB_NAME=sl_project
   OPENAI_API_KEY=your_openai_api_key
   GEMINI_API_KEY=your_gemini_api_key
   ```

4. **Start the server:**
   ```bash
   python main.py
   ```
   The API will start on `http://0.0.0.0:8000` (interactive docs at `http://localhost:8000/docs`).

---

## Related Repository

- **Mobile App (Flutter):** [RealFSN/Bridge](https://github.com/RealFSN/Bridge)
