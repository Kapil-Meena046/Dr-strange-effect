
import cv2

CAMERA_INDEX = 0

print("Starting camera...", flush=True)

cap = cv2.VideoCapture(
    CAMERA_INDEX,
    cv2.CAP_AVFOUNDATION
)

if not cap.isOpened():
    print("Camera failed to open!")
    exit()

print("Camera connected!", flush=True)

while True:
    ret, frame = cap.read()

    if not ret:
        print("Frame capture failed!")
        break

    frame = cv2.flip(frame, 1)

    cv2.imshow("KAPIL LIVE CAMERA", frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()

print("Camera stopped!")
