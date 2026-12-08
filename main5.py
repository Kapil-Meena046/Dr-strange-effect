
import cv2
import mediapipe as mp
import numpy as np
import math
import time
import random

# ============================================================
# DR STRANGE V8
# DUAL HAND MAGIC CIRCLES + EMERALD VORTEX + CINEMATIC EXIT
# ============================================================

# -------------------- CAMERA / MEDIAPIPE --------------------

CAMERA_INDEX = 1

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

hands_detector = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=2,
    model_complexity=1,
    min_detection_confidence=0.65,
    min_tracking_confidence=0.65
)

# -------------------- CONFIGURATION --------------------

MAX_HANDS = 2

GREEN = (40, 255, 100)
BRIGHT_GREEN = (100, 255, 150)
DARK_GREEN = (0, 100, 35)
WHITE_GREEN = (180, 255, 200)

CIRCLE_FORM_TIME = 1.2
CIRCLE_COLLAPSE_TIME = 0.65

VORTEX_BUILD_TIME = 3.5
EXIT_DURATION = 3.4

WINDOW_NAME = "DR STRANGE - EMERALD MAGIC"

# -------------------- GLOBAL STATE --------------------

vortex_progress = 0.0
vortex_exit_start = None
vortex_was_active = False
vortex_exit_active = False

dual_fist_mode = False
fist_centers = []

start_time = time.time()

# ============================================================
# BASIC HELPERS
# ============================================================

def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def lerp(a, b, amount):
    return a + (b - a) * amount


def smoothstep(value):
    value = clamp(value, 0.0, 1.0)
    return value * value * (3 - 2 * value)


def distance(p1, p2):
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def angle_difference(a, b):
    return (a - b + 180) % 360 - 180


def rotate_point(cx, cy, radius, angle):
    return (
        int(cx + radius * math.cos(angle)),
        int(cy + radius * math.sin(angle))
    )


def add_glow(frame, center, radius, color, intensity=0.5):
    glow = frame.copy()

    cv2.circle(
        glow,
        center,
        max(1, int(radius)),
        color,
        -1,
        cv2.LINE_AA
    )

    cv2.addWeighted(
        glow,
        intensity,
        frame,
        1 - intensity,
        0,
        frame
    )


# ============================================================
# HAND STATE
# ============================================================

def create_hand_state():
    return {
        "active": False,
        "formation": 0.0,
        "center": None,
        "radius": 0.0,
        "roll": 0.0,
        "base_radius": 0.0,
        "last_seen": time.time(),
        "fist": False,
        "fist_frames": 0,
        "open_frames": 0
    }


hand_states = {
    "Left": create_hand_state(),
    "Right": create_hand_state()
}


# ============================================================
# FIST DETECTION
# ============================================================

def detect_closed_fist(landmarks):
    """
    Detect a fist using fingertip distance from the palm.

    A compact hand is classified as a closed fist.
    """

    wrist = landmarks[0]
    palm = landmarks[9]

    palm_center = np.array([palm.x, palm.y])

    finger_tips = [8, 12, 16, 20]
    finger_pips = [6, 10, 14, 18]

    folded = 0

    for tip_id, pip_id in zip(finger_tips, finger_pips):
        tip = landmarks[tip_id]
        pip = landmarks[pip_id]

        tip_point = np.array([tip.x, tip.y])
        pip_point = np.array([pip.x, pip.y])

        tip_distance = np.linalg.norm(tip_point - palm_center)
        pip_distance = np.linalg.norm(pip_point - palm_center)

        if tip_distance < pip_distance * 1.05:
            folded += 1

    # Thumb check
    thumb_tip = landmarks[4]
    thumb_ip = landmarks[3]

    thumb_tip_point = np.array([thumb_tip.x, thumb_tip.y])
    thumb_ip_point = np.array([thumb_ip.x, thumb_ip.y])

    thumb_folded = (
        np.linalg.norm(thumb_tip_point - palm_center)
        < np.linalg.norm(thumb_ip_point - palm_center) * 1.1
    )

    return folded >= 3 and thumb_folded


