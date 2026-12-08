MOD = nescore
ARCH ?= armv7m
MPY_DIR ?= micropython
SRC = bindings.c port.cpp infones/InfoNES.cpp infones/K6502.cpp \
      infones/InfoNES_pAPU.cpp mappers.cpp
CPP_O = $(addprefix $(BUILD)/,$(patsubst %.cpp,%.o,$(filter %.cpp,$(SRC))))
CFLAGS_EXTRA = -Iinfones -include compat.h -MMD -MP -Wno-unused-function \
               -Wno-unused-variable -Wno-unused-but-set-variable \
               -Wno-unknown-pragmas

include $(MPY_DIR)/py/dynruntime.mk
-include $(SRC_O:.o=.d) $(CPP_O:.o=.d)

# The ARM native linker assumes mpy_init is in the first object. Keep bindings first.
$(BUILD)/$(MOD).mpy: $(CPP_O)
$(CPP_O): | $(BUILD)/infones/
$(BUILD)/infones/:
	$(Q)$(MKDIR) -p $@

CXX = $(CROSS)g++
$(BUILD)/%.o: %.cpp $(CONFIG_H) Makefile
	$(ECHO) "CXX $<"
	$(Q)$(CXX) $(filter-out -std=c99,$(CFLAGS)) -std=c++17 \
	    -fno-exceptions -fno-rtti -fno-threadsafe-statics -c $< -o $@

.PHONY: check-native install
all: check-native
check-native: $(MOD).mpy $(BUILD)/bindings.o
	$(Q)$(PYTHON) check_native.py --mpy-dir "$(MPY_DIR)" \
	    --object $(BUILD)/bindings.o --module $(MOD).mpy
install: check-native
	cp $(MOD).mpy ../../badge/apps/nes/$(MOD).mpy
