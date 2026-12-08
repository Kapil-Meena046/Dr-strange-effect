
import cv2
import mediapipe as mp
import numpy as np
import math
import time

# ============================================================
# DR STRANGE - ANCIENT MYSTIC V7
# DUAL HAND + ORBITAL ENERGY RINGS
# MacBook Air M2 | Python 3.12
# ============================================================

# CAMERA
CAMERA_INDEX = 1
FRAME_WIDTH = 640
FRAME_HEIGHT = 480

# MEDIAPIPE
MAX_HANDS = 2
DETECTION_CONFIDENCE = 0.45
TRACKING_CONFIDENCE = 0.60

# HAND DETECTION
OPEN_FRAMES_REQUIRED = 3
CLOSED_FRAMES_REQUIRED = 8
TRACKING_GRACE = 0.50

# FORMATION
FORMATION_DURATION = 5.0
COLLAPSE_DURATION = 0.85

# SMOOTHING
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

# ROTATION SPEED
ANIMATION_SPEED = 140.0

# ORBITAL DETAILS
ORBIT_DOT_COUNT = 32
ORBIT_SPEED = 65.0
ORBIT_RADIUS_MULTIPLIER = 1.055
MINI_RING_SIZE = 0.035

# VORTEX
WIND_DURATION = 3.5
WIND_FADE_DURATION = 1.0
WIND_MAX_ALPHA = 0.96

# COLORS - BGR
GREEN = (35, 255, 125)
DARK_GREEN = (10, 130, 65)
BRIGHT_GREEN = (100, 255, 170)
WHITE_GREEN = (180, 255, 210)
SOFT_GREEN = (45, 190, 105)
WIND_GREEN = (0, 190, 25)

# ============================================================
# MEDIAPIPE
# ============================================================

mp_hands = mp.solutions.hands

hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=MAX_HANDS,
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
# FIST DETECTION
# ============================================================

def detect_closed_fist(landmarks):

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

        if tip_to_mcp < pip_to_mcp * 1.20:
            curled_count += 1

        if tip_to_palm / palm_width < 0.95:
            palm_fold_count += 1

    thumb_tip = landmarks[4]

    thumb_to_palm = math.sqrt(
        (thumb_tip.x - palm_x) ** 2 +
        (thumb_tip.y - palm_y) ** 2
    ) / palm_width

    return (
        curled_count >= 3
        and palm_fold_count >= 3
        and thumb_to_palm < 0.90
    )


# ============================================================
# BASIC CIRCLE DRAWING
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


def draw_arc(
    frame,
    center,
    radius,
    start_angle,
    end_angle,
    color,
    thickness=1
):

    if radius < 2:
        return

    cv2.ellipse(
        frame,
        center,
        (radius, radius),
        0,
        int(start_angle),
        int(end_angle),
        color,
        thickness,
        cv2.LINE_AA
    )


def draw_polygon(
    frame,
    center,
    radius,
    sides,
    angle,
    color=GREEN,
    thickness=1
):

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

    cv2.polylines(
        frame,
        [np.array(points, dtype=np.int32)],
        True,
        color,
        thickness,
        cv2.LINE_AA
    )


# ============================================================
# ANCIENT MYSTIC RUNE BAND
# ============================================================

