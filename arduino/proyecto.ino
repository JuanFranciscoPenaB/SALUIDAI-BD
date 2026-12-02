#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <DHT.h>
#include <OneWire.h>
#include <DallasTemperature.h>

#include "MAX30105.h"
#include "spo2_algorithm.h"

// =====================================================
// PINES
// =====================================================

// DHT22
#define DHT_PIN 4
#define DHT_TYPE DHT22

// DS18B20
#define DS18B20_PIN 18

// MAX30102
#define MAX30102_SDA 21
#define MAX30102_SCL 22
#define MAX30102_INT 19

// LEDs
#define LED_VERDE 25
#define LED_AMARILLO 26
#define LED_ROJO 27

// Buzzer
#define BUZZER 23

// =====================================================
// OBJETOS
// =====================================================

DHT dht(DHT_PIN, DHT_TYPE);

OneWire oneWire(DS18B20_PIN);
DallasTemperature ds18b20(&oneWire);

LiquidCrystal_I2C lcd(0x27, 16, 2);

MAX30105 max30102;

// =====================================================
// MAX30102
// =====================================================

#define BUFFER_SIZE 100

uint32_t irBuffer[BUFFER_SIZE];
uint32_t redBuffer[BUFFER_SIZE];

int32_t spo2;
int8_t validSPO2;

int32_t heartRate;
int8_t validHeartRate;

// =====================================================
// DHT22
// =====================================================

float temperaturaAmbiente;
float humedad;

// =====================================================
// DS18B20
// =====================================================

float temperaturaDS18B20;

// =====================================================
// SETUP
// =====================================================

void setup() {

  Serial.begin(115200);

  // ---------------------------------------------------
  // CONFIGURAR LEDS Y BUZZER
  // ---------------------------------------------------

  pinMode(LED_VERDE, OUTPUT);
  pinMode(LED_AMARILLO, OUTPUT);
  pinMode(LED_ROJO, OUTPUT);

  pinMode(BUZZER, OUTPUT);

  pinMode(MAX30102_INT, INPUT);

  digitalWrite(LED_VERDE, LOW);
  digitalWrite(LED_AMARILLO, LOW);
  digitalWrite(LED_ROJO, LOW);
  digitalWrite(BUZZER, LOW);

  // ---------------------------------------------------
  // I2C
  // ---------------------------------------------------

  Wire.begin(MAX30102_SDA, MAX30102_SCL);

  // ---------------------------------------------------
  // LCD
  // ---------------------------------------------------

  lcd.init();
  lcd.backlight();

  lcd.clear();

  lcd.setCursor(0, 0);
  lcd.print("Sistema IoT");

  lcd.setCursor(0, 1);
  lcd.print("Iniciando...");

  delay(2000);

  // ---------------------------------------------------
  // DHT22
  // ---------------------------------------------------

  dht.begin();

  // ---------------------------------------------------
  // DS18B20
  // ---------------------------------------------------

  ds18b20.begin();

  Serial.println("DS18B20 iniciado");

  // ---------------------------------------------------
  // MAX30102
  // ---------------------------------------------------

  if (!max30102.begin(Wire, I2C_SPEED_FAST)) {

    Serial.println("ERROR: MAX30102");

    lcd.clear();

    lcd.setCursor(0, 0);
    lcd.print("ERROR MAX30102");

    lcd.setCursor(0, 1);
    lcd.print("Revisar cables");

    while (true);
  }

  // ---------------------------------------------------
  // CONFIGURAR MAX30102
  // ---------------------------------------------------

  max30102.setup(
    60,
    4,
    2,
    100,
    411,
    4096
  );

  max30102.setPulseAmplitudeRed(0x0A);
  max30102.setPulseAmplitudeIR(0x0A);

  // ---------------------------------------------------
  // MENSAJE
  // ---------------------------------------------------

  lcd.clear();

  lcd.setCursor(0, 0);
  lcd.print("Coloque dedo");

  lcd.setCursor(0, 1);
  lcd.print("MAX30102");

  Serial.println();
  Serial.println("================================");
  Serial.println(" SISTEMA IoT DE MONITOREO");
  Serial.println("================================");
  Serial.println("DHT22: OK");
  Serial.println("DS18B20: OK");
  Serial.println("MAX30102: OK");
}

// =====================================================
// LOOP
// =====================================================

