import base64
import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import tempfile
import vision
import uuid  # لإنشاء أسماء ملفات صوتية فريدة
import asyncio
import edge_tts
import google.generativeai as genai
from openai import OpenAI
from fastapi.staticfiles import StaticFiles # ضروري جداً لتشغيل الصوت
from vision import process_live_frame
from database import execute_query

# تحميل المتغيرات من ملف .env
load_dotenv() 

# الآن نسحب المفاتيح من بيئة النظام
OPENAI_KEY = os.getenv("OPENAI_API_KEY")
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

# تهيئة المحركات باستخدام المفاتيح المسحوبة
genai.configure(api_key=GEMINI_KEY)
openai_client = OpenAI(api_key=OPENAI_KEY)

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
    async def process_bridge(
    text: str = None, 
    language: str = "Arabic", 
    audio: UploadFile = File(None)
):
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
        raise HTTPException(status_code=400, detail="No text or audio provided")

    # التعديل: نطلب من Gemini ترجمة ذكية بدلاً من Gloss مقطع
model = genai.GenerativeModel('gemini-1.5-flash')
prompt = f"Translate the following text to clear {language} sign language structure. Provide a simple, direct sentence without dashes or special characters: {text_to_process}"
gemini_response = model.generate_content(prompt)
translated_text = gemini_response.text.strip()

    # 3. الركيزة الثالثة: نطق النص (Edge-TTS) بجودة عالية
    voice = "ar-SA-HamedNeural" if language == "Arabic" else "en-US-GuyNeural"
    file_name = f"speech_{uuid.uuid4().hex}.mp3"
    output_audio = os.path.join("static", file_name)

    communicate = edge_tts.Communicate(text_to_process, voice)
    await communicate.save(output_audio)

    # الرابط النهائي للملف الصوتي لكي يسحبه تطبيق الفلاتر
    # تأكد من أن الـ IP هو 192.168.1.28 أو الـ IP الحالي لجهازك
    audio_url = f"http://192.168.1.28:8000/static/{file_name}"

   return {
    "original_text": text_to_process, 
    "translated_text": translated_text, 
    "audio_url": f"http://192.168.1.28:8000/static/{file_name}",
    "status": "success"
    }