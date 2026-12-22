#include <Arduino.h>
#include <LittleFS.h>
#include <math.h>

// ESP32-C3 SuperMini pinout: GPIO4 (NTC divider), GPIO6 (DHT11), GPIO8 (active-LOW status LED).
const int PIN_NTC = 4;
const int PIN_DHT = 6;
const int PIN_LED = 8;

// 10k NTC thermistor (B=3950) in a 10k voltage divider powered at 3.3V.
const float R_FIXED = 10000.0f;
const float R0      = 10000.0f;
const float B_VAL   = 3950.0f;
const float T0      = 298.15f;
const float VCC_MV  = 3300.0f;

const uint32_t SAMPLE_INTERVAL_MS = 1000;
const uint32_t LED_PULSE_MS       = 80;
const uint32_t ERR_BLINK_MS       = 100;
const size_t   FREE_MIN_BYTES     = 8192;

bool fsOk = false;
bool diskFull = false;
String currentFile = "";
uint32_t sampleIndex = 0;
uint32_t dhtOkCount = 0;
uint32_t dhtErrCount = 0;
uint32_t lastSampleMs = 0;
uint32_t ledOffAtMs = 0;
uint32_t lastErrBlinkMs = 0;
bool ledState = false;
String cmdBuf = "";

void setLed(bool on) {
  ledState = on;
  digitalWrite(PIN_LED, on ? LOW : HIGH);
}

int waitLevel(int pin, int level, uint32_t timeoutUs) {
  uint32_t t0 = micros();
  while (digitalRead(pin) != level) {
    if ((uint32_t)(micros() - t0) > timeoutUs) return -1;
  }
  return (int)(micros() - t0);
}

// Single-wire DHT11 pulse-width decode with 8-bit checksum verification.
bool readDHT11(float &tempC, float &humPct) {
  uint8_t d[5] = {0, 0, 0, 0, 0};

  pinMode(PIN_DHT, OUTPUT);
  digitalWrite(PIN_DHT, LOW);
  delay(20);

  noInterrupts();
  digitalWrite(PIN_DHT, HIGH);
  delayMicroseconds(30);
  pinMode(PIN_DHT, INPUT_PULLUP);

  if (waitLevel(PIN_DHT, LOW, 200) < 0 ||
      waitLevel(PIN_DHT, HIGH, 200) < 0 ||
      waitLevel(PIN_DHT, LOW, 200) < 0) {
    interrupts();
    return false;
  }

  for (int i = 0; i < 40; i++) {
    if (waitLevel(PIN_DHT, HIGH, 150) < 0) { interrupts(); return false; }
    int hi = waitLevel(PIN_DHT, LOW, 150);
    if (hi < 0) { interrupts(); return false; }
    d[i / 8] = (uint8_t)((d[i / 8] << 1) | (hi > 45 ? 1 : 0));
  }
  interrupts();

  if (((d[0] + d[1] + d[2] + d[3]) & 0xFF) != d[4]) return false;

  humPct = d[0] + d[1] * 0.1f;
  tempC  = d[2] + d[3] * 0.1f;
  return true;
}

// Oversampled ADC reading converted via Steinhart-Hart B-parameter equation (B=3950).
float readThermistorC() {
  long sumMv = 0;
  const int N = 16;
  for (int i = 0; i < N; i++) {
    sumMv += analogReadMilliVolts(PIN_NTC);
    delayMicroseconds(200);
  }
  float mv = (float)sumMv / N;
  if (mv <= 10.0f || mv >= VCC_MV - 10.0f) return NAN;

  float rNtc = R_FIXED * (mv / (VCC_MV - mv));
  float invT = (1.0f / T0) + (logf(rNtc / R0) / B_VAL);
  return (1.0f / invT) - 273.15f;
}

String nextLogFilename() {
  int maxNum = 0;
  File root = LittleFS.open("/");
  if (root && root.isDirectory()) {
    File f = root.openNextFile();
    while (f) {
      String name = String(f.name());
      if (name.startsWith("/")) name = name.substring(1);
      if (name.startsWith("log_") && name.endsWith(".csv")) {
        int num = name.substring(4, name.length() - 4).toInt();
        if (num > maxNum) maxNum = num;
      }
      f = root.openNextFile();
    }
  }
  char buf[24];
  snprintf(buf, sizeof(buf), "/log_%03d.csv", maxNum + 1);
  return String(buf);
}

bool startNewLogFile() {
  if (!fsOk) return false;
  size_t total = LittleFS.totalBytes();
  size_t used  = LittleFS.usedBytes();
  if (total <= used || (total - used) < FREE_MIN_BYTES) {
    diskFull = true;
    return false;
  }
  currentFile = nextLogFilename();
  File f = LittleFS.open(currentFile, FILE_WRITE);
  if (!f) {
    fsOk = false;
    return false;
  }
  f.println("sample,sec,thermistor_c,dht11_c,humidity_pct");
  f.flush();
  f.close();
  sampleIndex = 0;
  dhtOkCount = 0;
  dhtErrCount = 0;
  diskFull = false;
  return true;
}