def draw_rune_band(
    frame,
    center,
    radius,
    angle,
    count=28,
    scale=1.0
):

    cx, cy = center

    for i in range(count):

        a = math.radians(
            angle + i * 360.0 / count
        )

        rx = cx + math.cos(a) * radius
        ry = cy + math.sin(a) * radius

        tx = -math.sin(a)
        ty = math.cos(a)

        nx = math.cos(a)
        ny = math.sin(a)

        size = 5.0 * scale

        def point(tangent, radial):
            return (
                int(rx + tx * tangent + nx * radial),
                int(ry + ty * tangent + ny * radial)
            )

        glyph = i % 4

        if glyph == 0:

            cv2.line(
                frame,
                point(-size, -size),
                point(size, size),
                GREEN,
                1,
                cv2.LINE_AA
            )

            cv2.line(
                frame,
                point(-size, size),
                point(size, -size),
                BRIGHT_GREEN,
                1,
                cv2.LINE_AA
            )

        elif glyph == 1:

            pts = [
                point(-size, -size),
                point(size, -size),
                point(size, size)
            ]

            cv2.polylines(
                frame,
                [np.array(pts, dtype=np.int32)],
                False,
                GREEN,
                1,
                cv2.LINE_AA
            )

            cv2.circle(
                frame,
                point(0, 0),
                2,
                BRIGHT_GREEN,
                -1,
                cv2.LINE_AA
            )

        elif glyph == 2:

            pts = [
                point(0, -size * 1.4),
                point(size, 0),
                point(0, size * 1.4),
                point(-size, 0)
            ]

            cv2.polylines(
                frame,
                [np.array(pts, dtype=np.int32)],
                True,
                GREEN,
                1,
                cv2.LINE_AA
            )

        else:

            pts = [
                point(-size, 0),
                point(0, -size),
                point(size, 0)
            ]

            cv2.polylines(
                frame,
                [np.array(pts, dtype=np.int32)],
                False,
                BRIGHT_GREEN,
                1,
                cv2.LINE_AA
            )

        dot = point(0, size * 1.9)

        cv2.circle(
            frame,
            dot,
            1,
            SOFT_GREEN,
            -1,
            cv2.LINE_AA
        )


# ============================================================
# CURVED ORNAMENTAL ARCS
# ============================================================

def draw_ornamental_arcs(
    frame,
    center,
    radius,
    angle,
    count=8
):

    cx, cy = center

    for i in range(count):

        base = angle + i * (360 / count)

        draw_arc(
            frame,
            center,
            int(radius),
            base,
            base + 25,
            GREEN,
            2
        )

        draw_arc(
            frame,
            center,
            int(radius * 0.94),
            base + 5,
            base + 20,
            BRIGHT_GREEN,
            1
        )

        for offset in (0, 25):

            a = math.radians(base + offset)

            x = int(cx + math.cos(a) * radius)
            y = int(cy + math.sin(a) * radius)

            cv2.circle(
                frame,
                (x, y),
                2,
                BRIGHT_GREEN,
                -1,
                cv2.LINE_AA
            )


# ============================================================
# INNER SACRED GEOMETRY
# ============================================================

