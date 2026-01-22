#define _ARDUINO_
#define TOUCH_MODULES_CST_SELF
#define ESP_ARDUINO_VERSION_MAJOR 3

#define RENDER_MT 1

#include <Arduino.h>
#include <Arduino_GFX_Library.h>
#include <TouchLib.h>
#include <WiFi.h>
#include "pin_config.h"

//#include "JpegFunc.h"
//#include <SD.h>
#include <FS.h>
#include <esp_partition.h>

#include "utils.h"
#include "Grafix.h"
#include "GrafixCanvas.h"
#include "Raymath.h"
#include "LIS3DH.h"

#include "Assets.h"


#define WIDTH 170
#define HEIGHT 320

constexpr int PHYSICSSTEPS = 1;
constexpr double PHYSICSTIME = 1.0/60.0;
constexpr double FRAMETIME = 1.0/30.0;

volatile uint64_t physics_frame_count = 0;
volatile uint64_t update_count = 0;
volatile uint64_t frame_count = 0;

volatile bool drawComplete = true;

int64_t prev_time_us = 0;
int64_t curr_time_us = 0;
double physics_time_tracker = 0.0;
double render_time_tracker = 0.0;
double update_delta = 0.0;
int physics_step_count = 0;

int64_t prev_phys_time = 0;
double physics_fps = 0.0;

int64_t prev_ren_time = 0;
double render_frametime = 0.0;
double render_fps = 0.0;

TouchLib touch(Wire, PIN_IIC_SDA, PIN_IIC_SCL, CTS820_SLAVE_ADDRESS, PIN_TOUCH_RES);
Grafix *grafix;
GrafixCanvas *canvas;
LIS3DH_CFG lis3dh;

DinoAsset dino;

void init();
void update(double delta);
void physics_update(double delta);
bool render_callback(esp_lcd_panel_io_handle_t handle, esp_lcd_panel_io_event_data_t *data, void *ctx);
void system_render(void*);
void render_update(double delta);
void render(double delta);

void downsample(uint16_t *data, size_t width, size_t height, uint16_t *ds);


void printPartitionInfo() 
{
  esp_partition_iterator_t pi = esp_partition_find(ESP_PARTITION_TYPE_APP, ESP_PARTITION_SUBTYPE_ANY, NULL);
  while (pi != NULL) 
  {
    const esp_partition_t* p = esp_partition_get(pi);
    Serial.printf("App partition: %s, size: %d bytes\n", p->label, p->size);
    pi = esp_partition_next(pi);
  }
}

void setup()
{
    pinMode(PIN_LCD_BL, OUTPUT);
    digitalWrite(PIN_LCD_BL, HIGH);

    pinMode(PIN_LCD_RST, OUTPUT);
    digitalWrite(PIN_LCD_RST, HIGH);

    pinMode(PIN_TOUCH_RES, OUTPUT);
    digitalWrite(PIN_TOUCH_RES, LOW);
    delay(500);
    digitalWrite(PIN_TOUCH_RES, HIGH);

    ledcAttach(PIN_LCD_BL, 2000, 8);
    ledcWrite(PIN_LCD_BL, 255);

    Serial.begin(115200);
    Serial.println("Hello, World!");

    Serial.printf("PSRAM: %s\n", psramFound() ? "Found" : "Not found");
    if (psramFound())
    {
        Serial.printf("Total PSRAM: %d bytes\n", ESP.getPsramSize());
        Serial.printf("Free PSRAM: %d bytes\n", ESP.getFreePsram());
    }
    Serial.printf("Free heap before init: %d bytes\n", ESP.getFreeHeap());
    Serial.printf("Largest free block: %d bytes\n", ESP.getMaxAllocHeap());

    grafix = new Grafix();
    grafix->Init();
    grafix->drawCallback = render_callback;

    Serial.printf("Canvas requires: %d bytes (3 buffers)\n", 170 * 320 * 2 * 3);

    canvas = grafix->CreateCanvas();
    if (!canvas->begin())
    {
        Serial.println("ERROR: Canvas initialization failed!");
        Serial.printf("Free heap: %d bytes\n", ESP.getFreeHeap());
        Serial.printf("Largest free block: %d bytes\n", ESP.getMaxAllocHeap());
        while(1) { delay(1000); }
    }

    Serial.println("Canvas initialized successfully!");
    Serial.printf("Free heap after init: %d bytes\n", ESP.getFreeHeap());

    delay(10);

    canvas->fillScreen(RGB565_GREEN);
    canvas->queueFlush();          // Move framebuffer -> queuebuffer
    canvas->fetchNewReadBuffer();      // Move queuebuffer -> readbuffer
    canvas->fillScreen(RGB565_RED); // Fill new framebuffer

    vTaskDelay(1);

    init();

#if RENDER_MT
    xTaskCreatePinnedToCore(
        system_render,       //Function to implement the task
        "render", //Name of the task
        8192,       //Stack size in words
        NULL,       //Task input parameter
        (3 | portPRIVILEGE_BIT),          //Priority of the task
        NULL,       //Task handle.
        1           //Core where the task should run
    );
#endif

    prev_time_us = esp_timer_get_time();
}

