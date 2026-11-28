#include "config_privada.h"
#include <WiFi.h>
#include <PubSubClient.h>
#include <NewPing.h>
#include <Preferences.h>
#include <math.h>
#include <stdint.h>

// ==================================================
// 1. CONFIGURACION WIFI Y MQTT
// ==================================================

// Reemplaza estos dos valores por las credenciales de tu red.
const char* ssid = WIFI_SSID;
const char* password = WIFI_PASSWORD;

const char* mqtt_server = MQTT_HOST;
const int mqtt_port = 1883;
const char* mqtt_topic = "planta/datos";

WiFiClient espClient;
PubSubClient client(espClient);

// Reintentos de conexion sin bloquear el loop.
const unsigned long INTERVALO_REINTENTO_WIFI = 10000UL;
const unsigned long INTERVALO_REINTENTO_MQTT = 3000UL;

unsigned long ultimoIntentoWifi = 0;
unsigned long ultimoIntentoMqtt = 0;

// ==================================================
// 2. PINES ESP32
// ==================================================

const int TRIG_PIN = 17;
const int ECHO_PIN = 18;
const int IR_PIN = 19;
const int PH_PIN = 34;

// ==================================================
// 3. SENSOR ULTRASONICO
// ==================================================

#define MAX_DIST_CM 100

NewPing sonar(TRIG_PIN, ECHO_PIN, MAX_DIST_CM);

// Calibracion actual del tanque.
const float DISTANCIA_VACIO_CM = 18.0;
const float DISTANCIA_LLENO_CM = 3.0;

const float ALTURA_UTIL_CM =
    DISTANCIA_VACIO_CM - DISTANCIA_LLENO_CM;

// ==================================================
// 4. SENSOR pH (CALIBRACION PROVISIONAL)
// ==================================================

// Valores aproximados. No representan una calibracion
// confirmada con soluciones patron.
const float RAW_PH7 = 2700.0;
const float RAW_PH4 = 3050.0;

const int PH_MUESTRAS = 15;

// ==================================================
// 5. INTERVALOS
// ==================================================

const unsigned long INTERVALO_ENVIO = 2000UL;

// Guardado periodico del contador en memoria flash.
// Se evita escribir en NVS en cada pulso para reducir desgaste.
const unsigned long INTERVALO_GUARDADO_IR = 5000UL;

// ==================================================
// 6. CONTADOR PERSISTENTE DEL SENSOR IR
// ==================================================

Preferences preferenciasIR;

portMUX_TYPE muxContadorIR = portMUX_INITIALIZER_UNLOCKED;

volatile uint64_t contadorIR = 0;
volatile uint32_t ultimoPulsoIR = 0;

const uint32_t DEBOUNCE_IR_US = 250000UL; // 250 ms

uint64_t contadorGuardadoIR = 0;
bool preferenciasIRDisponibles = false;

unsigned long ultimoGuardadoIR = 0;

// ==================================================
// 7. CONEXION WIFI
// ==================================================

void setup_wifi() {
    Serial.println();
    Serial.println("Iniciando conexion WiFi...");

    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);
    WiFi.begin(ssid, password);

    ultimoIntentoWifi = millis();
}

void mantener_wifi() {
    if (WiFi.status() == WL_CONNECTED) {
        return;
    }

    if (millis() - ultimoIntentoWifi >= INTERVALO_REINTENTO_WIFI) {
        ultimoIntentoWifi = millis();

        Serial.println("WiFi desconectado. Reintentando...");
        WiFi.reconnect();
    }
}

// ==================================================
// 8. CONEXION MQTT SIN BLOQUEAR EL LOOP
// ==================================================

void reconnect_mqtt() {
    if (WiFi.status() != WL_CONNECTED || client.connected()) {
        return;
    }

    if (millis() - ultimoIntentoMqtt < INTERVALO_REINTENTO_MQTT) {
        return;
    }

    ultimoIntentoMqtt = millis();

    Serial.println("Intentando conectar MQTT...");

    if (client.connect("ESP32_Planta_SanMiguel")) {
        Serial.println("MQTT CONECTADO");
    } else {
        Serial.print("ERROR MQTT: ");
        Serial.println(client.state());
    }
}