# ============================================================
# DRAWING PRIMITIVES
# ============================================================

def draw_ring(frame, center, radius, color, thickness=1):
    cv2.circle(
        frame,
        center,
        max(1, int(radius)),
        color,
        thickness,
        cv2.LINE_AA
    )


def draw_arc(frame, center, radius, start_angle, end_angle,
             color, thickness=1):

    points = []

    for angle in np.linspace(start_angle, end_angle, 70):
        rad = math.radians(angle)

        points.append([
            int(center[0] + radius * math.cos(rad)),
            int(center[1] + radius * math.sin(rad))
        ])

    if len(points) > 1:
        cv2.polylines(
            frame,
            [np.array(points, dtype=np.int32)],
            False,
            color,
            thickness,
            cv2.LINE_AA
        )


def draw_polygon(frame, points, color, thickness=1):
    points = np.array(points, dtype=np.int32)

    cv2.polylines(
        frame,
        [points],
        True,
        color,
        thickness,
        cv2.LINE_AA
    )


# ============================================================
# MYSTIC RUNES
# ============================================================

RUNE_SYMBOLS = [
    "ᚠ", "ᚢ", "ᚦ", "ᚨ", "ᚱ", "ᚲ",
    "ᚷ", "ᚹ", "ᚺ", "ᚾ", "ᛁ", "ᛃ",
    "ᛇ", "ᛈ", "ᛉ", "ᛊ", "ᛏ", "ᛒ"
]


def draw_rune_band(frame, center, radius, rotation, intensity=1.0):

    rune_count = len(RUNE_SYMBOLS)

    for i, symbol in enumerate(RUNE_SYMBOLS):

        angle = (
            (360 / rune_count) * i
            + rotation
        )

        rad = math.radians(angle)

        x = int(center[0] + radius * math.cos(rad))
        y = int(center[1] + radius * math.sin(rad))

        cv2.circle(
            frame,
            (x, y),
            2,
            GREEN,
            -1,
            cv2.LINE_AA
        )

        # Small geometric rune marks
        inner = rotate_point(x, y, 5, rad + math.pi / 2)
        outer = rotate_point(x, y, 10, rad + math.pi / 2)

        cv2.line(
            frame,
            inner,
            outer,
            BRIGHT_GREEN,
            1,
            cv2.LINE_AA
        )


# ============================================================
# ORNAMENTAL DETAILS
# ============================================================

def draw_ornamental_arcs(frame, center, radius, rotation):

    for i in range(8):

        start = i * 45 + rotation
        end = start + 24

        draw_arc(
            frame,
            center,
            radius * 0.87,
            start,
            end,
            GREEN,
            2
        )

        draw_arc(
            frame,
            center,
            radius * 0.92,
            start + 5,
            end - 5,
            DARK_GREEN,
            1
        )


def draw_triangles(frame, center, radius, rotation):

    for offset in [0, 60]:

        points = []

        for i in range(3):

            angle = math.radians(
                rotation + offset + i * 120
            )

            points.append([
                int(center[0] + radius * math.cos(angle)),
                int(center[1] + radius * math.sin(angle))
            ])

        draw_polygon(
            frame,
            points,
            GREEN,
            1
        )


def draw_mandala(frame, center, radius, rotation):

    for i in range(12):

        angle = rotation + i * 30

        p1 = rotate_point(
            center[0],
            center[1],
            radius * 0.2,
            math.radians(angle)
        )

        p2 = rotate_point(
            center[0],
            center[1],
            radius * 0.48,
            math.radians(angle + 12)
        )

        p3 = rotate_point(
            center[0],
            center[1],
            radius * 0.2,
            math.radians(angle + 24)
        )

        cv2.polylines(
            frame,
            [np.array([p1, p2, p3], dtype=np.int32)],
            False,
            BRIGHT_GREEN,
            1,
            cv2.LINE_AA
        )


# ============================================================
# ORBITING MINI RING
# ============================================================

