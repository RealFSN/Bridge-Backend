import base64
import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import tempfile
from starlette.status import HTTP_400_BAD_REQUEST, HTTP_502_BAD_GATEWAY, HTTP_500_INTERNAL_SERVER_ERROR
import vision
import uuid  # لإنشاء أسماء ملفات صوتية فريدة
import asyncio
import edge_tts
from google import genai
from openai import OpenAI
from fastapi.staticfiles import StaticFiles # ضروري جداً لتشغيل الصوت
from vision import process_live_frame
from database import execute_query
from config import settings

# تهيئة المحركات باستخدام المفاتيح المسحوبة
gemini_client = genai.Client(api_key=settings.gemini_api_key)
openai_client = OpenAI(api_key=settings.openai_api_key)

#  إضاااافة: التأكد من وجود مجلد static لحفظ الصوتيات
if not os.path.exists("static"):
    os.makedirs("static")

app = FastAPI()
# ---  إضاااافة: تفعيل الوصول للملفات الثابتة  ---
app.mount("/static", StaticFiles(directory="static"), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Allows all origins for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

vision.load_all_models()

language_voice_map = {
    "Arabic": "ar-SA-HamedNeural",
    "English": "en-US-GuyNeural",
    "Multilingual": "en-US-EmmaMultilingualNeural",
}

@app.get("/get-sl-lang-names")
async def get_language_names():
    results = execute_query("SELECT LanguageID, LanguageName FROM sign_language", fetch=True)
    status = "failed"
    languages = {}

    if results is not None:
        for row in results:
            languages[row["LanguageID"]] = row["LanguageName"]
        status = "success"

    return {
        "status": status,
        "count": len(languages),
        "languages": languages
    }


@app.websocket("/ws/sl/{sl_id}")
async def video_stream(websocket: WebSocket, sl_id: str):
    await websocket.accept()
    try:
        while True:
            # 1. Receive JSON instead of raw bytes
            data = await websocket.receive_bytes()

            # 3. Process with YOLO (using your vision.py function)
            results = process_live_frame(data, sl_id)

            if len(results) > 0:
                print(results[0]["label"])
                results[0]["language_used_id"] = sl_id
                await websocket.send_json(results[0])
            else:
                await websocket.send_json({
                    "language_used_id": sl_id,
                    "label": "Nothing",
                    "conf": 0.00,
                    "bbox": [0, 0, 0, 0]
                })
    except WebSocketDisconnect:
        print("Client Disconnected")

@app.get("/get-sign-sequence/{language}/{text}")
async def get_sign_sequence(language: str, text: str):
    text = text.lower().replace(" ", "")
    image_urls = []

    for letter in text:
        query = f"SELECT ImagePath FROM sl_alphabet WHERE Letter = '{letter}' AND LanguageID = '{language}'"
        result = execute_query(query, fetch=True)

        if result:
            image_urls.append(f"reforest-fervor-fresh.ngrok-free.dev/static/{result[0]['ImagePath']}")
    
    if not image_urls:
        raise HTTPException(status_code=404, detail="No images found for this text")

    return {"sequence": image_urls}

@app.post("/upload-video/{sign_lang_id}")
async def process_video_file(sign_lang_id: str, file: UploadFile = File(...)):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as temp_video:
        temp_video.write(await file.read())
        temp_path = temp_video.name

    try:
        result = vision.process_from_file(temp_path, sign_lang_id)
        return {
            "status": "success",
            "data": result
        }
    finally:
        os.remove(temp_path)

@app.post("/process-bridge/")
async def process_bridge(language: str = Form(...), text: str = Form(None), audio: UploadFile = File(None)):
    # if not text and not audio:
    #     raise HTTPException(
    #         status_code=HTTP_400_BAD_REQUEST,
    #         detail="can't provide both text and audio"
    #     )
    # elif text and audio:
    #     raise HTTPException(
    #         status_code=HTTP_400_BAD_REQUEST,
    #         detail="You have to provide text or audio"
    #     )

    text_to_process = ""

    if text:
        text_to_process = text

    # 1. الركيزة الأولى: Speech-to-Text (Whisper)
    if audio:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".aac") as tmp:
            tmp.write(await audio.read())
            tmp_path = tmp.name
        try:
            with open(tmp_path, "rb") as audio_file:
                transcript = openai_client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file
                )
                text_to_process = transcript.text
        finally:
            os.remove(tmp_path)

    if not text_to_process:
        raise HTTPException(
            status_code=HTTP_500_INTERNAL_SERVER_ERROR,
            detail="the text to process is null which means the audio to text failed"
        )

    prompt = f"Translate the following text to {language}. PROVIDE ONLY THE TRANSLATION NOTHING ELSE: {text_to_process}"
    gemini_response = gemini_client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt
    )
    translated_text = gemini_response.text.strip()

    voice = language_voice_map["Multilingual"]

    if language in language_voice_map:
        voice = language_voice_map[language]

    file_name = f"speech_{uuid.uuid4().hex}.mp3"
    output_audio = os.path.join("static", file_name)

    communicate = edge_tts.Communicate(text_to_process, voice)
    await communicate.save(output_audio)

    audio_url = f"reforest-fervor-fresh.ngrok-free.dev/static/{file_name}"

    return {
        "status": "success",
        "original_text": text_to_process,
        "translated_text": translated_text,
        "audio_url": audio_url,
    }

@app.post("/{anything}")
async def catch_all(anything: str):
    print("Catching a stray")

if __name__ == "__main__":
    import uvicorn
    # Make sure 'main' matches your filename and 'app' matches your FastAPI variable
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)