void loop() {

  // ===================================================
  // 1. DHT22
  // ===================================================

  temperaturaAmbiente = dht.readTemperature();
  humedad = dht.readHumidity();

  // ===================================================
  // 2. DS18B20
  // ===================================================

  ds18b20.requestTemperatures();

  temperaturaDS18B20 =
    ds18b20.getTempCByIndex(0);

  // ===================================================
  // 3. MAX30102
  // ===================================================

  for (int i = 0; i < BUFFER_SIZE; i++) {

    while (max30102.available() == false) {

      max30102.check();
    }

    redBuffer[i] = max30102.getRed();

    irBuffer[i] = max30102.getIR();

    max30102.nextSample();
  }

  // ===================================================
  // 4. CALCULAR BPM Y SPO2
  // ===================================================

  maxim_heart_rate_and_oxygen_saturation(
    irBuffer,
    BUFFER_SIZE,
    redBuffer,
    &spo2,
    &validSPO2,
    &heartRate,
    &validHeartRate
  );

  // ===================================================
  // 5. MONITOR SERIAL
  // ===================================================

  Serial.println();
  Serial.println("================================");
  Serial.println("DATOS DEL SISTEMA");
  Serial.println("================================");

  // DHT22

  if (!isnan(temperaturaAmbiente)) {

    Serial.print("Temperatura ambiente: ");
    Serial.print(temperaturaAmbiente);
    Serial.println(" C");
  }

  if (!isnan(humedad)) {

    Serial.print("Humedad: ");
    Serial.print(humedad);
    Serial.println(" %");
  }

  // DS18B20

  if (temperaturaDS18B20 != DEVICE_DISCONNECTED_C) {

    Serial.print("Temperatura DS18B20: ");
    Serial.print(temperaturaDS18B20);
    Serial.println(" C");

  } else {

    Serial.println("DS18B20: Sensor desconectado");
  }

  // MAX30102

  if (validHeartRate) {

    Serial.print("Frecuencia cardiaca: ");
    Serial.print(heartRate);
    Serial.println(" BPM");

  } else {

    Serial.println("Frecuencia cardiaca: Sin lectura");
  }

  if (validSPO2) {

    Serial.print("SpO2: ");
    Serial.print(spo2);
    Serial.println(" %");

  } else {

    Serial.println("SpO2: Sin lectura");
  }

  // ===================================================
  // 6. LCD
  // ===================================================

  lcd.clear();

  // Primera pantalla

  if (validHeartRate && validSPO2) {

    lcd.setCursor(0, 0);

    lcd.print("BPM:");
    lcd.print(heartRate);

    lcd.setCursor(9, 0);

    lcd.print("O2:");
    lcd.print(spo2);
    lcd.print("%");

  } else {

    lcd.setCursor(0, 0);
    lcd.print("Coloque dedo");

    lcd.setCursor(0, 1);
    lcd.print("MAX30102");
  }

  // Segunda línea

  if (temperaturaDS18B20 != DEVICE_DISCONNECTED_C) {

    lcd.setCursor(0, 1);

    lcd.print("T:");
    lcd.print(temperaturaDS18B20, 1);
    lcd.print("C");

  }

  // ===================================================
  // 7. ESTADO
  // ===================================================

  if (validHeartRate && validSPO2) {

    determinarEstado(
      heartRate,
      spo2
    );
  }

  delay(1000);
}

// =====================================================
// ESTADOS
// =====================================================

void determinarEstado(
  int bpm,
  int oxigeno
) {

  // Apagar indicadores

  digitalWrite(LED_VERDE, LOW);
  digitalWrite(LED_AMARILLO, LOW);
  digitalWrite(LED_ROJO, LOW);
  digitalWrite(BUZZER, LOW);

  // ---------------------------------------------------
  // NORMAL
  // ---------------------------------------------------

  if (
    bpm >= 60 &&
    bpm <= 100 &&
    oxigeno >= 95
  ) {

    digitalWrite(LED_VERDE, HIGH);

    Serial.println("ESTADO: NORMAL");
  }

  // ---------------------------------------------------
  // ADVERTENCIA
  // ---------------------------------------------------

  else if (
    bpm >= 50 &&
    bpm <= 110 &&
    oxigeno >= 92
  ) {

    digitalWrite(LED_AMARILLO, HIGH);

    Serial.println("ESTADO: ADVERTENCIA");
  }

  // ---------------------------------------------------
  // ALERTA
  // ---------------------------------------------------

  else {

    digitalWrite(LED_ROJO, HIGH);

    digitalWrite(BUZZER, HIGH);

    delay(300);

    digitalWrite(BUZZER, LOW);

    Serial.println("ESTADO: ALERTA");
  }
}