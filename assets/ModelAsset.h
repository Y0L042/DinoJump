#ifndef _MODELASSET_H_
#define _MODELASSET_H_

#include "assets/BaseAsset.h"

struct ModelAsset : public BaseAsset
{
    int vertexCount = 0;
    int triangleCount = 0;
    int vertexDataSize = 0;
    int normalDataSize = 0;
    int uvDataSize = 0;
    int totalDataSize = 0;
    bool hasNormals = false;
    bool hasUVs = false;

    ModelAsset()
        : BaseAsset()
    {}

    virtual ~ModelAsset() {}

    virtual const float* GetVertices() { return nullptr; }
    virtual const float* GetNormals() { return nullptr; }
    virtual const float* GetUVs() { return nullptr; }
};

#endif /* _MODELASSET_H_ */
