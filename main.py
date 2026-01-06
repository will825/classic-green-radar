import RPi.GPIO as GPIO
import time
import math
import matplotlib.pyplot as plt

GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)

# ---- Pins (BCM) ----
SERVO_PIN = 18
TRIG_PIN = 23
ECHO_PIN = 24
BUZZER_PIN = 12  # buzzer + to GPIO12, buzzer - to GND

# ---- Buzzer type ----
BUZZER_ACTIVE = False   # True = active buzzer (simple on/off). False = passive buzzer (PWM tone)

# ---- Distance alert tuning ----
ALERT_CM = 80          # start beeping when object is closer than this
DANGER_CM = 20         # fastest beeping when closer than this

# ---- Setup GPIO ----
GPIO.setup(SERVO_PIN, GPIO.OUT)
GPIO.setup(TRIG_PIN, GPIO.OUT)
GPIO.setup(ECHO_PIN, GPIO.IN)
GPIO.setup(BUZZER_PIN, GPIO.OUT)

GPIO.output(TRIG_PIN, GPIO.LOW)
GPIO.output(BUZZER_PIN, GPIO.LOW)
time.sleep(0.1)

# ---- Unit conversions ----
def cm_to_inches(cm):
    return cm / 2.54

def cm_to_feet(cm):
    return cm / 30.48

# ---- Servo PWM ----
servo_pwm = GPIO.PWM(SERVO_PIN, 50)  # 50Hz
servo_pwm.start(0)

# ---- Passive buzzer PWM (only if needed) ----
buzzer_pwm = None
if not BUZZER_ACTIVE:
    buzzer_pwm = GPIO.PWM(BUZZER_PIN, 1200)  # start tone
    buzzer_pwm.start(0)  # silent

# ---- Tuning ----
STEP_DEG = 5
SETTLE_S = 0.10
BETWEEN_READS_S = 0.02
MAX_CM = 200

# Make each angle step take about the same time (smooths motion)
FRAME_S = 0.16  # try 0.14–0.22

# Radar visuals
TRAIL_LEN = 28
TRAIL_BASE_ALPHA = 0.05
TRAIL_MAX_ALPHA = 0.65
SWEEP_ALPHA = 0.95

def angle_to_duty(angle):
    # Typical mapping: 0°->2.5, 180°->12.5
    return 2.5 + (angle / 180.0) * 10.0

def measure_distance_cm(timeout_s=0.03):
    # 10us trigger pulse
    GPIO.output(TRIG_PIN, GPIO.LOW)
    time.sleep(0.000002)
    GPIO.output(TRIG_PIN, GPIO.HIGH)
    time.sleep(0.00001)
    GPIO.output(TRIG_PIN, GPIO.LOW)

    t0 = time.monotonic()
    while GPIO.input(ECHO_PIN) == 0:
        if time.monotonic() - t0 > timeout_s:
            return None
    start = time.monotonic()

    while GPIO.input(ECHO_PIN) == 1:
        if time.monotonic() - start > timeout_s:
            return None
    end = time.monotonic()

    return (end - start) * 34300 / 2  # cm

