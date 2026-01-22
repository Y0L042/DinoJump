#include "utils.h"

#include <Raymath.h>

#define CI2X(i, width) (size_t)((i) % width)
#define CI2Y(i, width) (size_t)((i) / width)
#define CXY2I(x, y, width) (size_t)((x) + ((y) * width))

static void scale2x(
        uint16_t *source,
        size_t s_width,
        size_t s_height,
        uint16_t *target);


void resize_image(
    uint16_t *source, 
    size_t s_width, 
    size_t s_height, 
    uint16_t *target, 
    size_t t_width, 
    size_t t_height)
{
    float target_scale = 1.0f;

    if (t_width)
    {
        target_scale = (float)t_width / (float)s_width;
    }
    else
    {
        target_scale = (float)t_height / (float)s_height;
    }

    scale_image(source, s_width, s_height, target, target_scale);
}

void scale_image(
        uint16_t *source,
        size_t s_width,
        size_t s_height,
        uint16_t *target,
        float target_scale)
{
    if (FloatEquals(target_scale, 1.0))
    {

    }
    else if (FloatEquals(target_scale, 2.0))
    {
        scale2x(source, s_width, s_height, target);
    }
    else if (FloatEquals(target_scale, 3.0))
    {

    }
    else if (FloatEquals(target_scale, 1.0))
    {

    }

}

