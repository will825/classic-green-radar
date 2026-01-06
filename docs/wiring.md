# Wiring Reference (BCM)

GPIO numbering uses **BCM mode**.

## Components
- Raspberry Pi
- Servo motor (radar sweep)
- Ultrasonic distance sensor (e.g., HC-SR04)
- Buzzer (passive preferred; active also supported)

## GPIO Pins (BCM)
| Part | Signal | GPIO |
|------|--------|-----|
| Servo | PWM signal | GPIO 18 |
| Ultrasonic | TRIG | GPIO 23 |
| Ultrasonic | ECHO | GPIO 24 *(level shift required for HC-SR04)* |
| Buzzer | + | GPIO 12 |
| All | Ground | GND |

## Important: Ultrasonic ECHO level shifting
Many ultrasonic sensors output **5V** on ECHO. Raspberry Pi GPIO pins are **3.3V max**.
Use a voltage divider or level shifter between **ECHO → GPIO 24**.

## Power notes
- Servos can draw significant current. If yours causes reboots/jitter, power the servo from an external 5V supply and **share ground** with the Pi.
