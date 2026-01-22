#ifndef _AUDIOASSET_H_
#define _AUDIOASSET_H_

#include "assets/BaseAsset.h"

struct AudioAsset : public BaseAsset
{
    int sampleRate = 0;
    int channels = 0;
    int bitsPerSample = 0;
    int dataSize = 0;
    float duration = 0.0f;

    AudioAsset()
        : BaseAsset()
    {}

    virtual ~AudioAsset() {}
};

#endif /* _AUDIOASSET_H_ */
