/*
  ============================================================
   SMART STICK  -  calibration and test sketch
  ============================================================
   Serial Monitor: 9600 baud, line ending "Newline".
   Type a letter and press Enter:

     m  monitor: live readings of every sensor (any key stops)
     o  outputs: motors (D5, then D6), LED and buzzer, one after another
     l  LDR: sets the torch on/off levels
     w  water: sets the wet threshold
     t  tilt: finds the level that means "stick lying down"
     b  battery: type the voltage you measured, sets BATT_SCALE
     p  print the 5 SETTINGS lines for the main sketch
     h  this help

   Do l, w, t and b in one session, then p, and paste the printed
   lines into the SETTINGS section of SmartStick.ino.
  ============================================================
*/

const bool PASSIVE_BUZZER = false;   // keep the same as in the main sketch
const int  LED_BRIGHTNESS = 60;
const bool MOTORS_SHARE_D6 = false;  // false: command o runs D5 (both motors, on Q1), then D6. true: D6 only (motors on a D6 driver)

// ---- pins (same as the main sketch) ----
const byte PIN_BUTTON = 2, PIN_TILT = 3, PIN_TOUCH = 4;
const byte PIN_VIB_UP = 5, PIN_VIB_LOW = 6;
const byte PIN_TRIG_UP = 7, PIN_ECHO_UP = 8;
const byte PIN_LED = 9;
const byte PIN_TRIG_LOW = 10, PIN_ECHO_LOW = 11;
const byte PIN_IR = 12, PIN_BUZZER = 13;
const byte PIN_WATER = A0, PIN_LDR = A1, PIN_BATT = A2, PIN_WATER_PWR = A3;

// ---- values found in this session (defaults until measured) ----
int   ldrOn = 300, ldrOff = 400;
int   waterThr = 300;
int   tiltFallen = HIGH;
float battScale = 0.02444;   // 0-25 V voltage sensor module (divides by 5)
bool  doneL = false, doneW = false, doneT = false, doneB = false;

// ======================== HELPERS =========================
void buzzer(bool on) {
  if (PASSIVE_BUZZER) { if (on) tone(PIN_BUZZER, 2400); else noTone(PIN_BUZZER); }
  else digitalWrite(PIN_BUZZER, on ? HIGH : LOW);
}

void flushInput() {
  delay(20);
  while (Serial.available()) { Serial.read(); delay(2); }
}

String readLine() {
  flushInput();
  String s = "";
  while (true) {
    if (Serial.available()) {
      char c = Serial.read();
      if (c == '\n') break;
      if (c != '\r') s += c;
    }
  }
  s.trim();
  return s;
}

void waitEnter(const __FlashStringHelper *msg) {
  Serial.println(msg);
  Serial.println(F("   ...then press Enter"));
  readLine();
}

int readCm(byte trig, byte echo) {
  digitalWrite(trig, LOW);  delayMicroseconds(2);
  digitalWrite(trig, HIGH); delayMicroseconds(10);
  digitalWrite(trig, LOW);
  unsigned long us = pulseIn(echo, HIGH, 25000UL);
  if (us == 0) return 999;
  int cm = us / 58;
  return cm > 400 ? 999 : cm;
}

int readWater() {
  digitalWrite(PIN_WATER_PWR, HIGH);
  delay(10);
  int v = analogRead(PIN_WATER);
  digitalWrite(PIN_WATER_PWR, LOW);
  return v;
}

int avgAnalog(byte pin, byte n) {
  long sum = 0;
  for (byte i = 0; i < n; i++) { sum += analogRead(pin); delay(20); }
  return sum / n;
}

int avgWater(byte n) {
  long sum = 0;
  for (byte i = 0; i < n; i++) { sum += readWater(); delay(50); }
  return sum / n;
}

// majority level of the tilt pin over ~1 s
int tiltLevel() {
  int highs = 0;
  for (int i = 0; i < 50; i++) { if (digitalRead(PIN_TILT) == HIGH) highs++; delay(20); }
  return highs >= 25 ? HIGH : LOW;
}

void help() {
  Serial.println();
  Serial.println(F("=== Smart stick calibration ==="));
  Serial.println(F(" m  monitor all sensors (any key stops)"));
  Serial.println(F(" o  test outputs: motor 1, motor 2, LED, buzzer"));
  Serial.println(F(" l  calibrate LDR (torch)"));
  Serial.println(F(" w  calibrate water sensor"));
  Serial.println(F(" t  calibrate tilt (fall) sensor"));
  Serial.println(F(" b  calibrate battery voltage"));
  Serial.println(F(" p  print SETTINGS lines for the main sketch"));
  Serial.println(F(" h  help"));
  Serial.println();
}

