import asyncio
import websockets
import json
import requests
import cv2
import numpy as np

# Change this to your PC's IP if testing from a different device
BASE_URL = "http://127.0.0.1:8000"
WS_URL = "ws://127.0.0.1:8000"


def test_get_image():
    print("--- Testing Image Retrieval (White Background) ---")
    lang = 1
    letter = 'A'

    response = requests.get(f"{BASE_URL}/get-sign-img/{lang}/{letter}")

    if response.status_code == 200:
        nparr = np.frombuffer(response.content, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_UNCHANGED)  # Load with Alpha channel

        if img is not None:
            # If the image has 4 channels (RGBA), blend it with a white background
            if img.shape[2] == 4:
                alpha_channel = img[:, :, 3] / 255.0
                rgb_channels = img[:, :, :3]
                # Create white background
                white_bg = np.ones_like(rgb_channels, dtype=np.uint8) * 255
                # Composite: (Foreground * Alpha) + (Background * (1 - Alpha))
                img = cv2.convertScaleAbs(rgb_channels * alpha_channel[:, :, np.newaxis] +
                                          white_bg * (1 - alpha_channel[:, :, np.newaxis]))
            elif len(img.shape) == 2 or img.shape[2] == 3:
                # If it's already RGB but looks black, it might just be the window.
                # We force a resize to make it visible.
                img = cv2.resize(img, (400, 400))

            cv2.imshow(f"Letter: {letter}", img)
            cv2.waitKey(0)
            cv2.destroyAllWindows()
    else:
        print(f"❌ Failed: {response.status_code}")


async def test_yolo_stream():
    # Use 'american' or whatever your LanguageName is in the DB
    lang = 1
    uri = f"{WS_URL}/ws/sl/{lang}"

    cap = cv2.VideoCapture(0)
    if not cap.isOpened(): return

    print(f"--- Starting Real-Time Test for {lang} ---")

    try:
        # Connect with a longer timeout to prevent premature closing
        async with websockets.connect(uri, ping_interval=None) as websocket:
            while True:
                ret, frame = cap.read()
                if not ret: break

                # Resize and encode
                _, buffer = cv2.imencode('.jpg', cv2.resize(frame, (640, 640)))

                try:
                    await websocket.send(buffer.tobytes())
                    response = await websocket.recv()
                    detections = json.loads(response)

                    detections = detections.get("predictions", [])

                    # Get the original dimensions of your webcam frame
                    orig_h, orig_w, _ = frame.shape

                    # Calculate the stretch factors (since we sent a 640x640 image to the AI)
                    scale_x = orig_w / 640.0
                    scale_y = orig_h / 640.0

                    # Drawing Logic
                    for det in detections:
                        if "error" in det:
                            print(f"Server Error: {det['error']}")
                            continue

                        label = det.get('label', 'Unknown')
                        conf = det.get('conf', 0.0)
                        bbox = det.get('bbox', [0, 0, 0, 0])

                        # 1. Get the raw 640-scale coordinates
                        x1_raw, y1_raw, x2_raw, y2_raw = [int(c) for c in bbox]

                        # 2. Stretch them back to your webcam's actual size
                        x1 = int(x1_raw * scale_x)
                        y1 = int(y1_raw * scale_y)
                        x2 = int(x2_raw * scale_x)
                        y2 = int(y2_raw * scale_y)

                        # 3. Draw using the stretched coordinates
                        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                        cv2.putText(frame, f"{label} {conf}", (x1, y1 - 10),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

                    cv2.imshow('Webcam Test', frame)
                except websockets.ConnectionClosed:
                    print("❌ Server closed the connection.")
                    break

                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
    except Exception as e:
        print(f"❌ Connection Error: {e}")
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    # Test REST API (Retrieves and draws the sign image)
    test_get_image()

    # Test WebSocket (Sends image and draws AI boxes)
    asyncio.run(test_yolo_stream())