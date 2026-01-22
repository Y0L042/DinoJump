#pragma once

#include <Arduino.h>
#include <stdint.h>

// RGB565 defines
// RRRRR GGGGGG BBBBB
// 0-31 for R/B, 0-63 for G
#define R565(p) ((p & 0b1111100000000000) >> 11)
#define G565(p) ((p & 0b0000011111100000) >> 5)
#define B565(p) (p & 0b0000000000011111)

struct Timer
{
    int64_t start_time = 0;
    int64_t stop_time = 0;

    inline int64_t Start()
    {
        start_time = esp_timer_get_time();
        return start_time;
    }

    inline int64_t Stop()
    {
        stop_time = esp_timer_get_time();
        return stop_time;
    }

    inline int64_t Delta()
    {
        return (esp_timer_get_time() - start_time);
    }

    inline int64_t StopDelta()
    {
        return (stop_time - start_time);
    }

    inline int64_t Time()
    {
        return esp_timer_get_time();
    }
};


void resize_image(
    uint16_t *source, 
    size_t s_width, 
    size_t s_height, 
    uint16_t *target, 
    size_t t_width, 
    size_t t_height);

void scale_image(
        uint16_t *source,
        size_t s_width,
        size_t s_height,
        uint16_t *target,
        float scale);
