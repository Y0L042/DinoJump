#include "UID.h"

guid_t UID::nextID = 0;

UID::UID()
    : id(++nextID)
{}