// ==================================================
// 9. LECTURA ULTRASONICA
// ==================================================

float leerDistancia() {
    // Mediana de cinco mediciones.
    unsigned int tiempo = sonar.ping_median(5);

    if (tiempo == 0) {
        return -1.0;
    }

    return (float)tiempo / US_ROUNDTRIP_CM;
}

// ==================================================
// 10. CALCULO DEL NIVEL DE AGUA
// ==================================================

void calcularNivel(
    float distancia,
    float &nivel_cm,
    int &nivel_pct,
    String &estado
) {
    if (distancia < 0) {
        nivel_cm = 0;
        nivel_pct = 0;
        estado = "SIN_ECO";
        return;
    }

    float d = constrain(
        distancia,
        DISTANCIA_LLENO_CM,
        DISTANCIA_VACIO_CM
    );

    nivel_cm = DISTANCIA_VACIO_CM - d;

    nivel_pct = (int)round(
        (nivel_cm / ALTURA_UTIL_CM) * 100.0
    );

    nivel_pct = constrain(nivel_pct, 0, 100);

    if (nivel_pct >= 80) {
        estado = "ALTO";
    } else if (nivel_pct >= 40) {
        estado = "NORMAL";
    } else if (nivel_pct >= 20) {
        estado = "BAJO";
    } else {
        estado = "CRITICO";
    }
}

// ==================================================
// 11. INTERRUPCION DEL SENSOR INFRARROJO
// ==================================================

// El sensor utilizado trabaja activo en LOW.
// Se cuenta un evento en cada flanco descendente.
// La interrupcion solo actualiza el contador en RAM.

void IRAM_ATTR contarBidonIR() {
    uint32_t ahora = micros();

    portENTER_CRITICAL_ISR(&muxContadorIR);

    if ((uint32_t)(ahora - ultimoPulsoIR) >= DEBOUNCE_IR_US) {
        contadorIR++;
        ultimoPulsoIR = ahora;
    }

    portEXIT_CRITICAL_ISR(&muxContadorIR);
}

uint64_t obtenerContadorIR() {
    uint64_t valor;

    portENTER_CRITICAL(&muxContadorIR);
    valor = contadorIR;
    portEXIT_CRITICAL(&muxContadorIR);

    return valor;
}

void imprimirContadorIR(uint64_t valor) {
    char texto[21];

    snprintf(
        texto,
        sizeof(texto),
        "%llu",
        (unsigned long long)valor
    );

    Serial.println(texto);
}

// ==================================================
// 12. INICIALIZAR Y GUARDAR CONTADOR PERSISTENTE
// ==================================================

void inicializarContadorIR() {
    preferenciasIRDisponibles = preferenciasIR.begin("psm-ir", false);

    if (!preferenciasIRDisponibles) {
        Serial.println("ERROR: No se pudo iniciar Preferences.");
        Serial.println("El contador funcionara en RAM, pero no persistira tras reiniciar.");
        contadorIR = 0;
        contadorGuardadoIR = 0;
    } else {
        uint64_t valorGuardado = preferenciasIR.getULong64("contador_ir", 0);

        portENTER_CRITICAL(&muxContadorIR);
        contadorIR = valorGuardado;
        portEXIT_CRITICAL(&muxContadorIR);

        contadorGuardadoIR = valorGuardado;

        Serial.print("CONTADOR IR RECUPERADO: ");
        imprimirContadorIR(valorGuardado);
    }

    ultimoGuardadoIR = millis();

    // Permite contar la primera deteccion despues de activar la interrupcion.
    ultimoPulsoIR = micros() - DEBOUNCE_IR_US;

    attachInterrupt(
        digitalPinToInterrupt(IR_PIN),
        contarBidonIR,
        FALLING
    );

    Serial.println("INTERRUPCION IR ACTIVADA (FALLING)");
}

