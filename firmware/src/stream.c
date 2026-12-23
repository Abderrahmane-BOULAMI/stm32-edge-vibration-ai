/* Trame série JSON d'une ligne par fenêtre, lue par le tableau de bord (Web Serial) ou un simple terminal.
 * Sans printf : seulement des entiers, pour garder un firmware léger. */
#include "stream.h"

#include <math.h>

static char *put_s(char *p, const char *s)
{
    while (*s) *p++ = *s++;
    return p;
}

static char *put_i(char *p, int32_t v)
{
    char tmp[12];
    int n = 0;
    uint32_t u = (v < 0) ? (uint32_t)(-(v + 1)) + 1u : (uint32_t)v;
    if (v < 0) *p++ = '-';
    do { tmp[n++] = (char)('0' + u % 10u); u /= 10u; } while (u);
    while (n) *p++ = tmp[--n];
    return p;
}

static char *put_arr(char *p, const int32_t *v, int n)
{
    *p++ = '[';
    for (int i = 0; i < n; i++) {
        if (i) *p++ = ',';
        p = put_i(p, v[i]);
    }
    *p++ = ']';
    return p;
}

int stream_format(char *buf, uint32_t seq, const evai_result_t *r, const int16_t *raw, uint32_t infer_us)
{
    int32_t tmp[128];
    char *p = buf;
    p = put_s(p, "{\"n\":");    p = put_i(p, (int32_t)seq);
    p = put_s(p, ",\"st\":");   p = put_i(p, r->state);
    p = put_s(p, ",\"a\":");    p = put_i(p, (int32_t)(r->anomaly * 1000.0f));     /* millièmes du seuil */
    p = put_s(p, ",\"rms\":");  p = put_i(p, (int32_t)(r->rms_g * 1000.0f));       /* mg */
    p = put_s(p, ",\"us\":");   p = put_i(p, (int32_t)infer_us);
    for (int c = 0; c < EVAI_CLASSES; c++) tmp[c] = (int32_t)(r->probs[c] * 1000.0f + 0.5f);
    p = put_s(p, ",\"p\":");    p = put_arr(p, tmp, EVAI_CLASSES);                  /* pour mille */
    for (int b = 0; b < EVAI_BANDS; b++) tmp[b] = (int32_t)(r->features[5 + b] * 100.0f);
    p = put_s(p, ",\"b\":");    p = put_arr(p, tmp, EVAI_BANDS);                    /* log10 énergie x100 */
    int32_t mean = 0;
    for (int i = 0; i < EVAI_N; i++) mean += raw[i];
    mean /= EVAI_N;
    for (int i = 0; i < 128; i++)                                                   /* forme d'onde : 1 point sur 2 */
        tmp[i] = (int32_t)lroundf((float)(raw[i * 2] - mean) * EVAI_LSB_G * 1000.0f);
    p = put_s(p, ",\"w\":");    p = put_arr(p, tmp, 128);                           /* mg, 154 premières ms */
    p = put_s(p, "}\r\n");
    return (int)(p - buf);
}
