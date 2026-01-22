#ifndef _VIDEOASSET_H_
#define _VIDEOASSET_H_

#include "assets/BaseAsset.h"

struct VideoAsset : public BaseAsset
{
    int width = 0;
    int height = 0;
    float fps = 0.0f;
    int frameCount = 0;
    float duration = 0.0f;
    int dataSize = 0;

    VideoAsset()
        : BaseAsset()
    {}

    virtual ~VideoAsset() {}
};

#endif /* _VIDEOASSET_H_ */
