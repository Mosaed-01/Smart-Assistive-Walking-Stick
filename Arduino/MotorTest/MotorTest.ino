/*
  Smart stick - MOTOR TEST
  Tests the vibration motor drivers on their own.

  NOTE: this is for the older wiring with one driver per motor. With both
  motors on D6 (the current wiring), use TouchMotorTest instead, or type 2 here.

  Motor 1 (head)   : D5 -> R1 1k -> Q1 base, motor red on Q1 collector (c8)
  Motor 2 (ground) : D6 -> R2 1k -> Q2 base, motor red on Q2 collector (c18)

  What it does, over and over:
    1. motor 1 ON at full power for 1 s
    2. off for 1 s
    3. motor 1 ON at half power for 1 s (you should feel it weaker)
    4. off for 1 s
    5. three short buzzes
    6. off for 2 s
  Motor 2 stays off. Type 2 in the Serial Monitor to test motor 2 instead,
  1 to go back to motor 1. Serial Monitor: 9600 baud.

  Upload SmartStick.ino again when you are done.
*/
const byte PIN_VIB_UP  = 5;   // motor 1
const byte PIN_VIB_LOW = 6;   // motor 2

byte pin = PIN_VIB_UP;
byte motorNo = 1;

void say(const __FlashStringHelper *msg) {
  Serial.print(F("Motor ")); Serial.print(motorNo); Serial.print(F(": ")); Serial.println(msg);
}

void waitMs(unsigned long ms) {
  unsigned long t0 = millis();
  while (millis() - t0 < ms) {
    if (Serial.available()) {
      char c = Serial.read();
      if (c == '1' || c == '2') {
        analogWrite(PIN_VIB_UP, 0); analogWrite(PIN_VIB_LOW, 0);
        motorNo = c - '0';
        pin = (motorNo == 1) ? PIN_VIB_UP : PIN_VIB_LOW;
        Serial.print(F(">> now testing motor ")); Serial.println(motorNo);
      }
    }
  }
}

void setup() {
  pinMode(PIN_VIB_UP, OUTPUT);  analogWrite(PIN_VIB_UP, 0);
  pinMode(PIN_VIB_LOW, OUTPUT); analogWrite(PIN_VIB_LOW, 0);
  Serial.begin(9600);
  Serial.println(F("MOTOR TEST - type 1 or 2 to choose the motor"));
}

void loop() {
  say(F("ON full power (1 s)"));
  analogWrite(pin, 255); waitMs(1000);
  analogWrite(pin, 0);   say(F("off"));  waitMs(1000);

  say(F("ON half power (1 s)"));
  analogWrite(pin, 128); waitMs(1000);
  analogWrite(pin, 0);   say(F("off"));  waitMs(1000);

  say(F("3 short buzzes"));
  for (byte i = 0; i < 3; i++) {
    analogWrite(pin, 255); waitMs(150);
    analogWrite(pin, 0);   waitMs(250);
  }
  say(F("off (2 s)"));
  waitMs(2000);
}