def draw_outer_orbit_details(frame, center, radius, rotation, t):

    orbit_radius = radius * 1.12

    orbit_angle = math.radians(rotation * 1.7)

    orbit_x = int(
        center[0] + orbit_radius * math.cos(orbit_angle)
    )

    orbit_y = int(
        center[1] + orbit_radius * math.sin(orbit_angle)
    )

    orbit_center = (orbit_x, orbit_y)

    # Main orbit ring
    cv2.circle(
        frame,
        orbit_center,
        max(3, int(radius * 0.075)),
        BRIGHT_GREEN,
        1,
        cv2.LINE_AA
    )

    # Inner orbit ring
    cv2.circle(
        frame,
        orbit_center,
        max(2, int(radius * 0.04)),
        GREEN,
        1,
        cv2.LINE_AA
    )

    # Three trailing particles
    for i in range(3):

        trail_angle = orbit_angle - (i + 1) * 0.18

        trail_x = int(
            center[0] + orbit_radius * math.cos(trail_angle)
        )

        trail_y = int(
            center[1] + orbit_radius * math.sin(trail_angle)
        )

        cv2.circle(
            frame,
            (trail_x, trail_y),
            max(1, 4 - i),
            GREEN,
            -1,
            cv2.LINE_AA
        )


# ============================================================
# MAGIC PARTICLES
# ============================================================

def draw_particles(frame, center, radius, rotation, t):

    for i in range(24):

        angle = math.radians(
            i * 15 + rotation * 1.5
        )

        pulse = math.sin(t * 3 + i) * 0.08

        particle_radius = radius * (
            0.72 + pulse
        )

        x = int(
            center[0] + particle_radius * math.cos(angle)
        )

        y = int(
            center[1] + particle_radius * math.sin(angle)
        )

        size = 2 if i % 3 else 3

        cv2.circle(
            frame,
            (x, y),
            size,
            BRIGHT_GREEN,
            -1,
            cv2.LINE_AA
        )


# ============================================================
# ENERGY CORE
# ============================================================

