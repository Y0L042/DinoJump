#include "LIS3DH.h"

LIS3DH_CFG::LIS3DH_CFG()
    : lis3dh(Adafruit_LIS3DH())
{}

bool LIS3DH_CFG::Begin()
{
    Wire.begin(sda, scl);
    if ( !lis3dh.begin(0x18) )
    {
        Serial.println("LIS3DH did not start, stopping.");
        return false;
    }
    Serial.println("LIS3DH started.");

    // Config
    lis3dh.setRange(range);
    lis3dh.setDataRate(dataRate);
    lis3dh.setClick(clickpin, clickThresh);

    return true;
}

sensors_event_t LIS3DH_CFG::ReadEvent()
{
    lis3dh.getEvent(&eventCache);
    lis3dh.read();
    
    return eventCache;
}

Vec3 LIS3DH_CFG::GetAcceleration()
{
    Vec3 a;
    a.x = eventCache.acceleration.x;
    a.y = eventCache.acceleration.y;
    a.z = eventCache.acceleration.z;

    return a;
}

Vec3 LIS3DH_CFG::GetRawAcceleration()
{
    Vec3 a;
    a.x = lis3dh.x;
    a.y = lis3dh.y;
    a.z = lis3dh.z;

    return a;
}