def draw_triangles(frame, center, radius, angle):

    draw_polygon(
        frame, center,
        radius * 0.67,
        3, angle, GREEN, 2
    )

    draw_polygon(
        frame, center,
        radius * 0.67,
        3, angle + 180, GREEN, 2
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


# ============================================================
# PARTICLES
# ============================================================

def draw_particles(
    frame,
    center,
    radius,
    elapsed,
    progress,
    hand_offset=0
):

    cx, cy = center

    for i in range(int(48 * progress)):

        angle = math.radians(
            i * 137.5 + elapsed * 65 + hand_offset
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


# ============================================================
# NEW: OUTER FLOATING DOTS + ORBITING MINI-RING
# ============================================================

def draw_outer_orbit_details(
    frame,
    center,
    radius,
    elapsed,
    progress,
    hand_offset=0
):

    if progress <= 0:
        return

    cx, cy = center

    # --------------------------------------------------------
    # FLOATING OUTER DOTS
    # --------------------------------------------------------

    for i in range(ORBIT_DOT_COUNT):

        angle = math.radians(
            i * 360 / ORBIT_DOT_COUNT
            + elapsed * 9
            + hand_offset
        )

        pulse = (
            0.65
            + 0.35 * math.sin(elapsed * 3.0 + i)
        )

        dot_radius = radius * ORBIT_RADIUS_MULTIPLIER

        x = int(cx + math.cos(angle) * dot_radius)
        y = int(cy + math.sin(angle) * dot_radius)

        dot_size = max(
            1,
            int(2.2 * pulse * progress)
        )

        if 0 <= x < frame.shape[1] and 0 <= y < frame.shape[0]:

            cv2.circle(
                frame,
                (x, y),
                dot_size + 2,
                DARK_GREEN,
                -1,
                cv2.LINE_AA
            )

            cv2.circle(
                frame,
                (x, y),
                dot_size,
                BRIGHT_GREEN,
                -1,
                cv2.LINE_AA
            )

    # --------------------------------------------------------
    # ORBITING MINI MAGIC RING
    # --------------------------------------------------------

    orbit_angle = math.radians(
        elapsed * ORBIT_SPEED + hand_offset
    )

    orbit_radius = radius * ORBIT_RADIUS_MULTIPLIER

    orbit_x = int(
        cx + math.cos(orbit_angle) * orbit_radius
    )

    orbit_y = int(
        cy + math.sin(orbit_angle) * orbit_radius
    )

    mini_radius = max(
        5,
        int(radius * MINI_RING_SIZE)
    )

    # Mini-ring glow
    glow_layer = frame.copy()

    cv2.circle(
        glow_layer,
        (orbit_x, orbit_y),
        mini_radius * 2,
        DARK_GREEN,
        -1,
        cv2.LINE_AA
    )

    cv2.addWeighted(
        glow_layer,
        0.20 * progress,
        frame,
        1.0 - 0.20 * progress,
        0,
        frame
    )

    # Main orbiting ring
    cv2.circle(
        frame,
        (orbit_x, orbit_y),
        mini_radius,
        BRIGHT_GREEN,
        2,
        cv2.LINE_AA
    )

    # Inner energy core
    cv2.circle(
        frame,
        (orbit_x, orbit_y),
        max(2, mini_radius // 3),
        WHITE_GREEN,
        -1,
        cv2.LINE_AA
    )

    # --------------------------------------------------------
    # TRAILING ENERGY PARTICLES
    # --------------------------------------------------------

    for trail in range(1, 4):

        trail_angle = orbit_angle - trail * 0.16

        trail_x = int(
            cx + math.cos(trail_angle) * orbit_radius
        )

        trail_y = int(
            cy + math.sin(trail_angle) * orbit_radius
        )

        trail_size = max(1, 4 - trail)

        cv2.circle(
            frame,
            (trail_x, trail_y),
            trail_size,
            GREEN,
            -1,
            cv2.LINE_AA
        )


# ============================================================
# ENERGY CORE
# ============================================================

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


# ============================================================
# COMPLETE MAGIC CIRCLE
# ============================================================

def draw_magic_circle(
    frame,
    center,
    radius,
    elapsed,
    progress,
    hand_offset=0
):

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

    # Different rotation speeds
    outer_angle = elapsed * 22.0 + hand_offset
    rune_angle = elapsed * -34.0 + hand_offset
    ornament_angle = elapsed * 48.0 + hand_offset
    middle_angle = elapsed * -18.0 + hand_offset
    inner_angle = elapsed * 30.0 + hand_offset

    # Controlled glow
    if glow_progress > 0:

        glow_layer = frame.copy()

        cv2.circle(
            glow_layer,
            center,
            int(radius * glow_progress),
            (0, 85, 25),
            -1,
            cv2.LINE_AA
        )

        cv2.addWeighted(
            glow_layer,
            0.10,
            frame,
            0.90,
            0,
            frame
        )

    # Outer rings
    draw_ring(
        frame, center, int(radius),
        GREEN, 2, outer_progress, outer_angle
    )

    draw_ring(
        frame, center, int(radius * 0.96),
        DARK_GREEN, 1, outer_progress, -outer_angle
    )

    draw_ring(
        frame, center, int(radius * 0.90),
        SOFT_GREEN, 1, outer_progress, middle_angle
    )

    # Ancient runes
    if outer_progress > 0.15:

        draw_rune_band(
            frame,
            center,
            radius * 0.94,
            rune_angle,
            count=28,
            scale=clamp(radius / 180, 0.65, 1.15)
        )

    # Curved ornaments
    if outer_progress > 0.25:

        draw_ornamental_arcs(
            frame,
            center,
            radius * 0.82,
            ornament_angle,
            count=8
        )

    # Secondary rings
    draw_ring(
        frame, center, int(radius * 0.77),
        GREEN, 2, inner_progress, inner_angle
    )

    draw_ring(
        frame, center, int(radius * 0.72),
        DARK_GREEN, 1, inner_progress, -middle_angle
    )

    # Inner geometry
    if inner_progress > 0:

        draw_ring(
            frame, center, int(radius * 0.59),
            GREEN, 1, inner_progress, inner_angle
        )

        draw_ring(
            frame, center, int(radius * 0.43),
            GREEN, 2, inner_progress, -inner_angle * 1.3
        )

        draw_polygon(
            frame, center, radius * 0.70,
            6, -inner_angle * 0.7, GREEN, 2
        )

        draw_triangles(
            frame, center, radius,
            inner_angle * 0.7
        )

        draw_mandala(
            frame, center, radius,
            -inner_angle * 1.4, inner_progress
        )

    # Central energy
    if glow_progress > 0:

        draw_energy_core(
            frame, center, radius, glow_progress
        )

    # Particles around circle
    draw_particles(
        frame,
        center,
        radius,
        elapsed,
        progress,
        hand_offset
    )

    # NEW: Outer floating dots and moving mini-ring
    draw_outer_orbit_details(
        frame,
        center,
        radius,
        elapsed,
        progress,
        hand_offset
    )


# ============================================================
# EMERALD VORTEX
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

    # Green screen cover
    overlay = np.zeros_like(frame)
    overlay[:] = WIND_GREEN

    alpha = WIND_MAX_ALPHA * strength

    cv2.addWeighted(
        overlay,
        alpha,
        frame,
        1.0 - alpha,
        0,
        frame
    )

    # Large spiral ribbons
    ribbons = np.zeros_like(frame)

    max_radius = math.sqrt(w * w + h * h) * 0.72

    for arm in range(7):

        points = []

        phase = (
            elapsed * 2.8
            + arm * (2 * math.pi / 7)
        )

        for j in range(180):

            t = j / 179

            angle = t * math.pi * 7 + phase

            radius = 8 + t * max_radius * expansion

            wave = math.sin(
                t * 25 + elapsed * 3 + arm
            ) * (8 + 30 * strength)

            r = radius + wave

            x = int(cx + math.cos(angle) * r)
            y = int(cy + math.sin(angle) * r * 0.68)

            points.append((x, y))

        cv2.polylines(
            ribbons,
            [np.array(points, dtype=np.int32)],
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

    # Fine spiral trails
    fine_trails = np.zeros_like(frame)

    for arm in range(14):

        points = []

        phase = elapsed * 3.5 + arm * 0.48

        for j in range(130):

            t = j / 129

            angle = phase + t * math.pi * 8

            radius = 15 + t * max_radius * expansion * 0.9

            x = int(cx + math.cos(angle) * radius)
            y = int(cy + math.sin(angle) * radius * 0.72)

            points.append((x, y))

        cv2.polylines(
            fine_trails,
            [np.array(points, dtype=np.int32)],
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

    # Central core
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

    # Vortex particles
    for i in range(int(150 * strength)):

        angle = i * 2.399 + elapsed * 3.0

        distance = (
            20
            + (i % 100) / 100
            * max_radius * expansion
        )

        x = int(cx + math.cos(angle) * distance)
        y = int(cy + math.sin(angle) * distance * 0.72)

        if 0 <= x < w and 0 <= y < h:

            cv2.circle(
                frame,
                (x, y),
                1 if i % 3 else 2,
                WHITE_GREEN,
                -1,
                cv2.LINE_AA
            )

    # Final green screen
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
# CREATE INDEPENDENT HAND STATE
# ============================================================

def create_hand_state():

    return {
        "active": False,
        "open_counter": 0,
        "closed_counter": 0,
        "formation": 0.0,
        "center": None,
        "radius": None,
        "roll": 0.0,
        "base_radius": 90.0,
        "last_seen": time.time(),
        "fist": False
    }


# ============================================================
# CAMERA
# ============================================================

cap = cv2.VideoCapture(
    CAMERA_INDEX,
    cv2.CAP_AVFOUNDATION
)

cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)

if not cap.isOpened():

    print("ERROR: Camera not available.")
    hands.close()
    raise SystemExit


# ============================================================
# GLOBAL STATE
# ============================================================

hand_states = {}

wind_progress = 0.0

start_time = time.time()
previous_time = time.time()

print("========================================")
print(" DR STRANGE - ANCIENT MYSTIC V7")
print(" DUAL HAND + ORBITAL ENERGY RINGS")
print("========================================")
print("Both open hands: TWO MAGIC CIRCLES")
print("Each hand: Independent tracking and sizing")
print("Outer ring: Floating emerald dots")
print("Orbit: Moving mini magic ring")
print("Fist: Emerald vortex")
print("Vortex coverage: 3.5 seconds")
print("Press Q or ESC to exit")
print("========================================")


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

    visible_keys = set()
    any_confirmed_fist = False

    # ========================================================
    # PROCESS BOTH HANDS
    # ========================================================

    if results.multi_hand_landmarks:

        for hand_index, hand_landmarks in enumerate(
            results.multi_hand_landmarks
        ):

            landmarks = hand_landmarks.landmark

            # Identify each hand using handedness
            if (
                results.multi_handedness
                and hand_index < len(results.multi_handedness)
            ):

                hand_key = (
                    results.multi_handedness[hand_index]
                    .classification[0].label.lower()
                )

            else:

                hand_key = f"hand_{hand_index}"

            visible_keys.add(hand_key)

            if hand_key not in hand_states:

                hand_states[hand_key] = create_hand_state()

            state = hand_states[hand_key]

            state["last_seen"] = current_time

            # FIST DETECTION
            fist_detected = detect_closed_fist(landmarks)

            state["fist"] = fist_detected

            if fist_detected:

                state["closed_counter"] += 1
                state["open_counter"] = 0

                if state["closed_counter"] >= CLOSED_FRAMES_REQUIRED:
                    state["active"] = False

            else:

                state["open_counter"] += 1
                state["closed_counter"] = 0

                if state["open_counter"] >= OPEN_FRAMES_REQUIRED:
                    state["active"] = True

            confirmed_fist = (
                state["closed_counter"] >= CLOSED_FRAMES_REQUIRED
                and not state["active"]
            )

            if confirmed_fist:
                any_confirmed_fist = True

            # PALM CENTER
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

            if state["center"] is None:

                state["center"] = target_center.copy()

            else:

                state["center"] = (
                    POSITION_SMOOTHING * target_center
                    + (1.0 - POSITION_SMOOTHING) * state["center"]
                )

            # PALM WIDTH
            palm_width = math.sqrt(
                (
                    landmarks[5].x - landmarks[17].x
                ) ** 2 +
                (
                    landmarks[5].y - landmarks[17].y
                ) ** 2
            ) * w

            state["base_radius"] = clamp(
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
                -90.0
            )

            state["roll"] = lerp(
                state["roll"],
                raw_roll,
                ANGLE_SMOOTHING
            )

            # ROTATION TO SIZE
            normalized_roll = clamp(
                state["roll"] / MAX_ROLL_ANGLE,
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

            target_radius = (
                state["base_radius"] * target_scale
            )

            if state["radius"] is None:

                state["radius"] = target_radius

            else:

                state["radius"] = lerp(
                    state["radius"],
                    target_radius,
                    SIZE_SMOOTHING
                )

    # ========================================================
    # UPDATE EACH HAND
    # ========================================================

    for hand_key in list(hand_states.keys()):

        state = hand_states[hand_key]

        if hand_key not in visible_keys:

            if current_time - state["last_seen"] > TRACKING_GRACE:

                state["active"] = False
                state["fist"] = False
                state["open_counter"] = 0
                state["closed_counter"] = 0

        if state["active"]:

            state["formation"] += dt / FORMATION_DURATION

        else:

            state["formation"] -= dt / COLLAPSE_DURATION

        state["formation"] = clamp(
            state["formation"],
            0.0,
            1.0
        )

        # Remove faded-out lost hands
        if (
            hand_key not in visible_keys
            and state["formation"] <= 0.001
            and current_time - state["last_seen"] > TRACKING_GRACE
        ):

            del hand_states[hand_key]

    # ========================================================
    # VORTEX CONTROL
    # ========================================================

    if any_confirmed_fist:

        wind_progress += dt / WIND_DURATION

    else:

        wind_progress -= dt / WIND_FADE_DURATION

    wind_progress = clamp(
        wind_progress,
        0.0,
        1.0
    )

    # ========================================================
    # DRAW BOTH MAGIC CIRCLES
    # ========================================================

    active_hand_count = 0

    for hand_key, state in hand_states.items():

        if (
            state["formation"] > 0.001
            and state["center"] is not None
            and state["radius"] is not None
        ):

            center = (
                int(state["center"][0]),
                int(state["center"][1])
            )

            radius = int(
                clamp(
                    state["radius"],
                    MIN_RADIUS,
                    MAX_RADIUS
                )
            )

            hand_offset = (
                0 if hand_key == "left" else 180
            )

            draw_magic_circle(
                frame,
                center,
                radius,
                elapsed,
                state["formation"],
                hand_offset
            )

            if state["active"]:
                active_hand_count += 1

    # ========================================================
    # DRAW EMERALD VORTEX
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

    cv2.putText(
        frame,
        f"HANDS DETECTED: {len(visible_keys)}",
        (20, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        BRIGHT_GREEN,
        2,
        cv2.LINE_AA
    )

    # LEFT HAND STATUS
    left_state = hand_states.get("left")

    if left_state is not None:

        if left_state["closed_counter"] >= CLOSED_FRAMES_REQUIRED:
            left_text = "LEFT: FIST"

        elif left_state["active"]:
            left_text = "LEFT: MAGIC ACTIVE"

        else:
            left_text = "LEFT: FORMING"

    else:

        left_text = "LEFT: NOT DETECTED"

    cv2.putText(
        frame,
        left_text,
        (20, 60),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        GREEN,
        1,
        cv2.LINE_AA
    )

    # RIGHT HAND STATUS
    right_state = hand_states.get("right")

    if right_state is not None:

        if right_state["closed_counter"] >= CLOSED_FRAMES_REQUIRED:
            right_text = "RIGHT: FIST"

        elif right_state["active"]:
            right_text = "RIGHT: MAGIC ACTIVE"

        else:
            right_text = "RIGHT: FORMING"

    else:

        right_text = "RIGHT: NOT DETECTED"

    cv2.putText(
        frame,
        right_text,
        (20, 85),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        GREEN,
        1,
        cv2.LINE_AA
    )

    cv2.putText(
        frame,
        f"ACTIVE CIRCLES: {active_hand_count}",
        (20, 115),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        BRIGHT_GREEN,
        1,
        cv2.LINE_AA
    )

    # VORTEX PROGRESS
    bar_width = 180

    wind_filled = int(
        bar_width * wind_progress
    )

    cv2.rectangle(
        frame,
        (20, 140),
        (20 + bar_width, 151),
        DARK_GREEN,
        1
    )

    cv2.rectangle(
        frame,
        (20, 140),
        (20 + wind_filled, 151),
        BRIGHT_GREEN,
        -1
    )

    cv2.putText(
        frame,
        f"VORTEX: {int(wind_progress * 100)}%",
        (20, 175),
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
        "DR STRANGE - ANCIENT MYSTIC V7",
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

print("Dr Strange Ancient Mystic V7 stopped.")