def median3():
    vals = []
    for _ in range(3):
        d = measure_distance_cm()
        if d is not None:
            vals.append(d)
        time.sleep(BETWEEN_READS_S)

    if not vals:
        return None

    vals.sort()
    return vals[len(vals) // 2]

# ---- Buzzer (non-blocking) ----
beep_on = False
next_beep_change = time.monotonic()

def set_buzzer(on, tone_hz=1200):
    global beep_on
    beep_on = on

    if BUZZER_ACTIVE:
        GPIO.output(BUZZER_PIN, GPIO.HIGH if on else GPIO.LOW)
    else:
        # passive buzzer: tone via PWM
        buzzer_pwm.ChangeFrequency(tone_hz)
        buzzer_pwm.ChangeDutyCycle(35 if on else 0)  # 35% duty = audible but not insane

def update_buzzer(distance_cm):
    """
    Beeps faster as object gets closer.
    - None / far -> off
    - under ALERT_CM -> beeps
    """
    global next_beep_change, beep_on

    now = time.monotonic()

    # No target or too far away -> buzzer off
    if distance_cm is None or distance_cm > ALERT_CM:
        if beep_on:
            set_buzzer(False)
        return

    # Clamp distance into [DANGER_CM, ALERT_CM]
    d = max(DANGER_CM, min(distance_cm, ALERT_CM))

    # Map distance -> beep period (seconds)
    # Far (ALERT_CM)  ~ 1.0s period
    # Near (DANGER_CM)~ 0.15s period
    t = (d - DANGER_CM) / (ALERT_CM - DANGER_CM)  # 0 near, 1 far
    period = 0.15 + t * (1.0 - 0.15)
    half = period / 2

    # Optional: tone rises as it gets closer (only matters for passive buzzer)
    tone = int(800 + (1 - t) * 1200)  # ~800Hz far -> ~2000Hz near

    if now >= next_beep_change:
        set_buzzer(not beep_on, tone_hz=tone)
        next_beep_change = now + half

# ---- Plot setup (classic green radar look) ----
plt.ion()
fig = plt.figure(figsize=(7, 7))
fig.patch.set_facecolor("black")
ax = fig.add_subplot(111, polar=True)
ax.set_facecolor("black")

# 180° view + flipped orientation
ax.set_theta_zero_location("W")
ax.set_theta_direction(1)
ax.set_thetamin(0)
ax.set_thetamax(180)
ax.set_rlim(0, MAX_CM)
ax.set_thetagrids(range(0, 181, 30))

ax.grid(True, color=(0.0, 1.0, 0.0, 0.20), linewidth=1)
ax.tick_params(colors=(0.0, 1.0, 0.0, 0.55))
ax.set_title("Classic Ultrasonic Radar + Buzzer", color=(0.0, 1.0, 0.0, 0.75), pad=18)

readout = ax.text(
    0.02, 0.02, "", transform=ax.transAxes,
    color=(0.0, 1.0, 0.0, 0.85), fontsize=12,
    ha="left", va="bottom"
)

angles_deg = list(range(0, 181, STEP_DEG))
angles_rad = [math.radians(a) for a in angles_deg]
r_map = [MAX_CM] * len(angles_deg)

sweep_line, = ax.plot(
    [0, 0], [0, MAX_CM],
    linewidth=3,
    color=(0.0, 1.0, 0.0, SWEEP_ALPHA)
)

trail_scatter = ax.scatter([], [], s=35)
hit_dot = ax.scatter([0], [MAX_CM], s=90, color=(0.4, 1.0, 0.4, 0.95))

def update_radar(current_idx, current_angle_deg, current_distance_cm):
    theta = math.radians(current_angle_deg)

    # Sweep line
    sweep_line.set_data([theta, theta], [0, MAX_CM])

    # Readout + hit dot
    if current_distance_cm is None:
        d_plot = MAX_CM
        readout.set_text("Distance: ---")
    else:
        d_plot = min(current_distance_cm, MAX_CM)
        inches = cm_to_inches(current_distance_cm)
        feet = cm_to_feet(current_distance_cm)
        readout.set_text(f"Distance: {inches:.1f} in  |  {feet:.2f} ft")

    hit_dot.set_offsets([(theta, d_plot)])

    # Fading trail behind sweep
    pts = []
    colors = []
    for i in range(TRAIL_LEN):
        idx = (current_idx - i) % len(angles_deg)
        th = angles_rad[idx]
        rr = r_map[idx]
        pts.append((th, rr))

        t = 1.0 - (i / max(1, TRAIL_LEN - 1))
        alpha = TRAIL_BASE_ALPHA + t * (TRAIL_MAX_ALPHA - TRAIL_BASE_ALPHA)
        colors.append((0.0, 1.0, 0.0, alpha))

    trail_scatter.set_offsets(pts)
    trail_scatter.set_facecolors(colors)

    fig.canvas.draw()
    fig.canvas.flush_events()

try:
    direction = 1
    idx = 0

    while True:
        step_start = time.monotonic()

        angle = angles_deg[idx]

        # Move servo
        servo_pwm.ChangeDutyCycle(angle_to_duty(angle))
        time.sleep(SETTLE_S)

        # Measure
        dist_cm = median3()
        r_map[idx] = MAX_CM if dist_cm is None else min(dist_cm, MAX_CM)

        # Buzzer update (non-blocking)
        update_buzzer(dist_cm)

        # Plot update
        update_radar(idx, angle, dist_cm)

        # Advance index (bounce)
        idx += direction
        if idx >= len(angles_deg):
            idx = len(angles_deg) - 1
            direction = -1
            time.sleep(0.08)
        elif idx < 0:
            idx = 0
            direction = 1
            time.sleep(0.08)

        # Lock step timing for smoother motion
        elapsed = time.monotonic() - step_start
        sleep_left = FRAME_S - elapsed
        if sleep_left > 0:
            time.sleep(sleep_left)

except KeyboardInterrupt:
    pass

finally:
    # Stop buzzer
    GPIO.output(BUZZER_PIN, GPIO.LOW)
    if buzzer_pwm is not None:
        buzzer_pwm.stop()

    servo_pwm.stop()
    GPIO.cleanup()
