# Chaîne complète sur PC : outils C, apprentissage, vecteurs de test, démo, tableau de bord.
#   make          tout reconstruire     make test   tests Python + C     make firmware   cross-compilation STM32
CC     ?= gcc
CFLAGS := -std=c99 -O2 -Wall -Wextra -Werror -Icore -Ifirmware/inc

.PHONY: all train test firmware qemu-test clean
all: build/host_runner build/stream_runner train
	python3 tools/make_vectors.py
	python3 tools/export_demo.py
	python3 tools/build_dashboard.py

build/host_runner: core/evai.c core/evai.h core/model_data.h tools/host_runner.c | build
	$(CC) $(CFLAGS) core/evai.c tools/host_runner.c -lm -o $@

build/stream_runner: core/evai.c firmware/src/stream.c tools/stream_runner.c core/model_data.h | build
	$(CC) $(CFLAGS) core/evai.c firmware/src/stream.c tools/stream_runner.c -lm -o $@

train:
	python3 tools/train.py

test: build/host_runner build/stream_runner
	python3 -m pytest -q

firmware:
	$(MAKE) -C firmware deps all

qemu-test:
	$(MAKE) -C firmware qemu-test

build:
	mkdir -p build

clean:
	rm -rf build