void guardarContadorIRSiCorresponde(uint64_t contadorActual) {
    if (!preferenciasIRDisponibles) {
        return;
    }

    if (contadorActual == contadorGuardadoIR) {
        return;
    }

    if (millis() - ultimoGuardadoIR < INTERVALO_GUARDADO_IR) {
        return;
    }

    size_t bytesGuardados = preferenciasIR.putULong64(
        "contador_ir",
        contadorActual
    );

    if (bytesGuardados == sizeof(uint64_t)) {
        contadorGuardadoIR = contadorActual;
        ultimoGuardadoIR = millis();

        Serial.print("CONTADOR IR GUARDADO EN NVS: ");
        imprimirContadorIR(contadorActual);
    } else {
        Serial.println("ERROR: No se pudo guardar el contador IR.");
    }
}

// ==================================================
// 13. LECTURA DEL SENSOR pH
// ==================================================

int leerPHRaw() {
    return analogRead(PH_PIN);
}

int leerPHRawFiltrado() {
    int muestras[PH_MUESTRAS];

    for (int i = 0; i < PH_MUESTRAS; i++) {
        muestras[i] = analogRead(PH_PIN);
        delay(10);
    }

    // Ordenamiento para obtener la mediana.
    for (int i = 0; i < PH_MUESTRAS - 1; i++) {
        for (int j = i + 1; j < PH_MUESTRAS; j++) {
            if (muestras[i] > muestras[j]) {
                int temporal = muestras[i];
                muestras[i] = muestras[j];
                muestras[j] = temporal;
            }
        }
    }

    return muestras[PH_MUESTRAS / 2];
}

float calcularPHAproximado(int raw) {
    float ph = 7.0 -
        ((raw - RAW_PH7) * 3.0 / (RAW_PH4 - RAW_PH7));

    ph = constrain(ph, 0.0, 14.0);

    return roundf(ph * 100.0) / 100.0;
}

// ==================================================
// 14. CONFIGURACION INICIAL
// ==================================================

void setup() {
    Serial.begin(115200);
    delay(1000);

    pinMode(IR_PIN, INPUT);
    pinMode(PH_PIN, INPUT);

    analogReadResolution(12);
    analogSetPinAttenuation(PH_PIN, ADC_11db);

    Serial.println();
    Serial.println("================================");
    Serial.println("PLANTA PURIFICADORA SAN MIGUEL");
    Serial.println("================================");
    Serial.println("SENSORES INICIALIZADOS");

    Serial.println();
    Serial.println("CONFIGURACION pH PROVISIONAL");
    Serial.print("RAW PH7: ");
    Serial.println(RAW_PH7);
    Serial.print("RAW PH4: ");
    Serial.println(RAW_PH4);
    Serial.print("MUESTRAS pH: ");
    Serial.println(PH_MUESTRAS);

    // Inicializar contador antes de activar la interrupcion.
    inicializarContadorIR();

    // Iniciar WiFi sin esperar indefinidamente.
    setup_wifi();

    // Configurar MQTT.
    client.setServer(mqtt_server, mqtt_port);
    client.setBufferSize(512);

    Serial.println();
    Serial.println("SISTEMA LISTO");
    Serial.println("================================");
}

// ==================================================
// 15. LOOP PRINCIPAL
// ==================================================

