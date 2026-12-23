#include "evai.h"

#include <math.h>
#include <string.h>

#include "model_data.h"

#define PI_F 3.14159265358979f

static float s_re[EVAI_N];
static float s_im[EVAI_N];

static const char *const k_names[EVAI_CLASSES + 1] = {
    "normal", "balourd", "desalignement", "roulement", "jeu", "inconnu"};

const char *evai_state_name(int state)
{
    return (state >= 0 && state <= EVAI_CLASSES) ? k_names[state] : "?";
}

/* FFT complexe radix-2 en place (N = 512), calcul en float32 comme sur le Cortex-M4F. */
static void fft512(float *re, float *im)
{
    for (int i = 1, j = 0; i < EVAI_N; i++) {
        int bit = EVAI_N >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) {
            float t = re[i]; re[i] = re[j]; re[j] = t;
            t = im[i]; im[i] = im[j]; im[j] = t;
        }
    }
    for (int len = 2; len <= EVAI_N; len <<= 1) {
        float ang = -2.0f * PI_F / (float)len;
        for (int k = 0; k < len / 2; k++) {
            float wr = cosf(ang * (float)k), wi = sinf(ang * (float)k);
            for (int i = k; i < EVAI_N; i += len) {
                int j = i + len / 2;
                float xr = re[j] * wr - im[j] * wi;
                float xi = re[j] * wi + im[j] * wr;
                re[j] = re[i] - xr; im[j] = im[i] - xi;
                re[i] += xr;        im[i] += xi;
            }
        }
    }
}

void evai_features(const int16_t raw[EVAI_N], float out[EVAI_FEATURES])
{
    float mean = 0.0f;
    for (int i = 0; i < EVAI_N; i++) mean += (float)raw[i];
    mean /= (float)EVAI_N;

    float m2 = 0.0f, m3 = 0.0f, m4 = 0.0f, peak = 0.0f;
    for (int i = 0; i < EVAI_N; i++) {
        float x = ((float)raw[i] - mean) * EVAI_LSB_G;     /* gravité retirée, en g */
        float x2 = x * x;
        m2 += x2; m3 += x2 * x; m4 += x2 * x2;
        if (fabsf(x) > peak) peak = fabsf(x);
        float hann = 0.5f - 0.5f * cosf(2.0f * PI_F * (float)i / (float)EVAI_N);
        s_re[i] = x * hann;
        s_im[i] = 0.0f;
    }
    m2 /= (float)EVAI_N; m3 /= (float)EVAI_N; m4 /= (float)EVAI_N;
    float rms = sqrtf(m2) + 1e-6f;
    out[0] = log10f(rms);
    out[1] = log10f(peak + 1e-6f);
    out[2] = peak / rms;                                 /* facteur de crête */
    out[3] = m4 / (m2 * m2 + 1e-12f);                    /* kurtosis : chocs de roulement */
    out[4] = m3 / (m2 * rms + 1e-12f);                   /* asymétrie : écrêtage du jeu mécanique */

    fft512(s_re, s_im);
    float total = 0.0f, centroid = 0.0f;
    for (int b = 0; b < EVAI_BANDS; b++) {
        float e = 0.0f;
        for (int k = b * 8; k < b * 8 + 8; k++) {
            if (k == 0) continue;                        /* composante continue ignorée */
            float p = s_re[k] * s_re[k] + s_im[k] * s_im[k];
            e += p;
            centroid += p * (float)k;
        }
        total += e;
        out[5 + b] = log10f(e + 1e-9f);
    }
    out[5 + EVAI_BANDS] = centroid / (total + 1e-12f) * (EVAI_FS / (float)EVAI_N) / 833.0f;
}

static int32_t q8(float v)
{
    float r = floorf(v + 0.5f);
    if (r > 127.0f) r = 127.0f;
    if (r < -127.0f) r = -127.0f;
    return (int32_t)r;
}

void evai_run(const int16_t raw[EVAI_N], evai_result_t *res)
{
    float z[EVAI_FEATURES];
    int8_t qin[EVAI_FEATURES], qh[EVAI_HIDDEN];

    evai_features(raw, res->features);
    for (int j = 0; j < EVAI_FEATURES; j++) {
        z[j] = (res->features[j] - EVAI_MEAN[j]) / EVAI_STD[j];
        qin[j] = (int8_t)q8(z[j] / EVAI_S_IN);
    }

    /* Couche cachée : produits int8 accumulés en int32, ReLU, re-quantification int8. */
    for (int h = 0; h < EVAI_HIDDEN; h++) {
        int32_t acc = EVAI_B1[h];
        for (int j = 0; j < EVAI_FEATURES; j++) acc += (int32_t)EVAI_W1[h][j] * qin[j];
        float a = (float)acc * EVAI_M1;
        if (a < 0.0f) a = 0.0f;
        qh[h] = (int8_t)q8(a / EVAI_S_H);
    }

    /* Couche de sortie puis softmax en float (unité FPU du Cortex-M4F). */
    float logit[EVAI_CLASSES], mx = -1e30f, sum = 0.0f;
    for (int c = 0; c < EVAI_CLASSES; c++) {
        int32_t acc = EVAI_B2[c];
        for (int h = 0; h < EVAI_HIDDEN; h++) acc += (int32_t)EVAI_W2[c][h] * qh[h];
        logit[c] = (float)acc * EVAI_M2;
        if (logit[c] > mx) mx = logit[c];
    }
    int best = 0;
    for (int c = 0; c < EVAI_CLASSES; c++) {
        res->probs[c] = expf(logit[c] - mx);
        sum += res->probs[c];
    }
    for (int c = 0; c < EVAI_CLASSES; c++) {
        res->probs[c] /= sum;
        if (res->probs[c] > res->probs[best]) best = c;
    }

    /* Score d'anomalie : pour chaque classe, moyenne des 3 plus grands écarts normalisés au carré ;
       on garde la classe la plus proche. Un défaut inconnu ressort sur quelques caractéristiques seulement. */
    float dmin = 1e30f;
    for (int c = 0; c < EVAI_CLASSES; c++) {
        float t0 = 0.0f, t1 = 0.0f, t2 = 0.0f;           /* trois plus grandes valeurs, t0 >= t1 >= t2 */
        for (int j = 0; j < EVAI_FEATURES; j++) {
            float u = (z[j] - EVAI_MU[c][j]) / EVAI_SD[c][j];
            float u2 = u * u;
            if (u2 > t0) { t2 = t1; t1 = t0; t0 = u2; }
            else if (u2 > t1) { t2 = t1; t1 = u2; }
            else if (u2 > t2) { t2 = u2; }
        }
        float d = (t0 + t1 + t2) / 3.0f;
        if (d < dmin) dmin = d;
    }
    res->anomaly = dmin / EVAI_ANOMALY_THRESHOLD;
    res->rms_g = powf(10.0f, res->features[0]);
    res->state = (res->anomaly >= 1.0f) ? EVAI_UNKNOWN : best;
}
