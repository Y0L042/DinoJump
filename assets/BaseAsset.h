#ifndef _BASEASSSET_H_
#define _BASEASSSET_H_

#include "assets/AssetTypes.h"

struct BaseAsset
{
    AssetTypes assetType = ASSET_TYPE_UNKNOWN;
    AssetExt assetExt = ASSET_EXT_UNKNOWN;
    const unsigned char *data;

    BaseAsset() 
        : 
            data(nullptr)
    {}
    ~BaseAsset() {}
    virtual const unsigned char *GetData() { return nullptr; }
};

#endif /* _BASEASSSET_H_ */
