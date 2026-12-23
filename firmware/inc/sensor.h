#ifndef SENSOR_H
#define SENSOR_H

#include "stm32f4xx_hal.h"

/* Configure le LSM6DSO : 1 667 Hz, ±4 g, FIFO continue. Retourne 0 si le capteur répond (WHO_AM_I = 0x6C). */
int sensor_init(I2C_HandleTypeDef *i2c);

/* Vide la FIFO dans dst (axe Z, valeurs brutes int16) ; retourne le nombre d'échantillons lus. */
int sensor_read_fifo(int16_t *dst, int max);

#endif
