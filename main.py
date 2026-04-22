import base64
import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import tempfile
import vision
from vision import process_live_frame
from database import execute_query

app = FastAPI()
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

@app.get("/get-sign-img/{langauge}/{letter}")
async def get_sign_image(langauge: str, letter: str):
    print("Say hello to my little friend")
    query = f"SELECT ImagePath FROM sl_alphabet WHERE Letter = '{letter}' AND LanguageID = {langauge}"
    print(f"Query: {query}")
    result = execute_query(query, fetch=True)

    if not result:
        raise HTTPException(status_code=404, detail="Sign image not found for this letter and language.")

    image_path = result[0]['ImagePath']

    # 2. Check if the file actually exists on your computer/server
    if not os.path.exists(image_path):
        raise HTTPException(status_code=500, detail="Image path exists in DB but file is missing from server.")

    # 3. Return the image file directly
    return FileResponse(image_path)

@app.post("/upload-video/{sign_lang_id}")
async def process_video_file(sign_lang_id: str, file: UploadFile = File(...)):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as temp_video:
        temp_video.write(await file.read())
        temp_path = temp_video.path

    try:
        result = vision.process_from_file(temp_path, sign_lang_id)
        return {
            "status": "success",
            "text": result
        }
    finally:
        os.remove(temp_path)