// ======================== COMMANDS ========================
void cmdMonitor() {
  Serial.println(F("Monitor - type any key and Enter to stop"));
  flushInput();
  while (!Serial.available()) {
    int up  = readCm(PIN_TRIG_UP, PIN_ECHO_UP);
    delay(30);
    int low = readCm(PIN_TRIG_LOW, PIN_ECHO_LOW);
    float v = avgAnalog(PIN_BATT, 4) * battScale;

    Serial.print(F("Up "));      Serial.print(up);
    Serial.print(F("  Low "));   Serial.print(low);
    Serial.print(F("  IR "));    Serial.print(digitalRead(PIN_IR) == LOW ? F("HIT") : F("-"));
    Serial.print(F("  Water ")); Serial.print(readWater());
    Serial.print(F("  LDR "));   Serial.print(analogRead(PIN_LDR));
    Serial.print(F("  Btn "));   Serial.print(digitalRead(PIN_BUTTON) == LOW ? F("PRESSED") : F("-"));
    Serial.print(F("  Touch ")); Serial.print(digitalRead(PIN_TOUCH));
    Serial.print(F("  Tilt "));  Serial.print(digitalRead(PIN_TILT));
    Serial.print(F("  Batt "));  Serial.print(v, 2); Serial.println(F(" V"));
    delay(250);
  }
  flushInput();
  Serial.println(F("Monitor stopped"));
}

void cmdOutputs() {
  if (MOTORS_SHARE_D6) {
    Serial.println(F("Motors 1 + 2 (both on D6) ..."));
  } else {
    Serial.println(F("Motors on D5 ..."));
    analogWrite(PIN_VIB_UP, 255);  delay(1000); analogWrite(PIN_VIB_UP, 0);  delay(300);
    Serial.println(F("D6 (nothing on it unless a second driver is fitted) ..."));
  }
  analogWrite(PIN_VIB_LOW, 255); delay(1000); analogWrite(PIN_VIB_LOW, 0); delay(300);
  Serial.println(F("LED ..."));
  analogWrite(PIN_LED, (LED_BRIGHTNESS * 255L) / 100); delay(1000); analogWrite(PIN_LED, 0); delay(300);
  Serial.println(F("Buzzer ..."));
  buzzer(true); delay(300); buzzer(false);
  Serial.println(F("Done. If the buzzer only clicked, set PASSIVE_BUZZER = true in both sketches."));
}

void cmdLdr() {
  waitEnter(F("LDR: leave the lid in normal light (room or daylight)"));
  int lit = avgAnalog(PIN_LDR, 25);
  Serial.print(F("   light = ")); Serial.println(lit);
  waitEnter(F("Now make it as dark as when the torch should come on (cover the LDR with your hand)"));
  int dark = avgAnalog(PIN_LDR, 25);
  Serial.print(F("   dark  = ")); Serial.println(dark);

  if (lit - dark < 60) {
    Serial.println(F("!! Light and dark are too close. Check R3 (10k from A1 to GND) and the LDR wires. Not saved."));
    return;
  }
  ldrOn  = dark + (lit - dark) / 3;
  ldrOff = dark + (lit - dark) / 2;
  doneL = true;
  Serial.print(F("Torch on below ")); Serial.print(ldrOn);
  Serial.print(F(", off above "));    Serial.println(ldrOff);
}

void cmdWater() {
  waitEnter(F("Water: dry the sensor completely"));
  int dry = avgWater(10);
  Serial.print(F("   dry = ")); Serial.println(dry);
  waitEnter(F("Now dip the tip of the sensor in water (or wet the traces)"));
  int wetV = avgWater(10);
  Serial.print(F("   wet = ")); Serial.println(wetV);

  if (wetV - dry < 50) {
    Serial.println(F("!! Wet and dry are too close. Check S on A0 and + on A3. Not saved."));
    return;
  }
  waterThr = dry + (wetV - dry) / 2;
  doneW = true;
  Serial.print(F("Wet threshold = ")); Serial.println(waterThr);
}

