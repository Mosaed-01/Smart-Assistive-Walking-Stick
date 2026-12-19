/*
  ============================================================
   SMART STICK  -  TOUCH PAD + VIBRATION MOTORS TEST
  ============================================================
   Board : Arduino Uno          Serial Monitor : 9600 baud

   Wiring tested
   -------------
   Touch pad TTP223 : OUT -> D4, VCC -> top rail +, GND -> top rail -
   Motors 1 and 2   : BOTH on Q2 (BC337), switched by D6 through R2.
                      Both red wires on c18 (Q2 collector),
                      both blue wires on the bottom rail +.

   1) Touch test (always running)
      - Both motors run while you touch the pad.
      - The Serial Monitor shows TOUCHED / released, how long you held it,
        and what that touch will do in the main sketch:
          tap (under 2 s) -> torch on / off
          hold 2 s        -> sound on / silent
          hold 5 s        -> SOS alarm
          (during a fall warning or alarm: hold 1 s -> cancel it)

   2) Motor test: type a letter and press Enter
        f  full power for 1 s
        h  half power for 1 s
        r  ramp: find the lowest power that starts the motors
        g  ground-obstacle pattern  (single pulses, faster as it gets closer)
        u  head-level pattern       (double pulses, faster as it gets closer)
        ?  help

   Tips
   - Do not touch the pad while you power on: the TTP223 learns its
     "not touched" level at power-up.
   - Upload SmartStick.ino again when you are done.
  ============================================================
*/

const byte PIN_TOUCH  = 4;   // TTP223 OUT
const byte PIN_VIB_UP = 5;   // Q1 (motor 1's own driver): not used now, held off
const byte PIN_MOTORS = 6;   // R2 -> Q2 base: both motors

const int TOUCH_ACTIVE = HIGH;   // TTP223 default: OUT is HIGH while touched

// same values as SmartStick.ino
const unsigned long MODE_HOLD_MS = 2000;
const unsigned long SOS_HOLD_MS  = 5000;
const int UP_ALERT_CM   = 120;
const int LOW_ALERT_CM  = 80;
const int VERY_CLOSE_CM = 35;

bool touchDown = false;
byte touchStage = 0;          // 0 = tap so far, 1 = 2 s reached, 2 = 5 s reached
bool stuckWarned = false;
unsigned long touchStart = 0;

bool touched() { return digitalRead(PIN_TOUCH) == TOUCH_ACTIVE; }
void motors(byte pwm) { analogWrite(PIN_MOTORS, pwm); }

// Same vibration patterns as the main sketch (obstacleDrive in SmartStick.ino).
byte obstacleDrive(int cm, int alertCm, bool doublePulse, unsigned long now) {
  if (cm >= alertCm) return 0;
  if (cm <= VERY_CLOSE_CM) return 255;
  if (!doublePulse) {
    unsigned long period = map(cm, VERY_CLOSE_CM, alertCm, 150, 700);
    return (now % period) < period / 2 ? 220 : 0;
  }
  unsigned long period = map(cm, VERY_CLOSE_CM, alertCm, 500, 1200);
  unsigned long ph = now % period, pulse = period * 3 / 20;   // on 15 %, off 15 %, on 15 %, pause
  return (ph < pulse || (ph >= 2 * pulse && ph < 3 * pulse)) ? 220 : 0;
}

void help() {
  Serial.println();
  Serial.println(F("=== Touch pad + motors test ==="));
  Serial.println(F(" Touch the pad: both motors run while it is touched."));
  Serial.println(F(" f  full power 1 s        h  half power 1 s"));
  Serial.println(F(" r  ramp (find the lowest power that starts the motors)"));
  Serial.println(F(" g  ground pattern        u  head-level pattern"));
  Serial.println(F(" ?  help"));
  Serial.println();
}

void runFor(byte pwm, unsigned long ms) {
  motors(pwm);
  delay(ms);
  motors(0);
}

void cmdRamp() {
  Serial.println(F("Ramp: note the first number where you feel BOTH motors"));
  for (int pwm = 60; pwm <= 255; pwm += 15) {
    Serial.print(F("  power ")); Serial.print(pwm);
    Serial.print(F(" / 255 (")); Serial.print(pwm * 100L / 255); Serial.println(F(" %)"));
    runFor(pwm, 700);
    delay(300);
  }
  Serial.println(F("If they only start near 255, check R2 and the Q2 legs (C B E)."));
}

