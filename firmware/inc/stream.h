#ifndef STREAM_H
#define STREAM_H

#include <stdint.h>

#include "evai.h"

#define STREAM_MAX 1536

/* Écrit une ligne JSON (résultat, probabilités, spectre en 32 bandes, forme d'onde) ; retourne sa longueur. */
int stream_format(char *buf, uint32_t seq, const evai_result_t *r, const int16_t *raw, uint32_t infer_us);

#endif
