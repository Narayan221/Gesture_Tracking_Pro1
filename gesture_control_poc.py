import cv2
import mediapipe as mp
import numpy as np
import pyautogui
import time
import math
from ctypes import cast, POINTER, windll
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
import screen_brightness_control as sbc

# -----------------------------
# Mediapipe setup
# -----------------------------
mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils
hands = mp_hands.Hands(
    max_num_hands=2,
    min_detection_confidence=0.85,
    min_tracking_confidence=0.85,
    model_complexity=1,
)

# -----------------------------
# Volume setup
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
# State & cooldown
# -----------------------------
mode = "volume"
last_mode_switch = 0
last_tab_time = 0
tab_cooldown = 1.0
last_lock_time = 0
lock_cooldown = 1.5

# -----------------------------
# Functions
# -----------------------------
def fingers_state(landmarks):
    tips = [4, 8, 12, 16, 20]
    fingers = []
    fingers.append(1 if landmarks[4].x < landmarks[3].x else 0)
    for i in range(1, 5):
        fingers.append(1 if landmarks[tips[i]].y < landmarks[tips[i] - 2].y else 0)
    return fingers

print("Gesture Control Started")
print("Right Hand: Fist=Volume, Open=Brightness, Pinch=Control")
print("Left Hand: Thumb up → Next App, Index up → Previous App, Middle up → Close App")
print("Left Hand: Open Palm → Lock Screen")
print("Press ESC to exit\n")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape
    img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(img_rgb)

    right_hand = None
    left_hand = None

    # -----------------------------
    # Hand detection
    # -----------------------------
    if results.multi_hand_landmarks and results.multi_handedness:
        for hand_landmarks, handedness in zip(
            results.multi_hand_landmarks, results.multi_handedness
        ):
            label = handedness.classification[0].label
            if label == "Right":
                right_hand = hand_landmarks
            else:
                left_hand = hand_landmarks
            mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

    # Debug display for hands
    if right_hand:
        right_fingers = fingers_state(right_hand.landmark)
        cv2.putText(frame, f"R: {right_fingers}", (10, 170), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    if left_hand:
        left_fingers = fingers_state(left_hand.landmark)
        cv2.putText(frame, f"L: {left_fingers}", (10, 190), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

    # -----------------------------
    # Right Hand: Volume/Brightness
    # -----------------------------
    if right_hand:
        landmarks = right_hand.landmark
        fingers = fingers_state(landmarks)
        finger_count = sum(fingers)
        current_time = time.time()

        # Mode switch
        if finger_count == 5 and current_time - last_mode_switch > 1:
            mode = "brightness"
            last_mode_switch = current_time
        elif finger_count == 0 and current_time - last_mode_switch > 1:
            mode = "volume"
            last_mode_switch = current_time

        # Get thumb and index positions
        x1, y1 = int(landmarks[4].x * w), int(landmarks[4].y * h)  # Thumb tip
        x2, y2 = int(landmarks[8].x * w), int(landmarks[8].y * h)  # Index tip

        # Calculate distance
        distance = math.hypot(x2 - x1, y2 - y1)

        if mode == "volume":
            vol = np.interp(distance, [30, 200], [min_vol, max_vol])
            volume.SetMasterVolumeLevel(vol, None)
            vol_percent = int(np.interp(distance, [30, 200], [0, 100]))
            cv2.putText(frame, f"Volume: {vol_percent}%", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
            cv2.line(frame, (x1, y1), (x2, y2), (0, 255, 0), 3)
        else:
            brightness = np.interp(distance, [30, 200], [0, 100])
            sbc.set_brightness(int(brightness))
            cv2.putText(frame, f"Brightness: {int(brightness)}%", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
            cv2.line(frame, (x1, y1), (x2, y2), (0, 255, 255), 3)

        cv2.putText(frame, f"Mode: {mode.upper()}", (10, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

    # -----------------------------
    # Left Hand: App Control
    # -----------------------------
    if left_hand:
        fingers = fingers_state(left_hand.landmark)
        current_time = time.time()

        # Left hand open palm for Lock Screen
        if sum(fingers) == 5:
            time_remaining = lock_cooldown - (current_time - last_lock_time)
            if time_remaining <= 0:
                try:
                    windll.user32.LockWorkStation()
                    print("Lock screen triggered with Windows API!")
                except:
                    pyautogui.hotkey('win', 'l')
                    print("Lock screen triggered (fallback)!")
                last_lock_time = current_time
                cv2.putText(frame, "LOCKING SCREEN", (10, 140), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 3)
            else:
                cv2.putText(frame, f"Palm Detected - Wait {time_remaining:.1f}s", (10, 140), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
        # Thumb up for Next App
        elif fingers == [1, 0, 0, 0, 0] and current_time - last_tab_time > tab_cooldown:
            pyautogui.hotkey("alt", "tab")
            last_tab_time = current_time
            cv2.putText(frame, "Next App", (10, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        # Index finger up for Previous App
        elif fingers == [0, 1, 0, 0, 0] and current_time - last_tab_time > tab_cooldown:
            pyautogui.hotkey("alt", "shift", "tab")
            last_tab_time = current_time
            cv2.putText(frame, "Previous App", (10, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        # Middle finger up for Close App
        elif fingers == [0, 0, 1, 0, 0] and current_time - last_tab_time > tab_cooldown:
            pyautogui.hotkey("alt", "f4")
            last_tab_time = current_time
            cv2.putText(frame, "Close App", (10, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 0), 2)

    cv2.imshow("Gesture Control", frame)
    if cv2.waitKey(1) & 0xFF == 27:
        break

cap.release()
cv2.destroyAllWindows()