void cmdPattern(int alertCm, bool doublePulse) {
  Serial.println(doublePulse ? F("Head-level pattern: double pulses (buzz-buzz ... pause)")
                             : F("Ground pattern: single pulses"));
  for (int cm = alertCm - 5; cm >= VERY_CLOSE_CM - 10; cm -= 15) {
    Serial.print(F("  obstacle at ")); Serial.print(cm); Serial.print(F(" cm"));
    Serial.println(cm <= VERY_CLOSE_CM ? F("  (very close: continuous)") : F(""));
    unsigned long t0 = millis();
    while (millis() - t0 < 2000) motors(obstacleDrive(cm, alertCm, doublePulse, millis()));
  }
  motors(0);
}

void setup() {
  pinMode(PIN_TOUCH, INPUT);
  pinMode(PIN_VIB_UP, OUTPUT); digitalWrite(PIN_VIB_UP, LOW);
  pinMode(PIN_MOTORS, OUTPUT); digitalWrite(PIN_MOTORS, LOW);
  Serial.begin(9600);
  help();

  // a pad that reads "touched" for the first second is wired wrong or set to the wrong mode
  bool stuck = true;
  for (byte i = 0; i < 20; i++) { if (!touched()) stuck = false; delay(50); }
  if (stuck) {
    Serial.println(F("!! D4 reads TOUCHED at power-on and nobody should be touching it."));
    Serial.println(F("   Check OUT -> D4, VCC and GND. If it reads TOUCHED only when you let go,"));
    Serial.println(F("   the TTP223's A pad is bridged: set TOUCH_ACTIVE = LOW in both sketches."));
  }
  Serial.println(F("Ready - touch the pad, or type a command"));
}

void loop() {
  unsigned long now = millis();
  bool t = touched();

  if (t && !touchDown) {                       // pressed
    touchDown = true; touchStart = now; touchStage = 0; stuckWarned = false;
    Serial.println(F("TOUCHED"));
  }

  if (t) {                                     // being held
    motors(200);
    unsigned long held = now - touchStart;
    if (touchStage == 0 && held >= MODE_HOLD_MS) {
      touchStage = 1;
      Serial.println(F("  2 s - let go now = sound on / silent"));
    }
    if (touchStage == 1 && held >= SOS_HOLD_MS) {
      touchStage = 2;
      Serial.println(F("  5 s - the main sketch starts the SOS alarm here"));
    }
    if (!stuckWarned && held >= 15000) {
      stuckWarned = true;
      Serial.println(F("!! Still TOUCHED after 15 s. If nobody is touching it: check the OUT wire,"));
      Serial.println(F("   or the TTP223's B pad is bridged (toggle mode: each tap flips it)."));
    }
  }

  if (!t && touchDown) {                       // released
    touchDown = false;
    motors(0);
    unsigned long held = now - touchStart;
    Serial.print(F("released after ")); Serial.print(held); Serial.print(F(" ms -> "));
    if (held < 50)               Serial.println(F("too short, ignored (a glitch, not a tap)"));
    else if (touchStage == 0)    Serial.println(F("tap = torch on / off"));
    else if (touchStage == 1)    Serial.println(F("hold = sound on / silent"));
    else                         Serial.println(F("SOS (in the main sketch the alarm is already on)"));
  }

  if (!touchDown && Serial.available()) {
    char c = tolower(Serial.read());
    if (c == '\n' || c == '\r' || c == ' ') return;
    switch (c) {
      case 'f': Serial.println(F("Full power 1 s")); runFor(255, 1000); break;
      case 'h': Serial.println(F("Half power 1 s")); runFor(128, 1000); break;
      case 'r': cmdRamp(); break;
      case 'g': cmdPattern(LOW_ALERT_CM, false); break;
      case 'u': cmdPattern(UP_ALERT_CM, true); break;
      case '?': help(); return;
      default:
        Serial.print(F("Unknown command '")); Serial.print(c); Serial.println(F("' - type ? for help"));
        return;
    }
    Serial.println(F("Done - touch the pad, or type a command"));
  }
}
