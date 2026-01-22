#pragma once

#include <stdint.h>

typedef uint64_t guid_t;

struct UID
{
    static guid_t nextID;

    guid_t id = 0;

    UID();
    ~UID() = default;

    bool operator==(UID& other) const
    {
        return (this->id == other.id);
    }

    bool operator!=(UID& other) const
    {
        return (this->id != other.id);
    }
};