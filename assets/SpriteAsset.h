#ifndef _SPRITEASSET_H_
#define _SPRITEASSET_H_

#include "assets/BaseAsset.h"

struct SpriteAsset : public BaseAsset
{
    int frameWidth = 0;
    int frameHeight = 0;
    int frameCount = 0;
    int dataSize = 0;

    SpriteAsset()
        : BaseAsset()
    {}

    virtual ~SpriteAsset() {}

    virtual const unsigned char* GetFrame(int index) { return nullptr; }
};

#endif /* _SPRITEASSET_H_ */
