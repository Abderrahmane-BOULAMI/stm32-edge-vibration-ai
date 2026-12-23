/* Produit sur PC les trames série exactes du firmware (core + firmware/src/stream.c) pour le mode démo. */
#include <stdio.h>

#include "evai.h"
#include "stream.h"

int main(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "usage : %s fenetres.bin > trames.jsonl\n", argv[0]);
        return 2;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror(argv[1]); return 1; }
    static int16_t raw[EVAI_N];
    static char line[STREAM_MAX];
    evai_result_t r;
    unsigned seq = 0;
    while (fread(raw, sizeof(int16_t), EVAI_N, f) == EVAI_N) {
        evai_run(raw, &r);
        int n = stream_format(line, seq++, &r, raw, 0);
        fwrite(line, 1, (size_t)n, stdout);
    }
    fclose(f);
    return 0;
}
