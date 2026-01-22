#ifndef _GRAFIX_H_
#define _GRAFIX_H_

#include <Arduino.h>
#include <Arduino_GFX_Library.h>
#include <mutex>
#include <utility>

typedef struct TripleBuffer 
{
    Arduino_Canvas *buffers[3] = { nullptr };
    uint8_t frontIdx = 0;
    uint8_t spareIdx = 1;
    uint8_t backIdx  = 2;
    bool hasUpdate = false;
    std::mutex mtx;

    void Init(Arduino_GFX *gfx)
    {
        buffers[0] = new Arduino_Canvas(320, 170, gfx);
        buffers[1] = new Arduino_Canvas(320, 170, gfx);
        buffers[2] = new Arduino_Canvas(320, 170, gfx);
    }

    std::pair<Arduino_Canvas*, bool> GetReaderBuffer()
    {
        std::lock_guard<std::mutex> lk { mtx };
        bool updated = hasUpdate;
        if (hasUpdate)
        {
            Swap(frontIdx, spareIdx);
            hasUpdate = false;
        }
        return { buffers[frontIdx], updated };
    }

    Arduino_Canvas* GetWriterBuffer()
    {
        return buffers[backIdx];
    }

    void WriterUpdate()
    {
        std::lock_guard<std::mutex> lk { mtx };
        Swap(backIdx, spareIdx);
        hasUpdate = true;
    }

    void Swap(uint8_t &a, uint8_t &b)
    {
        uint8_t x = a;
        a = b;
        b = x;
    }
} TripleBuffer;


using lcd_callback_t = bool (*)(esp_lcd_panel_io_handle_t, esp_lcd_panel_io_event_data_t *, void *); 

class GrafixCanvas;
class Grafix
{
public:
    static lcd_callback_t drawCallback;

    Arduino_DataBus *bus = nullptr;
    Arduino_GFX *gfx = nullptr;

    Grafix();
    ~Grafix();

    void Init();
    GrafixCanvas *CreateCanvas();

    static bool DrawCallbackImpl(esp_lcd_panel_io_handle_t handle, esp_lcd_panel_io_event_data_t *data, void *ctx);

private:
};

#endif /* _GRAFIX_H_ */