def draw_energy_core(frame, center, radius, t):

    pulse = 1 + 0.12 * math.sin(t * 4)

    core_radius = max(2, int(radius * 0.10 * pulse))

    add_glow(
        frame,
        center,
        core_radius * 2,
        GREEN,
        0.25
    )

    cv2.circle(
        frame,
        center,
        core_radius,
        BRIGHT_GREEN,
        2,
        cv2.LINE_AA
    )

    cv2.circle(
        frame,
        center,
        max(2, core_radius // 3),
        WHITE_GREEN,
        -1,
        cv2.LINE_AA
    )


# ============================================================
# COMPLETE MAGIC CIRCLE
# ============================================================

def draw_magic_circle(frame, center, radius, t, hand_offset=0):

    rotation = t * 65 + hand_offset

    radius = max(10, int(radius))

    # Outer glow
    add_glow(
        frame,
        center,
        radius,
        DARK_GREEN,
        0.08
    )

    # Main outer rings
    draw_ring(frame, center, radius, GREEN, 2)
    draw_ring(frame, center, radius * 0.96, BRIGHT_GREEN, 1)
    draw_ring(frame, center, radius * 0.88, GREEN, 1)

    # Rotating ring sections
    draw_arc(
        frame,
        center,
        radius * 0.80,
        rotation,
        rotation + 210,
        BRIGHT_GREEN,
        2
    )

    draw_arc(
        frame,
        center,
        radius * 0.74,
        -rotation,
        -rotation + 160,
        GREEN,
        2
    )

    draw_ring(
        frame,
        center,
        radius * 0.65,
        DARK_GREEN,
        1
    )

    # Rune band
    draw_rune_band(
        frame,
        center,
        radius * 0.83,
        rotation
    )

    # Geometry
    draw_ornamental_arcs(
        frame,
        center,
        radius,
        rotation
    )

    draw_triangles(
        frame,
        center,
        radius * 0.58,
        rotation
    )

    draw_mandala(
        frame,
        center,
        radius * 0.52,
        -rotation
    )

    # Inner circles
    draw_ring(
        frame,
        center,
        radius * 0.38,
        BRIGHT_GREEN,
        1
    )

    draw_ring(
        frame,
        center,
        radius * 0.25,
        GREEN,
        2
    )

    # Energy core
    draw_energy_core(
        frame,
        center,
        radius,
        t
    )

    # Particles and orbital detail
    draw_particles(
        frame,
        center,
        radius,
        rotation,
        t
    )

    draw_outer_orbit_details(
        frame,
        center,
        radius,
        rotation,
        t
    )


# ============================================================
# VORTEX BACKGROUND
# ============================================================

def draw_green_wind(frame, progress, t, dual_mode=False):

    h, w = frame.shape[:2]

    cx = w // 2
    cy = h // 2

    progress = clamp(progress, 0, 1)

    if progress <= 0:
        return

    overlay = frame.copy()

    # Emerald atmospheric layer
    overlay[:] = (0, 35, 10)

    alpha = 0.28 * progress

    cv2.addWeighted(
        overlay,
        alpha,
        frame,
        1 - alpha,
        0,
        frame
    )

    # Rotating spiral ribbons
    spiral_count = 8

    for ribbon in range(spiral_count):

        points = []

        for i in range(180):

            fraction = i / 179

            angle = (
                fraction * math.pi * 5
                + ribbon * math.pi * 2 / spiral_count
                + t * 1.2
            )

            spiral_radius = (
                20 + fraction * max(w, h) * 0.72
            )

            x = int(
                cx + spiral_radius * math.cos(angle)
            )

            y = int(
                cy + spiral_radius * math.sin(angle)
            )

            points.append([x, y])

        cv2.polylines(
            frame,
            [np.array(points, dtype=np.int32)],
            False,
            GREEN,
            2,
            cv2.LINE_AA
        )

    # Central rotating rings
    for i in range(5):

        radius = int(
            (80 + i * 35) * (0.6 + progress * 0.4)
        )

        draw_arc(
            frame,
            (cx, cy),
            radius,
            t * 100 + i * 65,
            t * 100 + i * 65 + 240,
            BRIGHT_GREEN,
            2
        )

    # Dual-fist energy convergence
    if dual_mode and len(fist_centers) >= 2:

        left = fist_centers[0]
        right = fist_centers[1]

        for i in range(4):

            offset = math.sin(t * 5 + i) * 18

            cv2.line(
                frame,
                (left[0], left[1] + int(offset)),
                (cx, cy),
                BRIGHT_GREEN,
                2,
                cv2.LINE_AA
            )

            cv2.line(
                frame,
                (right[0], right[1] - int(offset)),
                (cx, cy),
                BRIGHT_GREEN,
                2,
                cv2.LINE_AA
            )

    # Floating energy particles
    for i in range(65):

        angle = i * 2.399 + t * 1.8

        particle_radius = (
            40 + (i * 37 + int(t * 80)) % max(100, int(w * 0.7))
        )

        x = int(
            cx + particle_radius * math.cos(angle)
        )

        y = int(
            cy + particle_radius * math.sin(angle)
        )

        if 0 <= x < w and 0 <= y < h:

            cv2.circle(
                frame,
                (x, y),
                2 if i % 4 else 3,
                BRIGHT_GREEN,
                -1,
                cv2.LINE_AA
            )


# ============================================================
# CINEMATIC EXIT ANIMATION
# ============================================================

def draw_cinematic_exit(frame, progress, t):

    h, w = frame.shape[:2]

    cx = w // 2
    cy = h // 2

    progress = clamp(progress, 0, 1)

    # Phase 1: vortex energy pulls inward
    if progress < 0.45:

        phase = progress / 0.45

        inward = smoothstep(phase)

        overlay = frame.copy()

        overlay[:] = (0, 30, 8)

        cv2.addWeighted(
            overlay,
            0.24 * (1 - inward),
            frame,
            0.76 + 0.24 * inward,
            0,
            frame
        )

        # Spiral ribbons contract toward the center
        for ribbon in range(12):

            points = []

            for i in range(120):

                fraction = i / 119

                angle = (
                    fraction * math.pi * 4
                    + ribbon * math.pi / 6
                    - t * 3
                )

                radius = (
                    20
                    + fraction * max(w, h) * 0.55
                ) * (1 - inward * 0.85)

                x = int(cx + radius * math.cos(angle))
                y = int(cy + radius * math.sin(angle))

                points.append([x, y])

            cv2.polylines(
                frame,
                [np.array(points, dtype=np.int32)],
                False,
                GREEN,
                2,
                cv2.LINE_AA
            )

        # Bright center sphere
        sphere_radius = int(
            12 + inward * 48
        )

        add_glow(
            frame,
            (cx, cy),
            sphere_radius * 2,
            GREEN,
            0.45
        )

        cv2.circle(
            frame,
            (cx, cy),
            sphere_radius,
            BRIGHT_GREEN,
            2,
            cv2.LINE_AA
        )

        cv2.circle(
            frame,
            (cx, cy),
            max(2, sphere_radius // 3),
            WHITE_GREEN,
            -1,
            cv2.LINE_AA
        )

    # Phase 2: emerald sphere collapses and shockwave expands
    elif progress < 0.72:

        phase = (progress - 0.45) / 0.27

        sphere_radius = int(
            60 * (1 - smoothstep(phase)) + 4
        )

        add_glow(
            frame,
            (cx, cy),
            sphere_radius * 3,
            GREEN,
            0.4 * (1 - phase)
        )

        cv2.circle(
            frame,
            (cx, cy),
            max(2, sphere_radius),
            BRIGHT_GREEN,
            2,
            cv2.LINE_AA
        )

        # Expanding shockwave
        shock_radius = int(
            phase * max(w, h) * 0.65
        )

        shock_thickness = max(
            1,
            int(7 * (1 - phase))
        )

        cv2.circle(
            frame,
            (cx, cy),
            shock_radius,
            BRIGHT_GREEN,
            shock_thickness,
            cv2.LINE_AA
        )

        cv2.circle(
            frame,
            (cx, cy),
            int(shock_radius * 0.94),
            GREEN,
            1,
            cv2.LINE_AA
        )

    # Phase 3: outward particle explosion
    else:

        phase = (progress - 0.72) / 0.28

        fade = 1 - smoothstep(phase)

        for i in range(100):

            angle = i * 2.399

            speed = (
                80 + (i % 11) * 24
            )

            travel = phase * speed * 3

            x = int(
                cx + travel * math.cos(angle)
            )

            y = int(
                cy + travel * math.sin(angle)
            )

            if 0 <= x < w and 0 <= y < h:

                cv2.circle(
                    frame,
                    (x, y),
                    2,
                    (
                        int(30 * fade),
                        int(255 * fade),
                        int(100 * fade)
                    ),
                    -1,
                    cv2.LINE_AA
                )

        # Final fading emerald flash
        flash = int(
            90 * (1 - phase)
        )

        if flash > 0:

            flash_layer = np.zeros_like(frame)

            flash_layer[:] = (0, flash, 10)

            cv2.addWeighted(
                flash_layer,
                0.20 * fade,
                frame,
                1,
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

if not cap.isOpened():
    raise RuntimeError(
        f"Could not open camera index {CAMERA_INDEX}. "
        "Check your camera permission and camera index."
    )

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)


# ============================================================
# MAIN LOOP
# ============================================================

print("DR STRANGE V8 STARTED")
print("Open your hand to create a magic circle.")
print("Close one or both fists to activate the vortex.")
print("Open all fists to trigger the cinematic exit.")
print("Press Q or ESC to quit.")

while True:

    success, frame = cap.read()

    if not success:
        print("Camera frame could not be read.")
        break

    frame = cv2.flip(frame, 1)

    h, w = frame.shape[:2]

    t = time.time() - start_time

    rgb = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2RGB
    )

    results = hands_detector.process(rgb)

    current_fists = []
    fist_centers = []

    detected_hands = set()

    # --------------------------------------------------------
    # PROCESS HANDS
    # --------------------------------------------------------

    if results.multi_hand_landmarks:

        for hand_landmarks, handedness in zip(
            results.multi_hand_landmarks,
            results.multi_handedness
        ):

            hand_key = handedness.classification[0].label

            if hand_key not in hand_states:
                continue

            detected_hands.add(hand_key)

            state = hand_states[hand_key]

            landmarks = hand_landmarks.landmark

            # Palm center
            palm_x = int(
                landmarks[9].x * w
            )

            palm_y = int(
                landmarks[9].y * h
            )

            target_center = (
                palm_x,
                palm_y
            )

            # Palm width
            palm_width = distance(
                (
                    landmarks[5].x * w,
                    landmarks[5].y * h
                ),
                (
                    landmarks[17].x * w,
                    landmarks[17].y * h
                )
            )

            target_radius = clamp(
                palm_width * 1.75,
                70,
                250
            )

            # Wrist rotation
            wrist = landmarks[0]
            middle_mcp = landmarks[9]

            dx = middle_mcp.x - wrist.x
            dy = middle_mcp.y - wrist.y

            wrist_angle = math.degrees(
                math.atan2(dy, dx)
            )

            # Convert hand rotation into a size factor
            rotation_difference = angle_difference(
                wrist_angle,
                -90
            )

            rotation_factor = clamp(
                1.5 + rotation_difference / 90,
                0.5,
                2.5
            )

            target_radius *= rotation_factor

            # Fist detection with confirmation frames
            is_fist = detect_closed_fist(landmarks)

            if is_fist:

                state["fist_frames"] += 1
                state["open_frames"] = 0

            else:

                state["open_frames"] += 1
                state["fist_frames"] = 0

            confirmed_fist = (
                state["fist_frames"] >= 3
            )

            state["fist"] = confirmed_fist

            if confirmed_fist:

                current_fists.append(hand_key)

                fist_centers.append(
                    target_center
                )

                # Collapse this hand's circle
                state["formation"] = max(
                    0,
                    state["formation"] -
                    1 / (CIRCLE_COLLAPSE_TIME * 30)
                )

            else:

                # Open hand creates its circle
                state["formation"] = min(
                    1,
                    state["formation"] +
                    1 / (CIRCLE_FORM_TIME * 30)
                )

            state["active"] = (
                state["formation"] > 0.03
            )

            state["last_seen"] = time.time()

            # Smooth hand position
            if state["center"] is None:

                state["center"] = target_center

            else:

                state["center"] = (
                    int(lerp(
                        state["center"][0],
                        target_center[0],
                        0.35
                    )),
                    int(lerp(
                        state["center"][1],
                        target_center[1],
                        0.35
                    ))
                )

            # Smooth circle size
            state["radius"] = lerp(
                state["radius"],
                target_radius,
                0.20
            )

            # Draw hand tracking skeleton
            mp_drawing.draw_landmarks(
                frame,
                hand_landmarks,
                mp_hands.HAND_CONNECTIONS,
                mp_drawing.DrawingSpec(
                    color=(30, 120, 50),
                    thickness=1,
                    circle_radius=2
                ),
                mp_drawing.DrawingSpec(
                    color=(40, 220, 100),
                    thickness=2,
                    circle_radius=2
                )
            )

    # --------------------------------------------------------
    # REMOVE LOST HANDS GRADUALLY
    # --------------------------------------------------------

    for hand_key, state in hand_states.items():

        if hand_key not in detected_hands:

            state["fist"] = False
            state["fist_frames"] = 0
            state["open_frames"] = 0

            state["formation"] = max(
                0,
                state["formation"] -
                1 / (CIRCLE_COLLAPSE_TIME * 30)
            )

            state["active"] = (
                state["formation"] > 0.03
            )

    # --------------------------------------------------------
    # VORTEX STATE MANAGEMENT
    # --------------------------------------------------------

    any_fist = len(current_fists) > 0

    dual_fist_mode = (
        len(current_fists) == 2
    )

    if any_fist:

        # A new fist activation cancels an ongoing exit
        vortex_exit_active = False
        vortex_exit_start = None

        vortex_was_active = True

        vortex_progress = min(
            1,
            vortex_progress + 1 / (VORTEX_BUILD_TIME * 30)
        )

    else:

        # Trigger exit once, after all fists are released
        if vortex_was_active and not vortex_exit_active:

            vortex_exit_active = True
            vortex_exit_start = time.time()

            vortex_was_active = False

        if vortex_exit_active:

            exit_elapsed = (
                time.time() - vortex_exit_start
            )

            exit_progress = clamp(
                exit_elapsed / EXIT_DURATION,
                0,
                1
            )

            if exit_progress >= 1:

                vortex_exit_active = False
                vortex_exit_start = None

                vortex_progress = 0

    # --------------------------------------------------------
    # DRAW FULL-SCREEN VORTEX
    # --------------------------------------------------------

    if any_fist:

        draw_green_wind(
            frame,
            vortex_progress,
            t,
            dual_mode=dual_fist_mode
        )

    # --------------------------------------------------------
    # DRAW CINEMATIC EXIT
    # --------------------------------------------------------

    elif vortex_exit_active:

        exit_elapsed = (
            time.time() - vortex_exit_start
        )

        exit_progress = clamp(
            exit_elapsed / EXIT_DURATION,
            0,
            1
        )

        draw_cinematic_exit(
            frame,
            exit_progress,
            t
        )

    # --------------------------------------------------------
    # DRAW EACH HAND'S MAGIC CIRCLE
    # --------------------------------------------------------

    for hand_key, state in hand_states.items():

        if (
            state["active"]
            and state["center"] is not None
            and state["formation"] > 0.03
        ):

            radius = (
                state["radius"] *
                state["formation"]
            )

            hand_offset = (
                0 if hand_key == "Left" else 180
            )

            draw_magic_circle(
                frame,
                state["center"],
                radius,
                t,
                hand_offset
            )

    # --------------------------------------------------------
    # HUD
    # --------------------------------------------------------

    active_circle_count = sum(
        1 for state in hand_states.values()
        if state["active"]
    )

    cv2.putText(
        frame,
        "DR STRANGE V8",
        (25, 35),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.75,
        BRIGHT_GREEN,
        2,
        cv2.LINE_AA
    )

    cv2.putText(
        frame,
        f"HANDS: {len(detected_hands)}",
        (25, 70),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        GREEN,
        1,
        cv2.LINE_AA
    )

    cv2.putText(
        frame,
        f"MAGIC CIRCLES: {active_circle_count}",
        (25, 100),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        GREEN,
        1,
        cv2.LINE_AA
    )

    left_status = (
        "FIST" if hand_states["Left"]["fist"]
        else "OPEN"
    )

    right_status = (
        "FIST" if hand_states["Right"]["fist"]
        else "OPEN"
    )

    cv2.putText(
        frame,
        f"LEFT HAND: {left_status}",
        (25, 135),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        BRIGHT_GREEN,
        1,
        cv2.LINE_AA
    )

    cv2.putText(
        frame,
        f"RIGHT HAND: {right_status}",
        (25, 165),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        BRIGHT_GREEN,
        1,
        cv2.LINE_AA
    )

    if any_fist:

        vortex_text = (
            "DUAL HAND VORTEX"
            if dual_fist_mode
            else "EMERALD VORTEX"
        )

        cv2.putText(
            frame,
            vortex_text,
            (w // 2 - 150, 45),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            BRIGHT_GREEN,
            2,
            cv2.LINE_AA
        )

    elif vortex_exit_active:

        cv2.putText(
            frame,
            "DIMENSIONAL COLLAPSE",
            (w // 2 - 180, 45),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            BRIGHT_GREEN,
            2,
            cv2.LINE_AA
        )

    # --------------------------------------------------------
    # DISPLAY
    # --------------------------------------------------------

    cv2.imshow(
        WINDOW_NAME,
        frame
    )

    key = cv2.waitKey(1) & 0xFF

    if key == ord("q") or key == 27:
        break


# ============================================================
# CLEANUP
# ============================================================

cap.release()

hands_detector.close()

cv2.destroyAllWindows()

print("DR STRANGE V8 CLOSED")
