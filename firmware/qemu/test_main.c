/* Test sur Cortex-M4F émulé : exécute evai_run() sur les fenêtres de test embarquées en flash
 * et écrit une ligne par fenêtre (état, anomalie, probabilités) par semihosting. */
#include <stdio.h>
#include <stdlib.h>

#include "evai.h"
#include "test_vectors.h"

extern void initialise_monitor_handles(void);

int main(void)
{
    initialise_monitor_handles();
    evai_result_t r;
    printf("# evai sur Cortex-M4F, %d fenetres\n", TV_COUNT);
    for (int i = 0; i < TV_COUNT; i++) {
        evai_run(TV_WINDOWS[i], &r);
        printf("%d %d %ld", i, r.state, lroundf(r.anomaly * 1e5f));
        for (int c = 0; c < EVAI_CLASSES; c++) printf(" %ld", lroundf(r.probs[c] * 1e6f));
        printf("\n");
    }
    printf("# fin\n");
    exit(0);
}