void loop() {
    // Mantener conectividad sin bloquear la lectura de sensores.
    mantener_wifi();
    reconnect_mqtt();

    if (client.connected()) {
        client.loop();
    }

    // ----------------------------------------------
    // 1. SENSOR ULTRASONICO
    // ----------------------------------------------

    float distancia = leerDistancia();

    float nivel_cm = 0;
    int nivel_pct = 0;
    String estado_nivel;

    calcularNivel(
        distancia,
        nivel_cm,
        nivel_pct,
        estado_nivel
    );

    // ----------------------------------------------
    // 2. SENSOR INFRARROJO Y CONTADOR ACUMULADO
    // ----------------------------------------------

    int ir_value = digitalRead(IR_PIN);
    uint64_t contador_ir_actual = obtenerContadorIR();

    guardarContadorIRSiCorresponde(contador_ir_actual);

    // ----------------------------------------------
    // 3. SENSOR pH
    // ----------------------------------------------

    int ph_raw = leerPHRaw();
    int ph_raw_filtrado = leerPHRawFiltrado();

    float ph_estimado = calcularPHAproximado(
        ph_raw_filtrado
    );

    // No existe calibracion real confirmada.
    const bool ph_calibrado = false;

    // ----------------------------------------------
    // 4. MONITOR SERIAL
    // ----------------------------------------------

    Serial.println();
    Serial.println("================================");
    Serial.println("           NUEVA LECTURA");
    Serial.println("================================");

    if (distancia >= 0) {
        Serial.print("DISTANCIA: ");
        Serial.print(distancia, 1);
        Serial.println(" cm");

        Serial.print("NIVEL AGUA: ");
        Serial.print(nivel_cm, 1);
        Serial.println(" cm");

        Serial.print("PORCENTAJE: ");
        Serial.print(nivel_pct);
        Serial.println("%");

        Serial.print("ESTADO NIVEL: ");
        Serial.println(estado_nivel);
    } else {
        Serial.println("ULTRASONIDO: SIN ECO");
    }

    Serial.print("SENSOR IR (0=DETECTA, 1=LIBRE): ");
    Serial.println(ir_value);

    Serial.print("CONTADOR IR ACUMULADO: ");
    imprimirContadorIR(contador_ir_actual);

    Serial.print("PH RAW INSTANTANEO: ");
    Serial.println(ph_raw);

    Serial.print("PH RAW FILTRADO: ");
    Serial.println(ph_raw_filtrado);

    Serial.print("PH ESTIMADO: ");
    Serial.println(ph_estimado, 2);

    Serial.print("PH CALIBRADO: ");
    Serial.println(ph_calibrado ? "SI" : "NO");

    // ----------------------------------------------
    // 5. CONSTRUIR JSON MQTT
    // ----------------------------------------------

    String json = "{";

    // Nivel de agua.
    if (distancia >= 0) {
        json += "\"distancia_cm\":";
        json += String(distancia, 1);

        json += ",\"nivel_cm\":";
        json += String(nivel_cm, 1);

        json += ",\"nivel_pct\":";
        json += String(nivel_pct);

        json += ",\"estado_nivel\":\"";
        json += estado_nivel;
        json += "\"";
    } else {
        json += "\"distancia_cm\":null";
        json += ",\"nivel_cm\":null";
        json += ",\"nivel_pct\":null";
        json += ",\"estado_nivel\":\"SIN_ECO\"";
    }

    // Estado instantaneo del sensor IR.
    json += ",\"ir\":";
    json += String(ir_value);

    // Contador acumulado persistente del ESP32.
    char contadorIRTexto[21];

    snprintf(
        contadorIRTexto,
        sizeof(contadorIRTexto),
        "%llu",
        (unsigned long long)contador_ir_actual
    );

    json += ",\"contador_ir\":";
    json += contadorIRTexto;

    // Datos pH.
    json += ",\"ph_raw\":";
    json += String(ph_raw);

    json += ",\"ph_raw_filtrado\":";
    json += String(ph_raw_filtrado);

    // Se conserva "ph" para compatibilidad con Django.
    json += ",\"ph\":";
    json += String(ph_estimado, 2);

    json += ",\"ph_estimado\":";
    json += String(ph_estimado, 2);

    json += ",\"ph_calibrado\":";
    json += (ph_calibrado ? "true" : "false");

    json += "}";

    // ----------------------------------------------
    // 6. PUBLICAR MQTT
    // ----------------------------------------------

    Serial.println();
    Serial.println("PUBLICANDO MQTT:");
    Serial.println(json);

    if (client.connected()) {
        bool resultado = client.publish(
            mqtt_topic,
            json.c_str()
        );

        Serial.print("RESULTADO MQTT: ");
        Serial.println(resultado ? "OK" : "ERROR");
    } else {
        Serial.println("MQTT DESCONECTADO: lectura no publicada.");
    }

    Serial.println("================================");

    // ----------------------------------------------
    // 7. INTERVALO DE ACTUALIZACION
    // ----------------------------------------------

    delay(INTERVALO_ENVIO);
}
