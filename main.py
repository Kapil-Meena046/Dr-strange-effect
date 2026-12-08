
import cv2
import mediapipe as mp
import numpy as np
import math
import time
import random

# ============================================================
# DR STRANGE - EMERALD MAGIC V4
# MacBook Air M2 | Python 3.12
# ============================================================

# CAMERA
CAMERA_INDEX = 1
FRAME_WIDTH = 640
FRAME_HEIGHT = 480

# MEDIAPIPE
DETECTION_CONFIDENCE = 0.45
TRACKING_CONFIDENCE = 0.60

# HAND DETECTION
OPEN_FRAMES_REQUIRED = 3
CLOSED_FRAMES_REQUIRED = 8
TRACKING_GRACE = 0.35

# MAGIC FORMATION
FORMATION_DURATION = 5.0
COLLAPSE_DURATION = 0.85

# TRACKING SMOOTHING
POSITION_SMOOTHING = 0.55
SIZE_SMOOTHING = 0.25
ANGLE_SMOOTHING = 0.25

# MAGIC CIRCLE SIZE
BASE_RADIUS_MULTIPLIER = 1.45
MIN_RADIUS = 45
MAX_RADIUS = 280

# ROTATION SIZE CONTROL
MIN_SCALE = 0.5
MAX_SCALE = 2.5
MAX_ROLL_ANGLE = 180.0

# MAGIC ROTATION SPEED
ANIMATION_SPEED = 140.0

# EMERALD VORTEX
WIND_DURATION = 3.5
WIND_FADE_DURATION = 1.0
WIND_MAX_ALPHA = 0.96

# COLORS - BGR
GREEN = (35, 255, 125)
DARK_GREEN = (10, 130, 65)
BRIGHT_GREEN = (100, 255, 170)
WHITE_GREEN = (180, 255, 210)
WIND_GREEN = (0, 190, 25)

# ============================================================
# MEDIAPIPE
# ============================================================

mp_hands = mp.solutions.hands

hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    model_complexity=0,
    min_detection_confidence=DETECTION_CONFIDENCE,
    min_tracking_confidence=TRACKING_CONFIDENCE
)

# ============================================================
# GENERAL HELPERS
# ============================================================

def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def lerp(current, target, amount):
    return current + (target - current) * amount


