/*
  ============================================================
   SMART STICK  -  TOUCH WIRE CHECK  (live, by ear)
  ============================================================
   Board : Arduino Uno          Serial Monitor : 9600 baud (optional)

   Lets you fix the touch pad wiring without looking at a screen. About 50 times
   a second it tests D4 (TTP223 OUT), and the buzzer (D13) tells you the result:

     silent                  D4 is NOT connected: nothing drives the pin
                             (OUT wire loose or broken, or the module has no power)
     3 quick beeps, then
     a tick every second     connected: the TTP223 holds D4 LOW (not touched)
     steady tone             D4 is HIGH: the pad is being touched
     beep-beep every 2 s     D4 has been HIGH for more than 5 s: OUT is on 5 V,
                             or the module's A or B pad is bridged
     one long beep           the connection was just lost

   The board's L LED (also on D13) lights along with the buzzer.
   Motors stay off. Upload SmartStick.ino again when you are done.

   How the pin is tested: D4 is pulled LOW for 3 us and let go (a pin that is
   driven HIGH goes straight back to HIGH), then the internal pull-up is turned
   on (a pin that is driven LOW stays LOW). A pin that just stays wherever it
   was last put is floating: nothing is connected to it.
  ============================================================
*/

const byte PIN_TOUCH  = 4;    // TTP223 OUT
const byte PIN_VIB_UP = 5;    // held off
const byte PIN_MOTORS = 6;    // held off
const byte PIN_BUZZER = 13;   // active buzzer (+ the board's L LED)

const unsigned long PROBE_EVERY_MS = 20;
const byte          STABLE_COUNT   = 3;      // same result 3 times in a row (60 ms)
const unsigned long STUCK_HIGH_MS  = 5000;

enum State : byte { FLOATING, IDLE_LOW, DRIVEN_HIGH, NOISY };

State state = NOISY;           // the confirmed state (NOISY = not known yet)
State candidate = NOISY;
byte  sameCount = 0;
unsigned long stateSince = 0, lastProbe = 0, lastReport = 0;
bool  stuckWarned = false;
int   touches = 0;

State probe() {
  digitalWrite(PIN_TOUCH, LOW);              // pull-up off, output level LOW
  pinMode(PIN_TOUCH, OUTPUT);
  delayMicroseconds(3);
  pinMode(PIN_TOUCH, INPUT);
  delayMicroseconds(200);
  bool highAfterPulse = digitalRead(PIN_TOUCH);

  pinMode(PIN_TOUCH, INPUT_PULLUP);
  delayMicroseconds(500);
  bool highWithPullup = digitalRead(PIN_TOUCH);
  pinMode(PIN_TOUCH, INPUT);

  if (highAfterPulse && highWithPullup)   return DRIVEN_HIGH;
  if (!highAfterPulse && !highWithPullup) return IDLE_LOW;
  if (!highAfterPulse && highWithPullup)  return FLOATING;
  return NOISY;                              // changed half-way through: try again
}

void buzz(bool on) { digitalWrite(PIN_BUZZER, on ? HIGH : LOW); }

void beeps(byte n, int onMs, int offMs) {
  for (byte i = 0; i < n; i++) { buzz(true); delay(onMs); buzz(false); delay(offMs); }
}

void stamp(unsigned long now) {
  Serial.print(now / 1000); Serial.print('.'); Serial.print((now / 100) % 10); Serial.print(F(" s  "));
}

void enterState(State s, unsigned long now) {
  State old = state;
  unsigned long held = now - stateSince;
  state = s; stateSince = now; stuckWarned = false;
  buzz(false);
  stamp(now);
  switch (s) {
    case FLOATING:
      Serial.println(F("D4 NOT CONNECTED (floating) - check the OUT wire and the module's VCC/GND"));
      if (old == IDLE_LOW || old == DRIVEN_HIGH) beeps(1, 400, 50);   // connection lost
      break;
    case IDLE_LOW:
      if (old == DRIVEN_HIGH) {
        touches++;
        Serial.print(F("released after ")); Serial.print(held);
        Serial.print(F(" ms  (touch #")); Serial.print(touches); Serial.println(')');
      } else {
        Serial.println(F("D4 CONNECTED - not touched (LOW). Touch the pad now."));
        beeps(3, 40, 60);                                             // connected
      }
      break;
    case DRIVEN_HIGH:
      Serial.println(old == IDLE_LOW ? F("TOUCHED (HIGH)")
                                     : F("D4 is HIGH (touched, or OUT is on 5 V)"));
      break;
    default: break;
  }
}

void sound(unsigned long now) {
  unsigned long t = now - stateSince;
  switch (state) {
    case IDLE_LOW:                                   // 15 ms tick every second
      buzz(t % 1000 < 15);
      break;
    case DRIVEN_HIGH:
      if (t < STUCK_HIGH_MS) { buzz(true); break; }
      if (!stuckWarned) {
        stuckWarned = true;
        stamp(now);
        Serial.println(F("!! D4 HIGH for over 5 s: OUT is on 5 V / VCC, or the TTP223's A pad"));
        Serial.println(F("   (active LOW) or B pad (toggle) is bridged - or you are still touching it."));
      }
      { unsigned long ph = (t - STUCK_HIGH_MS) % 2000;  // beep-beep every 2 s
        buzz(ph < 80 || (ph >= 200 && ph < 280)); }
      break;
    default:
      buzz(false);
      break;
  }
}

void setup() {
  pinMode(PIN_BUZZER, OUTPUT); buzz(false);
  pinMode(PIN_VIB_UP, OUTPUT); digitalWrite(PIN_VIB_UP, LOW);
  pinMode(PIN_MOTORS, OUTPUT); digitalWrite(PIN_MOTORS, LOW);
  pinMode(PIN_TOUCH, INPUT);
  Serial.begin(9600);
  Serial.println();
  Serial.println(F("=== Touch wire check (D4) ==="));
  Serial.println(F(" silent = not connected | tick each second = connected"));
  Serial.println(F(" steady tone = touched  | beep-beep = HIGH for too long"));
}

void loop() {
  unsigned long now = millis();
  if (now - lastProbe >= PROBE_EVERY_MS) {
    lastProbe = now;
    State s = probe();
    if (s != NOISY) {
      if (s == candidate) { if (sameCount < 255) sameCount++; }
      else { candidate = s; sameCount = 1; }
      if (sameCount >= STABLE_COUNT && candidate != state) enterState(candidate, now);
    }
  }
  if (state == FLOATING && now - stateSince >= 10000 && now - lastReport >= 10000) {
    lastReport = now;
    stamp(now); Serial.println(F("still NOT CONNECTED"));
  }
  sound(now);
}
