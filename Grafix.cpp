#include "Grafix.h"
#include "GrafixCanvas.h"

lcd_callback_t Grafix::drawCallback = nullptr;

Grafix::Grafix() 
{
}

Grafix::~Grafix() {}

void Grafix::Init()
{
    bus = new Arduino_ESP32LCD8(
        7  /* DC */, 
        6  /* CS */, 
        8  /* WR */, 
        9  /* RD */, 
        39 /* D0 */, 
        40 /* D1 */, 
        41 /* D2 */, 
        42 /* D3 */,
        45 /* D4 */, 
        46 /* D5 */, 
        47 /* D6 */, 
        48 /* D7 */
    );

    auto* esp32lcd8Bus = static_cast<Arduino_ESP32LCD8*>(bus);
    esp32lcd8Bus->drawCallback = DrawCallbackImpl;

    gfx = new Arduino_ST7789(
        bus, 
        5 /* RST */, 
        0 /* rotation */, 
        true /* IPS */, 
        170 /* width */, 
        320 /* height */, 
        35 /* col offset 1 */,
        0 /* row offset 1 */, 
        35 /* col offset 2 */, 
        0 /* row offset 2 */
    );

    // tbuf.Init(gfx);
}

GrafixCanvas *Grafix::CreateCanvas()
{
    GrafixCanvas *c = new GrafixCanvas(170, 320, this->gfx, 0, 0, 1);
    return c;
}

bool Grafix::DrawCallbackImpl(esp_lcd_panel_io_handle_t handle, esp_lcd_panel_io_event_data_t *data, void *ctx)
{
    if (drawCallback) { return drawCallback(handle, data, ctx); }
    return true;
}