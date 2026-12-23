/* Exécute le code embarqué sur PC : lit des fenêtres int16 (512 valeurs par fenêtre) et écrit un CSV des résultats. */
#include <stdio.h>
#include <stdlib.h>

#include "evai.h"

int main(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "usage : %s fenetres.bin > resultats.csv\n", argv[0]);
        return 2;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror(argv[1]); return 1; }
    int16_t raw[EVAI_N];
    evai_result_t r;
    printf("state,anomaly,rms_g");
    for (int c = 0; c < EVAI_CLASSES; c++) printf(",p%d", c);
    for (int j = 0; j < EVAI_FEATURES; j++) printf(",f%d", j);
    printf("\n");
    while (fread(raw, sizeof(int16_t), EVAI_N, f) == EVAI_N) {
        evai_run(raw, &r);
        printf("%d,%.6g,%.6g", r.state, r.anomaly, r.rms_g);
        for (int c = 0; c < EVAI_CLASSES; c++) printf(",%.6g", r.probs[c]);
        for (int j = 0; j < EVAI_FEATURES; j++) printf(",%.7g", r.features[j]);
        printf("\n");
    }
    fclose(f);
    return 0;
}
