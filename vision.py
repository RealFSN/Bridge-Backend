import io
import cv2
import numpy as np
from Tools.scripts.stable_abi import generator
from ultralytics import YOLO
from database import execute_query

models : dict[int, YOLO] = {}

def load_all_models():
    query = "SELECT LanguageID, ModelPath FROM sign_language"
    rows = execute_query(query, fetch=True)

    if rows:
        for row in rows:
            lang = row['LanguageID']
            path = row['ModelPath']
            print(path)
            models[lang] = YOLO(path)


def process_live_frame(frame_bytes: bytes, lang: str):
    # 1. Convert bytes to a NumPy array (OpenCV format)
    np_arr = np.frombuffer(frame_bytes, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    if frame is None:
        return []

    model = models.get(int(lang))
    if model is None:
        return [{"error": f"Model for langauge id:{lang} not found"}]

    # 2. Run YOLOv8
    result = model(frame, conf=0.5, verbose=False)[0]

    detections = []
    for box in result.boxes:
        detections.append({
            "label": model.names[int(box.cls)],
            "conf": round(float(box.conf), 2),
            "bbox": [int(x) for x in box.xyxy[0]]
        })

    return detections

def process_from_file(path: str, lang_id: str):
    cap = cv2.VideoCapture(path)

    letter_confirm = 7
    space_confirm = 7
    counter = 0

    model = models.get(int(lang_id))
    if model is None:
        return [{"error": f"Model for language id:{lang_id}, not found"}]

    text_result = ""
    last_letter = ""

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        try:
            for result in model(path, stream=True):
                current_letter = " "
                if len(result.boxes) > 0:
                    box = result.boxes[0]
                    current_letter = model.names[int(box.cls)]

                if last_letter != current_letter:
                    last_letter = current_letter
                    counter = 1
                else:
                    counter += 1
                    if current_letter == " " and counter == space_confirm:
                        if len(text_result) > 0 and text_result[-1] != " ":
                            text_result += " "
                    elif current_letter != " " and counter == letter_confirm:
                        text_result += current_letter
                        counter = 0
        except:
            return [{"error": "A problem was found"}]

    return text_result