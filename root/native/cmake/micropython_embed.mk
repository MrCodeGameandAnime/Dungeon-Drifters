MICROPYTHON_TOP ?= out/vendor/micropython
CFLAGS += -Iruntime
ifeq ($(DD_ANDROID),1)
CFLAGS += --target=aarch64-linux-android26
else ifeq ($(OS),Windows_NT)
CFLAGS += -Iruntime/win_compat
endif
VPATH += runtime
SRC_QSTR += $(MICROPYTHON_TOP)/extmod/modre.c $(MICROPYTHON_TOP)/extmod/modrandom.c
SRC_QSTR += $(MICROPYTHON_TOP)/extmod/modjson.c
SRC_QSTR += runtime/dd_platform.c
include $(MICROPYTHON_TOP)/ports/embed/embed.mk
