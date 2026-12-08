
import cv2
import time

CAMERA_INDEX = 2  # Change this to 1, 2, 3...

print(f"Testing camera index {CAMERA_INDEX}")

cap = cv2.VideoCapture(
    CAMERA_INDEX,
    cv2.CAP_AVFOUNDATION
)

if not cap.isOpened():
    print("Camera could not open!")
    raise SystemExit

time.sleep(2)

print("Camera connected. Checking video...")

while True:
    ret, frame = cap.read()

    if not ret or frame is None:
        print("No video frame received!")
        break

    frame = cv2.flip(frame, 1)

    cv2.imshow(
        f"CAMERA INDEX {CAMERA_INDEX}",
        frame
    )

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()

print(f"Camera {CAMERA_INDEX} test completed.")