void scale2x(
        uint16_t *source,
        size_t s_width,
        size_t s_height,
        uint16_t *target)
{
    // Scale inner pixels, ignore border pixels
    for (size_t y = 1; y < s_height - 1; y++)
    {
        for (size_t x = 1; x < s_width - 1; x++)
        {
            // source x, y = target 2x, 2y

            uint16_t A = source[CXY2I(x-1,  y-1,    s_width)];
            uint16_t B = source[CXY2I(x,    y-1,    s_width)];
            uint16_t C = source[CXY2I(x+1,  y-1,    s_width)];
            uint16_t D = source[CXY2I(x-1,  y,      s_width)];
            uint16_t E = source[CXY2I(x,    y,      s_width)];
            uint16_t F = source[CXY2I(x+1,  y,      s_width)];
            uint16_t G = source[CXY2I(x-1,  y+1,    s_width)];
            uint16_t H = source[CXY2I(x,    y+1,    s_width)];
            uint16_t I = source[CXY2I(x+1,  y+1,    s_width)];

            uint16_t E0, E1, E2, E3 = 0;

            if (B != H && D != F) 
            {
                E0 = D == B ? D : E;
                E1 = B == F ? F : E;
                E2 = D == H ? D : E;
                E3 = H == F ? F : E;
            } 
            else 
            {
                E0 = E;
                E1 = E;
                E2 = E;
                E3 = E;
            }

            target[CXY2I(x*2,   y*2,    s_width*2)] = E0;
            target[CXY2I(x*2+1, y*2,    s_width*2)] = E1;
            target[CXY2I(x*2,   y*2+1,  s_width*2)] = E2;
            target[CXY2I(x*2+1, y*2+1,  s_width*2)] = E3;
        }
    }

    // Top edge (excluding corners)
    for (int x = 1; x < s_width - 1; x++) 
    {
        uint16_t E0 = target[CXY2I(x*2,   0, s_width*2)];
        uint16_t E1 = target[CXY2I(x*2+1, 0, s_width*2)];
        target[CXY2I(x*2,   0, s_width*2)] = E0;
        target[CXY2I(x*2,   1, s_width*2)] = E0;
        target[CXY2I(x*2+1, 0, s_width*2)] = E1;
        target[CXY2I(x*2+1, 1, s_width*2)] = E1;
    }

    // Bottom edge (excluding corners)
    for (int x = 1; x < s_width - 1; x++) 
    {
        uint16_t E2 = target[CXY2I(x*2,   (s_height-1)*2, s_width*2)];
        uint16_t E3 = target[CXY2I(x*2+1, (s_height-1)*2, s_width*2)];
        target[CXY2I(x*2,   (s_height-1)*2,   s_width*2)] = E2;
        target[CXY2I(x*2,   (s_height-1)*2+1, s_width*2)] = E2;
        target[CXY2I(x*2+1, (s_height-1)*2,   s_width*2)] = E3;
        target[CXY2I(x*2+1, (s_height-1)*2+1, s_width*2)] = E3;
    }

    // Left edge (excluding corners)
    for (int y = 1; y < s_height - 1; y++) 
    {
        uint16_t E0 = target[CXY2I(0, y*2,   s_width*2)];
        uint16_t E2 = target[CXY2I(0, y*2+1, s_width*2)];
        target[CXY2I(0, y*2,   s_width*2)] = E0;
        target[CXY2I(1, y*2,   s_width*2)] = E0;
        target[CXY2I(0, y*2+1, s_width*2)] = E2;
        target[CXY2I(1, y*2+1, s_width*2)] = E2;
    }

    // Right edge (excluding corners)
    for (int y = 1; y < s_height - 1; y++) 
    {
        uint16_t E1 = target[CXY2I((s_width-1)*2, y*2,   s_width*2)];
        uint16_t E3 = target[CXY2I((s_width-1)*2, y*2+1, s_width*2)];
        target[CXY2I((s_width-1)*2,   y*2,   s_width*2)] = E1;
        target[CXY2I((s_width-1)*2+1, y*2,   s_width*2)] = E1;
        target[CXY2I((s_width-1)*2,   y*2+1, s_width*2)] = E3;
        target[CXY2I((s_width-1)*2+1, y*2+1, s_width*2)] = E3;
    }

    // Border corner pixels
    // Corner (0,0) - top-left
    uint16_t E0_tl = target[CXY2I(0, 0, s_width*2)];
    target[CXY2I(0, 0, s_width*2)] = E0_tl;
    target[CXY2I(1, 0, s_width*2)] = E0_tl;
    target[CXY2I(0, 1, s_width*2)] = E0_tl;
    target[CXY2I(1, 1, s_width*2)] = E0_tl;

    // Corner (s_width-1, 0) - top-right
    uint16_t E0_tr = target[CXY2I((s_width-1)*2, 0, s_width*2)];
    target[CXY2I((s_width-1)*2,   0, s_width*2)] = E0_tr;
    target[CXY2I((s_width-1)*2+1, 0, s_width*2)] = E0_tr;
    target[CXY2I((s_width-1)*2,   1, s_width*2)] = E0_tr;
    target[CXY2I((s_width-1)*2+1, 1, s_width*2)] = E0_tr;

    // Corner (0, s_height-1) - bottom-left
    uint16_t E0_bl = target[CXY2I(0, (s_height-1)*2, s_width*2)];
    target[CXY2I(0, (s_height-1)*2,   s_width*2)] = E0_bl;
    target[CXY2I(1, (s_height-1)*2,   s_width*2)] = E0_bl;
    target[CXY2I(0, (s_height-1)*2+1, s_width*2)] = E0_bl;
    target[CXY2I(1, (s_height-1)*2+1, s_width*2)] = E0_bl;

    // Corner (s_width-1, s_height-1) - bottom-right
    uint16_t E0_br = target[CXY2I((s_width-1)*2, (s_height-1)*2, s_width*2)];
    target[CXY2I((s_width-1)*2,   (s_height-1)*2,   s_width*2)] = E0_br;
    target[CXY2I((s_width-1)*2+1, (s_height-1)*2,   s_width*2)] = E0_br;
    target[CXY2I((s_width-1)*2,   (s_height-1)*2+1, s_width*2)] = E0_br;
    target[CXY2I((s_width-1)*2+1, (s_height-1)*2+1, s_width*2)] = E0_br;
}

#undef CI2X
#undef CI2Y
#undef CXY2I