void loop(void) 
{
    static Timer loopTimer;
    loopTimer.Start();

    curr_time_us = esp_timer_get_time();
    int64_t delta_us = curr_time_us - prev_time_us;
    prev_time_us = curr_time_us;
    double delta_s = (double)(delta_us) / 1000000.0;
    physics_time_tracker += delta_s;
    render_time_tracker += delta_s;

    update_delta = delta_s;

    static Timer t;

    t.Start();
    update(delta_s);
    t.Stop();
    // Serial.printf("Update() Time: %f ms\n", (double)t.StopDelta() / 1000.0);


    t.Start();
    while (physics_time_tracker >= PHYSICSTIME && physics_step_count < PHYSICSSTEPS)
    {
        physics_fps = (double)(curr_time_us - prev_phys_time) / 1000000.0;
        physics_fps = 1.0 / physics_fps;
        prev_phys_time = curr_time_us;

        physics_update(PHYSICSTIME);
        physics_time_tracker -= PHYSICSTIME;
        physics_step_count++;
    }
    physics_step_count = 0;
    t.Stop();
    // Serial.printf("Physics While Time: %f ms\n", (double)t.StopDelta() / 1000.0);


    t.Start();
    if (render_time_tracker >= FRAMETIME)
    {
        render_frametime = (double)(curr_time_us - prev_ren_time) / 1000000.0;
        render_fps = 1.0 / (render_frametime);
        prev_ren_time = curr_time_us;

        canvas->fillScreen(RGB565_BLACK);

        static Timer t2;
        t2.Start();
        render_update(render_frametime);
        t2.Stop();
        // Serial.printf("render_update() Time: %f ms\n", (double)t2.StopDelta() / 1000.0);
        t2.Start();
        render(render_frametime);
        t2.Stop();
        // Serial.printf("render() Time: %f ms\n", (double)t2.StopDelta() / 1000.0);
        render_time_tracker = 0;
        canvas->queueFlush();

#if !RENDER_MT
        system_render(nullptr);
#endif
        frame_count = frame_count + 1;
    }
    t.Stop();
    // Serial.printf("Render if Time: %f ms\n", (double)t.StopDelta() / 1000.0);

    loopTimer.Stop();
    // Serial.printf("Loop Time: %f ms\n", (double)loopTimer.StopDelta() / 1000.0);
}

bool render_callback(esp_lcd_panel_io_handle_t handle, esp_lcd_panel_io_event_data_t *data, void *ctx)
{
    drawComplete = true;

    return true;
}

void system_render(void*)
{
#if RENDER_MT
    while (1)
    {
#endif
        if (drawComplete)
        {
            drawComplete = false;
            canvas->fetchNewReadBuffer();
            canvas->flush();
        }
        vTaskDelay(pdMS_TO_TICKS(10));
#if RENDER_MT
    }
#endif
}

