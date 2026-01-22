#pragma once

#include <Wire.h>
#include <Adafruit_LIS3DH.h>
#include <Adafruit_Sensor.h>
#include <stdint.h>

struct Vec3
{
    float x, y, z;
};

struct LIS3DH_CFG
{
    Adafruit_LIS3DH lis3dh;
    uint8_t scl = 17;
    uint8_t sda = 18;
    lis3dh_range_t range = LIS3DH_RANGE_8_G;
    lis3dh_dataRate_t dataRate = LIS3DH_DATARATE_100_HZ;
    uint8_t clickpin = 1;
    uint8_t clickThresh = 30;

    sensors_event_t eventCache;


    LIS3DH_CFG();

    bool Begin();
    sensors_event_t ReadEvent();

    Vec3 GetAcceleration();
    Vec3 GetRawAcceleration();
};
