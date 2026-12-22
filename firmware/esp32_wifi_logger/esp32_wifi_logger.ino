#include <Arduino.h>
#include <HTTPClient.h>
#include <LittleFS.h>
#include <Preferences.h>
#include <WiFi.h>
#include <math.h>

// Replace placeholders with your local lab network and receiver IP before flashing.
const char* WIFI_SSID  = "YOUR_WIFI_SSID";
const char* WIFI_PASS  = "YOUR_WIFI_PASSWORD";
const char* SERVER_URL = "http://YOUR_PC_LOCAL_IP:8080/api/batch";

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
const uint32_t BATCH_INTERVAL_MS  = 1000;
const uint32_t WIFI_TIMEOUT_MS    = 15000;
const uint32_t LED_PULSE_MS       = 80;
const uint32_t ERR_BLINK_MS       = 100;
const size_t   FREE_MIN_BYTES     = 16384;
const int      MAX_BATCH_LINES    = 45;

const char* QUEUE_FILE = "/queue.csv";
const char* TEMP_QUEUE = "/queue.tmp";

Preferences prefs;
bool fsOk = false;
bool diskFull = false;
uint32_t bootId = 1;
String currentFile = "";
uint32_t sampleIndex = 0;
uint32_t dhtOkCount = 0;
uint32_t dhtErrCount = 0;
uint32_t lastSampleMs = 0;
uint32_t lastBatchMs = 0;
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
  const int N = 32;
  for (int i = 0; i < N; i++) {
    sumMv += analogReadMilliVolts(PIN_NTC);
    delayMicroseconds(250);
  }
  float mv = (float)sumMv / N;
  if (mv <= 10.0f || mv >= VCC_MV - 10.0f) return NAN;

  float rNtc = R_FIXED * (mv / (VCC_MV - mv));
  float invT = (1.0f / T0) + (logf(rNtc / R0) / B_VAL);
  return (1.0f / invT) - 273.15f;
}

size_t countQueueLines() {
  if (!fsOk || !LittleFS.exists(QUEUE_FILE)) return 0;
  File f = LittleFS.open(QUEUE_FILE, FILE_READ);
  if (!f) return 0;
  size_t count = 0;
  while (f.available()) {
    if (f.read() == '\n') count++;
  }
  f.close();
  return count;
}

bool startNewLogFile() {
  if (!fsOk) return false;
  size_t total = LittleFS.totalBytes();
  size_t used  = LittleFS.usedBytes();
  if (total <= used || (total - used) < FREE_MIN_BYTES) {
    diskFull = true;
    return false;
  }
  char buf[24];
  snprintf(buf, sizeof(buf), "/log_%03lu.csv", (unsigned long)bootId);
  currentFile = String(buf);
  File f = LittleFS.open(currentFile, FILE_WRITE);
  if (!f) {
    fsOk = false;
    return false;
  }
  f.println("boot_id,sample,sec,thermistor_c,dht11_c,humidity_pct");
  f.flush();
  f.close();
  diskFull = false;
  return true;
}

bool appendFile(const char* path, const char* line) {
  if (!fsOk) return false;
  File f = LittleFS.open(path, FILE_APPEND);
  if (!f) return false;
  size_t len = strlen(line);
  size_t w = f.print(line);
  f.flush();
  f.close();
  return w == len;
}

bool appendSample(const char* line) {
  if (!fsOk || diskFull) return false;
  size_t total = LittleFS.totalBytes();
  size_t used  = LittleFS.usedBytes();
  if (total <= used || (total - used) < FREE_MIN_BYTES) {
    diskFull = true;
    return false;
  }
  if (!appendFile(currentFile.c_str(), line) || !appendFile(QUEUE_FILE, line)) {
    diskFull = true;
    return false;
  }
  return true;
}

