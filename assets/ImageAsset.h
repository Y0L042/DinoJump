#ifndef _IMAGEASSET_H_
#define _IMAGEASSET_H_

#include "assets/BaseAsset.h"

struct ImageAsset : public BaseAsset
{
    int width = 0;
    int height = 0;
    int dataSize = 0;
    bool hasTransparency = false;

    ImageAsset()
        : BaseAsset()
    {}

    virtual ~ImageAsset() {}
};

#endif /* _IMAGEASSET_H_ */