void cmdTilt() {
  waitEnter(F("Tilt: hold the stick upright, as when walking"));
  int up = tiltLevel();
  Serial.print(F("   upright = ")); Serial.println(up == HIGH ? F("HIGH") : F("LOW"));
  waitEnter(F("Now lay the stick flat on the floor"));
  int flat = tiltLevel();
  Serial.print(F("   flat    = ")); Serial.println(flat == HIGH ? F("HIGH") : F("LOW"));

  if (up == flat) {
    Serial.println(F("!! No change. Turn the module's pot or change its mounting angle, then try again. Not saved."));
    return;
  }
  tiltFallen = flat;
  doneT = true;
  Serial.print(F("Fallen level = ")); Serial.println(flat == HIGH ? F("HIGH") : F("LOW"));
}

void cmdBattery() {
  int raw = avgAnalog(PIN_BATT, 16);
  Serial.print(F("Battery: A2 reads ")); Serial.println(raw);
  if (raw < 50) {
    Serial.println(F("!! Almost 0 on A2. Check the voltage sensor: battery cell + to its VCC terminal, S to A2, - to GND."));
    return;
  }
  Serial.println(F("Measure the cell (B+ to B-) with a multimeter and type the voltage (e.g. 3.92), then Enter:"));
  float v = readLine().toFloat();
  if (v < 2.5 || v > 4.4) {
    Serial.println(F("!! That is not a single Li-ion cell voltage (2.5-4.4 V). Not saved."));
    return;
  }
  battScale = v / raw;
  doneB = true;
  Serial.print(F("BATT_SCALE = ")); Serial.println(battScale, 6);
  Serial.print(F("Check: estimate now ")); Serial.print(avgAnalog(PIN_BATT, 16) * battScale, 2);
  Serial.println(F(" V"));
}

void cmdPrint() {
  if (!(doneL && doneW && doneT && doneB)) {
    Serial.print(F("Note: not calibrated yet:"));
    if (!doneL) Serial.print(F(" l"));
    if (!doneW) Serial.print(F(" w"));
    if (!doneT) Serial.print(F(" t"));
    if (!doneB) Serial.print(F(" b"));
    Serial.println(F("  (defaults shown for those)"));
  }
  Serial.println(F("---- paste into SETTINGS in SmartStick.ino ----"));
  Serial.print(F("const int   LDR_DARK_ON       = ")); Serial.print(ldrOn);    Serial.println(';');
  Serial.print(F("const int   LDR_DARK_OFF      = ")); Serial.print(ldrOff);   Serial.println(';');
  Serial.print(F("const int   WATER_THRESHOLD   = ")); Serial.print(waterThr); Serial.println(';');
  Serial.print(F("const int   TILT_FALLEN_LEVEL = ")); Serial.print(tiltFallen == HIGH ? F("HIGH") : F("LOW")); Serial.println(';');
  Serial.print(F("const float BATT_SCALE        = ")); Serial.print(battScale, 6); Serial.println(';');
  Serial.println(F("-----------------------------------------------"));
}

// ======================== SETUP / LOOP ====================
void setup() {
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_TILT, INPUT);
  pinMode(PIN_TOUCH, INPUT);
  pinMode(PIN_IR, INPUT);
  pinMode(PIN_ECHO_UP, INPUT);
  pinMode(PIN_ECHO_LOW, INPUT);
  const byte outs[] = {PIN_TRIG_UP, PIN_TRIG_LOW, PIN_VIB_UP, PIN_VIB_LOW,
                       PIN_LED, PIN_BUZZER, PIN_WATER_PWR};
  for (byte i = 0; i < sizeof(outs); i++) { pinMode(outs[i], OUTPUT); digitalWrite(outs[i], LOW); }

  Serial.begin(9600);
  help();
}

void loop() {
  if (!Serial.available()) return;
  char c = tolower(Serial.read());
  if (c == '\n' || c == '\r' || c == ' ') return;
  switch (c) {
    case 'm': cmdMonitor(); break;
    case 'o': cmdOutputs(); break;
    case 'l': cmdLdr();     break;
    case 'w': cmdWater();   break;
    case 't': cmdTilt();    break;
    case 'b': cmdBattery(); break;
    case 'p': cmdPrint();   break;
    case 'h': help();       break;
    default:
      Serial.print(F("Unknown command '")); Serial.print(c); Serial.println(F("' - type h for help"));
  }
  Serial.println(F("Ready - type a command (h = help)"));
}