bool connectWifi() {
  if (WiFi.status() == WL_CONNECTED) return true;
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
  // ESP32-C3 SuperMini antenna/LDO fix: cap TX power to 8.5 dBm to avoid RF brownouts and association drops.
  WiFi.setTxPower(WIFI_POWER_8_5dBm);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  uint32_t t0 = millis();
  while (WiFi.status() != WL_CONNECTED && (uint32_t)(millis() - t0) < WIFI_TIMEOUT_MS) {
    delay(200);
  }
  if (WiFi.status() != WL_CONNECTED) {
    Serial.printf("WIFI:CONNECT_FAILED status=%d\n", (int)WiFi.status());
    return false;
  }
  Serial.printf("WIFI:OK ip=%s rssi=%d\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
  return true;
}

// Flush queued LittleFS samples in JSON batches; keep remaining lines on failure.
bool sendQueuedBatches() {
  if (!fsOk || !LittleFS.exists(QUEUE_FILE)) return true;
  if (countQueueLines() == 0) {
    LittleFS.remove(QUEUE_FILE);
    return true;
  }
  if (!connectWifi()) return false;

  int rssi = WiFi.RSSI();
  String ip = WiFi.localIP().toString();
  size_t totalBytes = LittleFS.totalBytes();
  size_t freeBytes = totalBytes > LittleFS.usedBytes() ? totalBytes - LittleFS.usedBytes() : 0;

  bool allSent = false;
  int maxRounds = 12;

  while (maxRounds-- > 0 && LittleFS.exists(QUEUE_FILE)) {
    size_t totalLines = countQueueLines();
    if (totalLines == 0) {
      LittleFS.remove(QUEUE_FILE);
      allSent = true;
      break;
    }

    File qf = LittleFS.open(QUEUE_FILE, FILE_READ);
    if (!qf) break;

    String json;
    json.reserve(4096);
    size_t pendingAfter = totalLines > MAX_BATCH_LINES ? totalLines - MAX_BATCH_LINES : 0;
    json += "{\"device\":\"esp32-c3\",\"boot_id\":" + String(bootId);
    json += ",\"ip\":\"" + ip + "\"";
    json += ",\"rssi\":" + String(rssi);
    json += ",\"total_bytes\":" + String(totalBytes);
    json += ",\"free_bytes\":" + String(freeBytes);
    json += ",\"pending_remaining\":" + String(pendingAfter);
    json += ",\"samples\":[";

    int sentCount = 0;
    while (qf.available() && sentCount < MAX_BATCH_LINES) {
      String line = qf.readStringUntil('\n');
      line.trim();
      if (line.length() == 0) continue;

      int c1 = line.indexOf(',');
      int c2 = line.indexOf(',', c1 + 1);
      int c3 = line.indexOf(',', c2 + 1);
      int c4 = line.indexOf(',', c3 + 1);
      int c5 = line.indexOf(',', c4 + 1);
      if (c1 < 0 || c2 < 0 || c3 < 0 || c4 < 0 || c5 < 0) continue;

      String bid = line.substring(0, c1);
      String s   = line.substring(c1 + 1, c2);
      String sec = line.substring(c2 + 1, c3);
      String nt  = line.substring(c3 + 1, c4);
      String dh  = line.substring(c4 + 1, c5);
      String hm  = line.substring(c5 + 1);

      if (sentCount > 0) json += ",";
      json += "{\"boot_id\":" + bid + ",\"s\":" + s + ",\"sec\":" + sec;
      json += ",\"t_ntc\":" + (nt == "ERR" ? String("null") : nt);
      json += ",\"t_dht\":" + (dh == "ERR" ? String("null") : dh);
      json += ",\"h\":" + (hm == "ERR" ? String("null") : hm) + "}";
      sentCount++;
    }
    json += "]}";

    if (sentCount == 0) {
      qf.close();
      LittleFS.remove(QUEUE_FILE);
      allSent = true;
      break;
    }

    HTTPClient http;
    http.setTimeout(5000);
    http.begin(SERVER_URL);
    http.addHeader("Content-Type", "application/json");
    int code = http.POST(json);
    http.end();

    if (code == 200) {
      Serial.printf("BATCH_SENT=%d HTTP=200 PENDING=%lu\n", sentCount, (unsigned long)pendingAfter);
      if (!qf.available()) {
        qf.close();
        LittleFS.remove(QUEUE_FILE);
        allSent = true;
        break;
      }
      File tf = LittleFS.open(TEMP_QUEUE, FILE_WRITE);
      if (!tf) {
        qf.close();
        break;
      }
      while (qf.available()) {
        tf.write(qf.read());
      }
      tf.flush();
      tf.close();
      qf.close();
      LittleFS.remove(QUEUE_FILE);
      LittleFS.rename(TEMP_QUEUE, QUEUE_FILE);
    } else {
      Serial.printf("BATCH_ERR HTTP=%d\n", code);
      qf.close();
      break;
    }
  }

  return allSent;
}

void printStatus() {
  Serial.println("===STATUS===");
  Serial.print("fs_ok="); Serial.println(fsOk ? "1" : "0");
  Serial.print("disk_full="); Serial.println(diskFull ? "1" : "0");
  Serial.print("boot_id="); Serial.println(bootId);
  Serial.print("file="); Serial.println(currentFile);
  Serial.print("samples="); Serial.println(sampleIndex);
  Serial.print("queue_lines="); Serial.println(countQueueLines());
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
  File f = root.openNextFile();
  while (f) {
    String name = String(f.name());
    if (!name.startsWith("/")) name = "/" + name;
    if (name.endsWith(".csv") && name != QUEUE_FILE) {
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
  File f = root.openNextFile();
  while (f) {
    String name = String(f.name());
    if (!name.startsWith("/")) name = "/" + name;
    f.close();
    if (name.endsWith(".csv") || name.endsWith(".tmp")) LittleFS.remove(name);
    f = root.openNextFile();
  }
  sampleIndex = 0;
  dhtOkCount = 0;
  dhtErrCount = 0;
  diskFull = false;
  startNewLogFile();
  Serial.println("CLEARED");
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
      else if (cmdBuf == "SEND") sendQueuedBatches();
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
  connectWifi();

  pinMode(PIN_DHT, INPUT_PULLUP);
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_NTC, ADC_11db);

  prefs.begin("logger", false);
  bootId = prefs.getULong("boot_id", 0) + 1;
  prefs.putULong("boot_id", bootId);
  prefs.end();

  fsOk = LittleFS.begin(true);
  if (fsOk) startNewLogFile();

  delay(800);
  Serial.println("ESP32-C3 WIFI BATCH LOGGER READY");
  printStatus();
  lastSampleMs = millis() - SAMPLE_INTERVAL_MS;
  lastBatchMs = millis();
}

void loop() {
  handleSerialCommands();
  uint32_t now = millis();

  if (!fsOk || diskFull) {
    if ((uint32_t)(now - lastErrBlinkMs) >= ERR_BLINK_MS) {
      lastErrBlinkMs = now;
      setLed(!ledState);
    }
    if ((uint32_t)(now - lastBatchMs) >= BATCH_INTERVAL_MS) {
      lastBatchMs = now;
      sendQueuedBatches();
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

    char line[72];
    if (okDht) {
      snprintf(line, sizeof(line), "%lu,%lu,%lu,%.2f,%.1f,%.1f\n",
               (unsigned long)bootId, (unsigned long)sampleIndex, (unsigned long)sec, tNtc, tDht, hDht);
    } else {
      snprintf(line, sizeof(line), "%lu,%lu,%lu,%.2f,ERR,ERR\n",
               (unsigned long)bootId, (unsigned long)sampleIndex, (unsigned long)sec, tNtc);
    }

    if (appendSample(line)) {
      setLed(true);
      ledOffAtMs = millis() + LED_PULSE_MS;
      Serial.print(line);
    } else {
      Serial.println("ERR:WRITE_FAILED");
    }
  }

  if ((uint32_t)(now - lastBatchMs) >= BATCH_INTERVAL_MS) {
    lastBatchMs = now;
    sendQueuedBatches();
  }
}