/* ---------------------------------------------------------------------------*/

/* ---------------------------------------------------------------------------*/



uint16_t LRun2x[88 * 85 * 4];
uint16_t RRun2x[88 * 85 * 4];



void init()
{
    printPartitionInfo();
    uint32_t x = 0x12345678;
    const uint8_t* p = reinterpret_cast<const uint8_t*>(&x);
    Serial.printf("%02X%02X%02X%02X\n", p[0], p[1], p[2], p[3]);

    size_t smolX = 42;
    size_t smolY = 40;
    scale_image((uint16_t *)dino.LRun.GetData(), 88, 85, LRun2x, 2.0f);
    scale_image((uint16_t *)dino.RRun.GetData(), 88, 85, RRun2x, 2.0f);

    lis3dh.Begin();
}


void update(double delta)
{
    // update_count = update_count + 1;
}

void physics_update(double delta)
{
    physics_frame_count = physics_frame_count + 1;

    lis3dh.ReadEvent();
}

void render_update(double delta)
{
}

void render(double delta)
{
    static double accum = 0;
    static bool toggle = true;

    static double x = 180.0;
    static double y = 50.0;

    accum += delta;

    if (toggle)
    {
      canvas->draw16bitRGBBitmap((int16_t)10, (int16_t)0, LRun2x, 88*2, 85*2);
      canvas->draw16bitRGBBitmap((int16_t)x, (int16_t)y, (uint16_t *)dino.LRun.GetData(), dino.LRun.width, dino.LRun.height);
    }
    else
    {
      canvas->draw16bitRGBBitmap((int16_t)10, (int16_t)0, RRun2x, 88*2, 85*2);
      canvas->draw16bitRGBBitmap((int16_t)x, (int16_t)y, (uint16_t *)dino.RRun.GetData(), dino.RRun.width, dino.RRun.height);
    }
    
    if (accum > (0.032 * 3))
    {
      toggle = !toggle;
      accum = 0.0;
    }

    const float ABS_MAX = 10;
    Vec3 accel = lis3dh.GetAcceleration();
    Vec3 rawAccel = lis3dh.GetRawAcceleration();

    const size_t SIDE = 21;
    const int16_t CENTER_X = 320/2;
    const int16_t CENTER_Y = 170/2;

    int16_t ball_x = CENTER_X;
    int16_t ball_y = CENTER_Y;
    int16_t ball_z = CENTER_Y;

    int16_t dx = (int16_t)((accel.x / 10.0f) * (float)CENTER_X * -1.0f);
    int16_t dy = (int16_t)((accel.y / 10.0f) * (float)CENTER_Y);
    int16_t dz = (int16_t)((accel.z / 10.0f) * (float)CENTER_Y * -1.0f);

    ball_x += dx;
    ball_y += dy;
    ball_z += dz;

    canvas->fillRect(ball_x-(SIDE/2), ball_y-(SIDE/2), SIDE, SIDE, 0xF81F);
    canvas->fillRect(ball_x-(SIDE/2), ball_z-(SIDE/2), SIDE, SIDE, 0x07FF);


    canvas->setCursor(0,1);
    canvas->printf("Render  FPS: %.2lf\n", render_fps);
    canvas->printf("Physics FPS: %.2lf\n", physics_fps);
    canvas->printf("Update  FPS: %.2lf\n", 1.0/update_delta);
    canvas->printf("\n");
    canvas->printf("Render  Count:  %llu\n", frame_count);
    canvas->printf("Physics Count:  %llu\n", physics_frame_count);
    canvas->printf("Update  Count:  %llu\n", update_count);

    canvas->printf("\n\n\n");

    canvas->printf("LIS3DH P {X, Y, Z} = {%.2f, %.2f, %.2f}\n", accel.x, accel.y, accel.z);
    canvas->printf("LIS3DH R {X, Y, Z} = {%.2f, %.2f, %.2f}\n", rawAccel.x, rawAccel.y, rawAccel.z);
}