bool appendLine(const String &line) {
  if (!fsOk || diskFull) return false;
  size_t total = LittleFS.totalBytes();
  size_t used  = LittleFS.usedBytes();
  if (total <= used || (total - used) < FREE_MIN_BYTES) {
    diskFull = true;
    return false;
  }
  File f = LittleFS.open(currentFile, FILE_APPEND);
  if (!f) {
    fsOk = false;
    return false;
  }
  size_t written = f.print(line);
  f.flush();
  f.close();
  if (written != line.length()) {
    diskFull = true;
    return false;
  }
  return true;
}

void printStatus() {
  Serial.println("===STATUS===");
  Serial.print("fs_ok="); Serial.println(fsOk ? "1" : "0");
  Serial.print("disk_full="); Serial.println(diskFull ? "1" : "0");
  Serial.print("file="); Serial.println(currentFile);
  Serial.print("samples="); Serial.println(sampleIndex);
  Serial.print("dht_ok="); Serial.println(dhtOkCount);
  Serial.print("dht_err="); Serial.println(dhtErrCount);
  if (fsOk) {
    size_t total = LittleFS.totalBytes();
    size_t used  = LittleFS.usedBytes();
    Serial.print("total_bytes="); Serial.println(total);
    Serial.print("used_bytes="); Serial.println(used);
    Serial.print("free_bytes="); Serial.println(total > used ? total - used : 0);
  }
  Serial.println("===END_STATUS===");
}

void dumpAllFiles() {
  if (!fsOk) { Serial.println("ERR:FS_NOT_READY"); return; }
  File root = LittleFS.open("/");
  if (!root || !root.isDirectory()) { Serial.println("ERR:ROOT_OPEN"); return; }
  File f = root.openNextFile();
  while (f) {
    String name = String(f.name());
    if (!name.startsWith("/")) name = "/" + name;
    if (name.endsWith(".csv")) {
      Serial.print("===FILE:"); Serial.print(name); Serial.print(" SIZE:"); Serial.print(f.size()); Serial.println("===");
      while (f.available()) Serial.write(f.read());
      Serial.println("===END_FILE===");
    }
    f = root.openNextFile();
  }
  Serial.println("===DUMP_DONE===");
}

void clearAllLogs() {
  if (!fsOk) fsOk = LittleFS.begin(true);
  if (!fsOk) { Serial.println("ERR:FS_FORMAT_FAILED"); return; }
  File root = LittleFS.open("/");
  if (root && root.isDirectory()) {
    File f = root.openNextFile();
    while (f) {
      String name = String(f.name());
      if (!name.startsWith("/")) name = "/" + name;
      f.close();
      if (name.endsWith(".csv")) LittleFS.remove(name);
      f = root.openNextFile();
    }
  }
  diskFull = false;
  if (startNewLogFile()) {
    Serial.print("CLEARED -> "); Serial.println(currentFile);
  } else {
    Serial.println("ERR:NEW_FILE_FAILED");
  }
}

void handleSerialCommands() {
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      cmdBuf.trim();
      cmdBuf.toUpperCase();
      if (cmdBuf == "STATUS") printStatus();
      else if (cmdBuf == "DUMP") dumpAllFiles();
      else if (cmdBuf == "CLEAR") clearAllLogs();
      cmdBuf = "";
    } else if (cmdBuf.length() < 32) {
      cmdBuf += c;
    }
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_LED, OUTPUT);
  setLed(false);

  pinMode(PIN_DHT, INPUT_PULLUP);
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_NTC, ADC_11db);

  fsOk = LittleFS.begin(true);
  if (fsOk) startNewLogFile();

  delay(800);
  Serial.println("ESP32-C3 OFFLINE LOGGER READY");
  printStatus();
  lastSampleMs = millis() - SAMPLE_INTERVAL_MS;
}

void loop() {
  handleSerialCommands();
  uint32_t now = millis();

  if (!fsOk || diskFull) {
    if ((uint32_t)(now - lastErrBlinkMs) >= ERR_BLINK_MS) {
      lastErrBlinkMs = now;
      setLed(!ledState);
    }
    return;
  }

  if (ledState && (int32_t)(now - ledOffAtMs) >= 0) {
    setLed(false);
  }

  if ((uint32_t)(now - lastSampleMs) >= SAMPLE_INTERVAL_MS) {
    lastSampleMs += SAMPLE_INTERVAL_MS;
    if ((uint32_t)(now - lastSampleMs) > SAMPLE_INTERVAL_MS) {
      lastSampleMs = now;
    }

    float tNtc = readThermistorC();
    float tDht = 0.0f, hDht = 0.0f;
    bool okDht = readDHT11(tDht, hDht);
    if (okDht) dhtOkCount++;
    else dhtErrCount++;

    sampleIndex++;
    uint32_t sec = now / 1000;

    char line[64];
    if (okDht) {
      snprintf(line, sizeof(line), "%lu,%lu,%.2f,%.1f,%.1f\n",
               (unsigned long)sampleIndex, (unsigned long)sec, tNtc, tDht, hDht);
    } else {
      snprintf(line, sizeof(line), "%lu,%lu,%.2f,ERR,ERR\n",
               (unsigned long)sampleIndex, (unsigned long)sec, tNtc);
    }

    if (appendLine(String(line))) {
      setLed(true);
      ledOffAtMs = millis() + LED_PULSE_MS;
      Serial.print(line);
    } else {
      Serial.println("ERR:WRITE_FAILED");
    }
  }
}