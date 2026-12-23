# Firmware NUCLEO-F401RE + X-NUCLEO-IKS01A3, et test du même code sur Cortex-M4F émulé (QEMU, carte netduinoplus2).
#   make deps       récupère HAL, CMSIS et le pilote LSM6DSO de STMicroelectronics (versions figées)
#   make            build/evai_nucleo.elf, .bin et .hex à flasher (glisser le .bin sur le lecteur NODE_F401RE)
#   make qemu-test  exécute 60 fenêtres de test sur le Cortex-M4F émulé et compare au résultat PC

PREFIX  ?= arm-none-eabi-
CC      := $(PREFIX)gcc
OBJCOPY := $(PREFIX)objcopy
SIZE    := $(PREFIX)size
TP      := third_party
BUILD   := build

CPU     := -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard
CFLAGS  := $(CPU) -std=c99 -Os -g -Wall -Wextra -ffunction-sections -fdata-sections -fsingle-precision-constant \
           -I../core -Iinc -I$(TP)/lsm6dso-pid -I$(TP)/stm32f4xx_hal_driver/Inc \
           -I$(TP)/cmsis_device_f4/Include -I$(TP)/cmsis_core/CMSIS/Core/Include
LDFLAGS := $(CPU) -Wl,--gc-sections -Wl,--print-memory-usage -T STM32F401RETx_FLASH.ld

HAL     := stm32f4xx_hal stm32f4xx_hal_cortex stm32f4xx_hal_rcc stm32f4xx_hal_rcc_ex stm32f4xx_hal_gpio \
           stm32f4xx_hal_i2c stm32f4xx_hal_uart stm32f4xx_hal_dma stm32f4xx_hal_pwr stm32f4xx_hal_pwr_ex
SRC     := src/main.c src/sensor.c src/stream.c ../core/evai.c $(TP)/lsm6dso-pid/lsm6dso_reg.c \
           $(TP)/cmsis_device_f4/Source/Templates/system_stm32f4xx.c \
           $(addprefix $(TP)/stm32f4xx_hal_driver/Src/,$(addsuffix .c,$(HAL)))
ASM     := $(TP)/cmsis_device_f4/Source/Templates/gcc/startup_stm32f401xe.s

.PHONY: all deps qemu-test clean

all: $(BUILD)/evai_nucleo.bin

deps:
	./fetch_deps.sh

$(BUILD)/evai_nucleo.elf: $(SRC) $(ASM) ../core/model_data.h | $(BUILD)
	$(CC) $(CFLAGS) -DSTM32F401xE -DUSE_HAL_DRIVER $(SRC) $(ASM) $(LDFLAGS) \
	  -Wl,--defsym=FLASH_SIZE=512K -Wl,--defsym=RAM_SIZE=96K --specs=nano.specs --specs=nosys.specs -lm \
	  -Wl,-Map=$(BUILD)/evai_nucleo.map -o $@
	$(SIZE) $@

$(BUILD)/evai_nucleo.bin: $(BUILD)/evai_nucleo.elf
	$(OBJCOPY) -O binary $< $@
	$(OBJCOPY) -O ihex $< $(BUILD)/evai_nucleo.hex

# Cible de test : même bibliothèque evai, fenêtres de test en flash, résultats écrits par semihosting.
$(BUILD)/evai_qemu.elf: qemu/test_main.c qemu/test_vectors.h ../core/evai.c | $(BUILD)
	$(CC) $(CFLAGS) -DSTM32F405xx -Iqemu qemu/test_main.c ../core/evai.c \
	  $(TP)/cmsis_device_f4/Source/Templates/system_stm32f4xx.c \
	  $(TP)/cmsis_device_f4/Source/Templates/gcc/startup_stm32f405xx.s $(LDFLAGS) \
	  -Wl,--defsym=FLASH_SIZE=1024K -Wl,--defsym=RAM_SIZE=128K --specs=nano.specs --specs=rdimon.specs -lm -o $@

qemu-test: $(BUILD)/evai_qemu.elf
	timeout 120 qemu-system-arm -M netduinoplus2 -nographic -semihosting-config enable=on,target=native \
	  -kernel $< > $(BUILD)/qemu_out.txt
	python3 qemu/check.py $(BUILD)/qemu_out.txt

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)
