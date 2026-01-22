#pragma once

#include "UID.h"
#include "assets/ImageAsset.h"

#include "assets/Asset_Chrome_T_Rex_Left_Run.h"
#include "assets/Asset_Chrome_T_Rex_Right_Run.h"
#include "assets/Asset_Chrome_T_Rex_Left_Duck.h"
#include "assets/Asset_Chrome_T_Rex_Right_Duck.h"

#include "assets/Asset__1_Cactus_Chrome_Dino.h"
#include "assets/Asset__3_Cactus_Chrome_Dino.h"



struct DinoAsset
{
    UID uid;

    Asset_Chrome_T_Rex_Left_Run LRun;
    Asset_Chrome_T_Rex_Right_Run RRun;
    Asset_Chrome_T_Rex_Left_Duck LDuck;
    Asset_Chrome_T_Rex_Right_Duck RDuck;

    DinoAsset() = default;
    ~DinoAsset() = default;
};



struct CactusAsset
{
    UID uid;

    Asset__1_Cactus_Chrome_Dino One;
    Asset__3_Cactus_Chrome_Dino Three;

    CactusAsset() = default;
    ~CactusAsset() = default;
};