def smoothstep(value):
    value = clamp(value, 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def distance_2d(a, b):
    return math.sqrt(
        (a.x - b.x) ** 2 +
        (a.y - b.y) ** 2
    )


def angle_difference(angle, reference):
    difference = angle - reference

    while difference > 180:
        difference -= 360

    while difference < -180:
        difference += 360

    return difference


# ============================================================
# HAND STATE DETECTION
# ============================================================

def detect_closed_fist(landmarks):
    """
    Detect a compact fist.
    Relaxed and partially open hands remain active.
    """

    index_mcp = landmarks[5]
    middle_mcp = landmarks[9]
    ring_mcp = landmarks[13]
    pinky_mcp = landmarks[17]

    palm_x = (
        index_mcp.x +
        middle_mcp.x +
        ring_mcp.x +
        pinky_mcp.x
    ) / 4.0

    palm_y = (
        index_mcp.y +
        middle_mcp.y +
        ring_mcp.y +
        pinky_mcp.y
    ) / 4.0

    palm_width = distance_2d(
        index_mcp,
        pinky_mcp
    )

    if palm_width < 0.001:
        return False

    fingers = [
        (8, 6, 5),
        (12, 10, 9),
        (16, 14, 13),
        (20, 18, 17)
    ]

    curled_count = 0
    palm_fold_count = 0

    for tip_id, pip_id, mcp_id in fingers:

        tip = landmarks[tip_id]
        pip = landmarks[pip_id]
        mcp = landmarks[mcp_id]

        tip_to_mcp = distance_2d(tip, mcp)
        pip_to_mcp = distance_2d(pip, mcp)

        tip_to_palm = math.sqrt(
            (tip.x - palm_x) ** 2 +
            (tip.y - palm_y) ** 2
        )

        folded_joint = (
            tip_to_mcp < pip_to_mcp * 1.20
        )

        folded_toward_palm = (
            tip_to_palm / palm_width < 0.95
        )

        if folded_joint:
            curled_count += 1

        if folded_toward_palm:
            palm_fold_count += 1

    thumb_tip = landmarks[4]

    thumb_to_palm = math.sqrt(
        (thumb_tip.x - palm_x) ** 2 +
        (thumb_tip.y - palm_y) ** 2
    ) / palm_width

    compact_fingers = (
        curled_count >= 3
        and palm_fold_count >= 3
    )

    compact_thumb = thumb_to_palm < 0.90

    return compact_fingers and compact_thumb


# ============================================================
# MAGIC CIRCLE DRAWING
# ============================================================

def draw_ring(
    frame,
    center,
    radius,
    color,
    thickness=1,
    progress=1.0,
    angle=0
):

    if radius < 2 or progress <= 0:
        return

    cv2.ellipse(
        frame,
        center,
        (radius, radius),
        0,
        int(angle),
        int(angle + 360 * progress),
        color,
        thickness,
        cv2.LINE_AA
    )


def draw_runes(frame, center, radius, angle, progress):

    cx, cy = center

    rune_count = 36
    visible_count = int(rune_count * progress)

    for i in range(visible_count):

        a = math.radians(
            i * 360 / rune_count + angle
        )

        x1 = int(cx + math.cos(a) * radius * 0.85)
        y1 = int(cy + math.sin(a) * radius * 0.85)

        x2 = int(cx + math.cos(a) * radius * 0.97)
        y2 = int(cy + math.sin(a) * radius * 0.97)

        cv2.line(
            frame,
            (x1, y1),
            (x2, y2),
            GREEN,
            2,
            cv2.LINE_AA
        )

        tx = int(cx + math.cos(a) * radius * 1.04)
        ty = int(cy + math.sin(a) * radius * 1.04)

        cv2.circle(
            frame,
            (tx, ty),
            2,
            BRIGHT_GREEN,
            -1,
            cv2.LINE_AA
        )


def draw_polygon(frame, center, radius, sides, angle, thickness=1):

    cx, cy = center
    points = []

    for i in range(sides):

        a = math.radians(
            angle + i * 360 / sides
        )

        points.append((
            int(cx + math.cos(a) * radius),
            int(cy + math.sin(a) * radius)
        ))

    pts = np.array(points, dtype=np.int32)

    cv2.polylines(
        frame,
        [pts],
        True,
        GREEN,
        thickness,
        cv2.LINE_AA
    )


def draw_triangles(frame, center, radius, angle):

    draw_polygon(
        frame, center, radius * 0.67,
        3, angle, 2
    )

    draw_polygon(
        frame, center, radius * 0.67,
        3, angle + 180, 2
    )


def draw_mandala(frame, center, radius, angle, progress):

    cx, cy = center

    for i in range(int(12 * progress)):

        a = math.radians(angle + i * 30)

        x1 = int(cx + math.cos(a) * radius * 0.15)
        y1 = int(cy + math.sin(a) * radius * 0.15)

        x2 = int(cx + math.cos(a) * radius * 0.53)
        y2 = int(cy + math.sin(a) * radius * 0.53)

        cv2.line(
            frame,
            (x1, y1),
            (x2, y2),
            GREEN,
            1,
            cv2.LINE_AA
        )

        px = int(cx + math.cos(a) * radius * 0.36)
        py = int(cy + math.sin(a) * radius * 0.36)

        cv2.circle(
            frame,
            (px, py),
            2,
            BRIGHT_GREEN,
            1,
            cv2.LINE_AA
        )


def draw_particles(frame, center, radius, elapsed, progress):

    cx, cy = center

    particle_count = int(48 * progress)

    for i in range(particle_count):

        angle = math.radians(
            i * 137.5 + elapsed * 65
        )

        distance = radius * (
            1.05 + 0.25 * math.sin(elapsed * 2 + i)
        )

        x = int(cx + math.cos(angle) * distance)
        y = int(cy + math.sin(angle) * distance)

        if 0 <= x < frame.shape[1] and 0 <= y < frame.shape[0]:

            cv2.circle(
                frame,
                (x, y),
                1 if i % 3 else 2,
                BRIGHT_GREEN,
                -1,
                cv2.LINE_AA
            )


def draw_energy_core(frame, center, radius, progress):

    core_radius = max(
        1,
        int(radius * 0.07 * progress)
    )

    cv2.circle(
        frame,
        center,
        core_radius,
        GREEN,
        2,
        cv2.LINE_AA
    )

    cv2.circle(
        frame,
        center,
        max(1, int(core_radius * 0.35)),
        WHITE_GREEN,
        -1,
        cv2.LINE_AA
    )


def draw_magic_circle(frame, center, radius, angle, elapsed, progress):

    progress = clamp(progress, 0.0, 1.0)

    if progress <= 0:
        return

    outer_progress = smoothstep(progress / 0.65)

    inner_progress = smoothstep(
        (progress - 0.25) / 0.55
    )

    glow_progress = smoothstep(
        (progress - 0.65) / 0.35
    )

    if glow_progress > 0:

        glow_layer = frame.copy()

        cv2.circle(
            glow_layer,
            center,
            max(1, int(radius * glow_progress)),
            (0, 95, 30),
            -1,
            cv2.LINE_AA
        )

        cv2.addWeighted(
            glow_layer,
            0.14,
            frame,
            0.86,
            0,
            frame
        )

    # Outer rings
    draw_ring(
        frame, center, int(radius),
        GREEN, 2, outer_progress, angle
    )

    draw_ring(
        frame, center, int(radius * 0.88),
        DARK_GREEN, 1, outer_progress, -angle
    )

    # Runes and particles
    draw_runes(
        frame, center, radius,
        angle, outer_progress
    )

    draw_particles(
        frame, center, radius,
        elapsed, progress
    )

    # Inner geometry
    if inner_progress > 0:

        draw_ring(
            frame, center, int(radius * 0.76),
            GREEN, 2, inner_progress, -angle
        )

        draw_ring(
            frame, center, int(radius * 0.59),
            GREEN, 1, inner_progress, angle
        )

        draw_ring(
            frame, center, int(radius * 0.43),
            GREEN, 2, inner_progress, -angle * 1.3
        )

        draw_polygon(
            frame, center, radius * 0.70,
            6, -angle * 0.7, 2
        )

        draw_triangles(
            frame, center, radius, angle * 0.7
        )

        draw_mandala(
            frame, center, radius,
            -angle * 1.4, inner_progress
        )

    if glow_progress > 0:

        draw_energy_core(
            frame, center, radius, glow_progress
        )


# ============================================================
# CINEMATIC EMERALD VORTEX
# ============================================================

def draw_green_wind(frame, progress, elapsed):

    if progress <= 0:
        return

    h, w, _ = frame.shape

    progress = clamp(progress, 0.0, 1.0)
    strength = smoothstep(progress)

    cx = w // 2
    cy = h // 2

    expansion = 0.20 + 0.80 * strength

    # --------------------------------------------------------
    # GREEN SCREEN COVER
    # --------------------------------------------------------

    green_overlay = np.zeros_like(frame)
    green_overlay[:] = WIND_GREEN

    alpha = WIND_MAX_ALPHA * strength

    cv2.addWeighted(
        green_overlay,
        alpha,
        frame,
        1.0 - alpha,
        0,
        frame
    )

    # --------------------------------------------------------
    # LARGE ENERGY RIBBONS
    # --------------------------------------------------------

    ribbons = np.zeros_like(frame)

    ribbon_count = 7

    max_radius = math.sqrt(
        w * w + h * h
    ) * 0.72

    for arm in range(ribbon_count):

        points = []

        phase = (
            elapsed * 2.8
            + arm * (2 * math.pi / ribbon_count)
        )

        steps = 220

        for j in range(steps):

            t = j / (steps - 1)

            angle = (
                t * math.pi * 7
                + phase
            )

            radius = (
                8 + t * max_radius * expansion
            )

            wave = math.sin(
                t * 25 + elapsed * 3 + arm
            ) * (8 + 30 * strength)

            r = radius + wave

            x = int(
                cx + math.cos(angle) * r
            )

            y = int(
                cy + math.sin(angle) * r * 0.68
            )

            points.append((x, y))

        pts = np.array(points, dtype=np.int32)

        cv2.polylines(
            ribbons,
            [pts],
            False,
            BRIGHT_GREEN,
            1 + int(3 * strength),
            cv2.LINE_AA
        )

    cv2.addWeighted(
        ribbons,
        0.85,
        frame,
        1.0,
        0,
        frame
    )

    # --------------------------------------------------------
    # FINE SPIRAL TRAILS
    # --------------------------------------------------------

    fine_trails = np.zeros_like(frame)

    for arm in range(18):

        points = []

        phase = elapsed * 3.5 + arm * 0.48

        for j in range(160):

            t = j / 159

            angle = phase + t * math.pi * 8

            radius = (
                15 + t * max_radius * expansion * 0.9
            )

            x = int(
                cx + math.cos(angle) * radius
            )

            y = int(
                cy + math.sin(angle) * radius * 0.72
            )

            points.append((x, y))

        pts = np.array(points, dtype=np.int32)

        cv2.polylines(
            fine_trails,
            [pts],
            False,
            GREEN,
            1,
            cv2.LINE_AA
        )

    cv2.addWeighted(
        fine_trails,
        0.65 * strength,
        frame,
        1.0,
        0,
        frame
    )

    # --------------------------------------------------------
    # CENTRAL ENERGY CORE
    # --------------------------------------------------------

    core_radius = int(8 + 35 * strength)

    core_layer = np.zeros_like(frame)

    cv2.circle(
        core_layer,
        (cx, cy),
        core_radius * 3,
        (0, 130, 30),
        -1,
        cv2.LINE_AA
    )

    cv2.circle(
        core_layer,
        (cx, cy),
        core_radius,
        BRIGHT_GREEN,
        -1,
        cv2.LINE_AA
    )

    cv2.circle(
        core_layer,
        (cx, cy),
        max(2, core_radius // 3),
        WHITE_GREEN,
        -1,
        cv2.LINE_AA
    )

    cv2.addWeighted(
        core_layer,
        0.45 + 0.4 * strength,
        frame,
        1.0,
        0,
        frame
    )

    # --------------------------------------------------------
    # ENERGY PARTICLES
    # --------------------------------------------------------

    random.seed(42)

    particle_count = int(180 * strength)

    for i in range(particle_count):

        angle = (
            i * 2.399
            + elapsed * 3.0
        )

        distance = (
            20
            + (i % 100) / 100
            * max_radius * expansion
        )

        x = int(
            cx + math.cos(angle) * distance
        )

        y = int(
            cy + math.sin(angle) * distance * 0.72
        )

        if 0 <= x < w and 0 <= y < h:

            size = random.choice([1, 1, 2, 3])

            cv2.circle(
                frame,
                (x, y),
                size,
                WHITE_GREEN,
                -1,
                cv2.LINE_AA
            )

    # --------------------------------------------------------
    # FINAL EMERALD SCREEN COVER
    # --------------------------------------------------------

    if progress >= 0.90:

        finish = smoothstep(
            (progress - 0.90) / 0.10
        )

        final_layer = np.zeros_like(frame)

        final_layer[:] = (0, 190, 25)

        cv2.addWeighted(
            final_layer,
            0.72 * finish,
            frame,
            1.0 - 0.72 * finish,
            0,
            frame
        )


# ============================================================
# CAMERA INITIALIZATION
# ============================================================

cap = cv2.VideoCapture(
    CAMERA_INDEX,
    cv2.CAP_AVFOUNDATION
)

cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)

if not cap.isOpened():
    print("ERROR: Camera not available.")
    raise SystemExit


# ============================================================
# STATE VARIABLES
# ============================================================

hand_is_active = False

open_counter = 0
closed_counter = 0

formation_progress = 0.0
wind_progress = 0.0

smoothed_center = None
smoothed_radius = None
smoothed_roll = 0.0

last_hand_detected = 0.0
last_hand_center = None

base_radius = 1.0

NEUTRAL_ANGLE = -90.0

start_time = time.time()
previous_time = time.time()

print("====================================")
print(" DR STRANGE - EMERALD MAGIC V4")
print("====================================")
print("Relaxed hand: MAGIC ACTIVE")
print("Half-open hand: MAGIC ACTIVE")
print("Open palm: MAGIC ACTIVE")
print("Closed fist: EMERALD VORTEX")
print("Clockwise: GROW")
print("Anticlockwise: SHRINK")
print("Vortex coverage: 3.5 seconds")
print("Press Q or ESC to exit")
print("====================================")


# ============================================================
# MAIN LOOP
# ============================================================

while True:

    success, frame = cap.read()

    if not success:
        print("Unable to read camera frame.")
        break

    frame = cv2.flip(frame, 1)

    current_time = time.time()
    elapsed = current_time - start_time

    dt = min(
        current_time - previous_time,
        0.05
    )

    previous_time = current_time

    h, w, _ = frame.shape

    rgb = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2RGB
    )

    results = hands.process(rgb)

    hand_detected = False
    fist_detected = False

    # ========================================================
    # HAND DETECTION
    # ========================================================

    if results.multi_hand_landmarks:

        hand_detected = True

        landmarks = results.multi_hand_landmarks[0].landmark

        last_hand_detected = current_time

        # FIST DETECTION
        fist_detected = detect_closed_fist(landmarks)

        if fist_detected:

            closed_counter += 1
            open_counter = 0

            if closed_counter >= CLOSED_FRAMES_REQUIRED:
                hand_is_active = False

        else:

            open_counter += 1
            closed_counter = 0

            if open_counter >= OPEN_FRAMES_REQUIRED:
                hand_is_active = True

        # PALM POSITION
        palm_x = int(
            (
                landmarks[0].x +
                landmarks[5].x +
                landmarks[9].x +
                landmarks[17].x
            ) / 4 * w
        )

        palm_y = int(
            (
                landmarks[0].y +
                landmarks[5].y +
                landmarks[9].y +
                landmarks[17].y
            ) / 4 * h
        )

        target_center = np.array(
            [palm_x, palm_y],
            dtype=np.float32
        )

        if smoothed_center is None:
            smoothed_center = target_center.copy()

        else:
            smoothed_center = (
                POSITION_SMOOTHING * target_center
                + (1 - POSITION_SMOOTHING) * smoothed_center
            )

        last_hand_center = (
            int(smoothed_center[0]),
            int(smoothed_center[1])
        )

        # BASE SIZE FROM PALM WIDTH
        palm_width = math.sqrt(
            (
                landmarks[5].x - landmarks[17].x
            ) ** 2 +
            (
                landmarks[5].y - landmarks[17].y
            ) ** 2
        ) * w

        base_radius = clamp(
            palm_width * BASE_RADIUS_MULTIPLIER,
            65,
            150
        )

        # WRIST ROLL
        wrist = landmarks[0]
        middle_mcp = landmarks[9]

        dx = middle_mcp.x - wrist.x
        dy = middle_mcp.y - wrist.y

        current_angle = math.degrees(
            math.atan2(dy, dx)
        )

        raw_roll = angle_difference(
            current_angle,
            NEUTRAL_ANGLE
        )

        smoothed_roll = lerp(
            smoothed_roll,
            raw_roll,
            ANGLE_SMOOTHING
        )

        # ROTATION TO SIZE
        normalized_roll = clamp(
            smoothed_roll / MAX_ROLL_ANGLE,
            -1.0,
            1.0
        )

        if normalized_roll >= 0:

            target_scale = (
                1.0
                + normalized_roll * (MAX_SCALE - 1.0)
            )

        else:

            target_scale = (
                1.0
                + normalized_roll * (1.0 - MIN_SCALE)
            )

        target_scale = clamp(
            target_scale,
            MIN_SCALE,
            MAX_SCALE
        )

        target_radius = base_radius * target_scale

        if smoothed_radius is None:
            smoothed_radius = target_radius

        else:
            smoothed_radius = lerp(
                smoothed_radius,
                target_radius,
                SIZE_SMOOTHING
            )

    # ========================================================
    # HAND LOST
    # ========================================================

    else:

        open_counter = 0
        closed_counter = 0

        if current_time - last_hand_detected > TRACKING_GRACE:

            hand_is_active = False

            smoothed_center = None
            smoothed_radius = None
            last_hand_center = None

            smoothed_roll = lerp(
                smoothed_roll,
                0.0,
                0.15
            )

    # ========================================================
    # CONFIRMED FIST
    # ========================================================

    confirmed_fist = (
        hand_detected
        and closed_counter >= CLOSED_FRAMES_REQUIRED
        and not hand_is_active
    )

    # ========================================================
    # MAGIC FORMATION
    # ========================================================

    if hand_is_active:
        formation_progress += dt / FORMATION_DURATION

    else:
        formation_progress -= dt / COLLAPSE_DURATION

    formation_progress = clamp(
        formation_progress,
        0.0,
        1.0
    )

    # ========================================================
    # EMERALD VORTEX CONTROLLER
    # ========================================================

    if confirmed_fist:
        wind_progress += dt / WIND_DURATION

    else:
        wind_progress -= dt / WIND_FADE_DURATION

    wind_progress = clamp(
        wind_progress,
        0.0,
        1.0
    )

    # ========================================================
    # DRAW MAGIC CIRCLE
    # ========================================================

    if (
        formation_progress > 0.001
        and last_hand_center is not None
        and smoothed_radius is not None
    ):

        draw_magic_circle(
            frame,
            last_hand_center,
            int(clamp(smoothed_radius, MIN_RADIUS, MAX_RADIUS)),
            elapsed * ANIMATION_SPEED,
            elapsed,
            formation_progress
        )

    # ========================================================
    # DRAW FULL-SCREEN VORTEX
    # ========================================================

    if wind_progress > 0.001:

        draw_green_wind(
            frame,
            wind_progress,
            elapsed
        )

    # ========================================================
    # HUD
    # ========================================================

    if hand_detected:

        if confirmed_fist:
            state_text = "EMERALD VORTEX ACTIVATED"
            state_color = BRIGHT_GREEN

        elif hand_is_active:
            state_text = "MAGIC ACTIVE"
            state_color = GREEN

        elif fist_detected:
            state_text = "FIST DETECTING..."
            state_color = (0, 150, 255)

        else:
            state_text = "HAND DETECTED"
            state_color = BRIGHT_GREEN

    else:

        state_text = "SHOW YOUR HAND"
        state_color = GREEN

    cv2.putText(
        frame,
        state_text,
        (20, 35),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.60,
        state_color,
        2,
        cv2.LINE_AA
    )

    # MAGIC PROGRESS BAR
    bar_width = 180

    magic_filled = int(
        bar_width * formation_progress
    )

    cv2.rectangle(
        frame,
        (20, 65),
        (20 + bar_width, 76),
        DARK_GREEN,
        1
    )

    cv2.rectangle(
        frame,
        (20, 65),
        (20 + magic_filled, 76),
        GREEN,
        -1
    )

    cv2.putText(
        frame,
        f"MAGIC: {int(formation_progress * 100)}%",
        (20, 100),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        BRIGHT_GREEN,
        1,
        cv2.LINE_AA
    )

    # VORTEX PROGRESS BAR
    wind_filled = int(
        bar_width * wind_progress
    )

    cv2.rectangle(
        frame,
        (20, 120),
        (20 + bar_width, 131),
        DARK_GREEN,
        1
    )

    cv2.rectangle(
        frame,
        (20, 120),
        (20 + wind_filled, 131),
        BRIGHT_GREEN,
        -1
    )

    cv2.putText(
        frame,
        f"VORTEX: {int(wind_progress * 100)}%",
        (20, 155),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        BRIGHT_GREEN,
        1,
        cv2.LINE_AA
    )

    # ========================================================
    # DISPLAY
    # ========================================================

    cv2.imshow(
        "DR STRANGE - EMERALD MAGIC V4",
        frame
    )

    key = cv2.waitKey(1) & 0xFF

    if key == ord("q") or key == 27:
        break


# ============================================================
# CLEANUP
# ============================================================

cap.release()
hands.close()
cv2.destroyAllWindows()

print("Emerald magic system stopped.")
