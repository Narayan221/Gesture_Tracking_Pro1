import cv2
import mediapipe as mp
import numpy as np
import math
from ctypes import cast, POINTER
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
import screen_brightness_control as sbc
import time
 
# -----------------------------
# Mediapipe setup
# -----------------------------
mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils
hands = mp_hands.Hands(min_detection_confidence=0.7, min_tracking_confidence=0.7)
 
# -----------------------------
# System Volume Setup
# -----------------------------
devices = AudioUtilities.GetSpeakers()
interface = devices.Activate(IAudioEndpointVolume._iid_, 0, None)
volume = cast(interface, POINTER(IAudioEndpointVolume))
vol_range = volume.GetVolumeRange()
min_vol, max_vol = vol_range[0], vol_range[1]
 
# -----------------------------
# Webcam
# -----------------------------
cap = cv2.VideoCapture(0)
cv2.namedWindow("Gesture Control", cv2.WINDOW_NORMAL)
 
# -----------------------------
# State Management
# -----------------------------
mode = "volume"  # Default mode
last_mode_switch = 0
 
print("🖐️ Gesture Control Started")
print("Modes:")
print(" - Default: Volume Control (Thumb–Index distance)")
print(" - Open Palm → switch to Brightness Mode")
print(" - Pinch (Thumb–Index) → control Brightness")
print("Press ESC to exit.\n")
 
def count_fingers(hand_landmarks):
    """Return count of fingers extended."""
    tips = [4, 8, 12, 16, 20]
    fingers = []
 
    # Thumb
    if hand_landmarks.landmark[tips[0]].x < hand_landmarks.landmark[tips[0]-1].x:
        fingers.append(1)
    else:
        fingers.append(0)
 
    # Other 4 fingers
    for i in range(1, 5):
        if hand_landmarks.landmark[tips[i]].y < hand_landmarks.landmark[tips[i]-2].y:
            fingers.append(1)
        else:
            fingers.append(0)
    return sum(fingers)
 
while True:
    success, frame = cap.read()
    if not success:
        break
 
    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape
    img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(img_rgb)
 
    if results.multi_hand_landmarks:
        for hand_landmarks in results.multi_hand_landmarks:
            mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            fingers = count_fingers(hand_landmarks)
 
            # Extract key points
            x1, y1 = int(hand_landmarks.landmark[4].x * w), int(hand_landmarks.landmark[4].y * h)     # Thumb tip
            x2, y2 = int(hand_landmarks.landmark[8].x * w), int(hand_landmarks.landmark[8].y * h)     # Index tip
            cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
 
            # Detect open palm to toggle brightness mode
            if fingers == 5 and time.time() - last_mode_switch > 1:
                mode = "brightness"
                last_mode_switch = time.time()
 
            # If fist (no fingers), go back to volume mode
            if fingers == 0 and time.time() - last_mode_switch > 1:
                mode = "volume"
                last_mode_switch = time.time()
 
            # Volume control mode
            if mode == "volume":
                distance = math.hypot(x2 - x1, y2 - y1)
                vol = np.interp(distance, [30, 200], [min_vol, max_vol])
                volume.SetMasterVolumeLevel(vol, None)
                vol_percent = int(np.interp(distance, [30, 200], [0, 100]))
                cv2.putText(frame, f"Mode: Volume ({vol_percent}%)", (10, 40),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                cv2.line(frame, (x1, y1), (x2, y2), (0, 255, 0), 3)
 
            # Brightness control mode
            elif mode == "brightness":
                distance = math.hypot(x2 - x1, y2 - y1)
                brightness = np.interp(distance, [30, 200], [10, 100])
                sbc.set_brightness(int(brightness))
                cv2.putText(frame, f"Mode: Brightness ({int(brightness)}%)", (10, 40),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
                cv2.line(frame, (x1, y1), (x2, y2), (0, 255, 255), 3)
 
            # Mode indicator
            cv2.putText(frame, f"Fingers: {fingers}", (10, 80),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 2)
 
    cv2.imshow("Gesture Control", frame)
    if cv2.waitKey(1) & 0xFF == 27:
        break
 
cap.release()
cv2.destroyAllWindows()