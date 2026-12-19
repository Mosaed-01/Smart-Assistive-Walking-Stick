# Smart Assistive Walking Stick

A walking stick for visually impaired people, built on an Arduino Uno. It warns the user about obstacles, steps, water, darkness and falls through vibration and sound.

Course project for COM0454 Embedded Systems, Department of Computer Engineering, Istanbul Kültür University, Fall 2026/2027.

<p align="center">
  <img src="renders/Overview_Labeled.png" alt="3D model of the stick with every part labelled" width="480">
</p>

## What it does

| Situation | What the user feels or hears |
|---|---|
| Obstacle at head level, within 120 cm | Double vibration pulses |
| Obstacle near the ground, within 80 cm | Single vibration pulses |
| Obstacle at 35 cm or less | Continuous vibration |
| Step or kerb at the tip | Continuous vibration and a short chirp every second |
| Water at the tip | 3 quick beeps, repeated every 3 s |
| Dark surroundings | The torch turns on by itself |
| Stick lying down for 2 s | 10 s warning, then a loud alarm and flashing light |

The pulses get faster and stronger as the obstacle gets closer.

### Controls

| Action | Result |
|---|---|
| 1 tap on the touch pad | Torch on / off |
| 3 quick taps | Standby on / off |
| Hold 2 s | Sound on / silent (beeps become vibration) |
| Hold 5 s | SOS alarm |
| Hold 1 s during a warning or alarm | Cancel it |
| Cancel button | Cancel a fall warning or alarm |

## Circuit

![Circuit diagram](circuit_diagram.png)

| Pin | Connected to |
|---|---|
| D2 | Cancel button (to GND, internal pull-up) |
| D3 | Tilt module DO |
| D4 | Touch sensor TTP223 OUT |
| D5 | R1 1 kΩ → 2N2222 → both vibration motors |
| D7 / D8 | Upper ultrasonic Trig / Echo |
| D9 | 1 W LED module S |
| D10 / D11 | Lower ultrasonic Trig / Echo |
| D12 | IR sensor HW-201 OUT |
| D13 | Buzzer + |
| A0 / A3 | Water sensor S / + (powered only while it is read) |
| A1 | LDR and 10 kΩ divider |
| A2 | Voltage sensor S (battery voltage ÷ 5) |
| VIN | 9 V alkaline battery + |

Open [`wiring_plan.html`](wiring_plan.html) in a browser for the step-by-step wiring guide with the 3D model (the 3D view needs internet).

## Run it on the board

1. Open [`Arduino/SmartStick/SmartStick.ino`](Arduino/SmartStick/SmartStick.ino) in the Arduino IDE. It needs no extra libraries.
2. Select **Arduino Uno** and the right port, then upload.
3. Set the Serial Monitor to 9600 baud to see the live readings.

To calibrate the light, water and tilt sensors, upload [`SmartStick_Calibration.ino`](Arduino/SmartStick_Calibration/SmartStick_Calibration.ino) first. Run commands `l`, `w`, `t` and then `p`, and paste the printed lines into the SETTINGS part of the main sketch (leave out the `BATT_SCALE` line).

## Run the simulation

Made with Proteus 8.17.

1. Copy the `.LIB`, `.IDX` and `.HEX` files from [`Proteus_Simulation/libraries`](Proteus_Simulation/libraries) into the Proteus `DATA/LIBRARY` folder, then restart Proteus.
2. Open [`SmartStick_Proteus.pdsprj`](Proteus_Simulation/Simulation/SmartStick_Proteus.pdsprj) and press Play.

The simulation sketch is the main sketch with four settings changed for the Proteus parts. They are marked `[PROTEUS]` in the code.

## Folders

| Path | Contents |
|---|---|
| `Arduino/` | Main sketch, calibration sketch and three small test sketches |
| `Proteus_Simulation/` | Proteus project, its sketch and the sensor libraries |
| `SmartStick_Prototype.blend` | Blender model, built by `smart_stick_blender.py` |
| `3D_Export/`, `model/` | The model as GLB and OBJ, and the copy used by the wiring page |
| `renders/`, `component_pics/` | Pictures of the model and of each part |
| `wiring_plan.html` | Wiring guide with 3D view |
| `product_page.html` | Interactive 3D page of the stick (needs internet for three.js) |

## Notes

- The Blender model still shows the first power plan (18650 cells and a power bank board). The stick itself runs on a 9 V battery on VIN, as in the circuit diagram.
- The low-battery warning is in the code but switched off (`USE_BATTERY = false`).
- The demo video is not in this repo yet.

## Team

- Mohamad Amer Altesheh
- Abdelmagied Farhouda
- Musaeed Mohammed Saleh Alharogi
- Muhammed Ammaar Yılmazoğlu
- Zaid Iyad J.J. Dweekat

Supervisor: Assist. Prof. Dr. Visam Elmasryy

The Proteus sensor libraries are by The Engineering Projects (TEP).
