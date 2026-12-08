#include "InfoNES.h"
#include "InfoNES_Mapper.h"
#include "K6502.h"

const MapperTable_tag MapperTable[] = {
    {0, Map0_Init},
    {1, Map1_Init},
    {-1, nullptr},
};

#include "infones/mapper/InfoNES_Mapper_000.cpp"
#include "infones/mapper/InfoNES_Mapper_001.cpp"
