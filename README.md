# Classic Green Ultrasonic Radar (Servo + Buzzer)

A Raspberry Pi project that sweeps an ultrasonic sensor with a servo and plots a **classic green radar** display using Matplotlib.
Includes an optional buzzer alert that beeps faster as objects get closer.

## What it does
- Sweeps 0–180° with a servo
- Measures distance with an ultrasonic sensor
- Renders a live radar-style polar plot
- Beeps when objects are closer than a configurable threshold

## Hardware
See [`docs/wiring.md`](docs/wiring.md).

### GPIO Pins (BCM)
- Servo: GPIO 18
- TRIG: GPIO 23
- ECHO: GPIO 24 *(level shift required for HC-SR04)*
- Buzzer: GPIO 12

## Install
On Raspberry Pi OS:

```bash
sudo apt update
sudo apt install -y python3-pip python3-matplotlib
pip3 install -r requirements.txt
