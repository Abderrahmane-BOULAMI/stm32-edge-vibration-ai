/*
 * evai : diagnostic vibratoire embarqué (Edge AI) pour microcontrôleur STM32.
 * Code C99 portable, sans allocation dynamique : prétraitement, FFT, 38 caractéristiques,
 * réseau de neurones quantifié int8 (38 -> 24 -> 5) et score d'anomalie pour les défauts inconnus.
 * Le même fichier est compilé sur PC (tests, comparaison avec Python) et sur la carte NUCLEO-F401RE.
 */
#ifndef EVAI_H
#define EVAI_H

#include <stdint.h>

#define EVAI_N          512      /* échantillons par fenêtre (307 ms à 1 667 Hz) */
#define EVAI_FS         1666.67f /* Hz, ODR du LSM6DSO */
#define EVAI_LSB_G      0.000122f/* g par LSB à ±4 g */
#define EVAI_BANDS      32       /* bandes de 26 Hz entre 0 et 833 Hz */
#define EVAI_FEATURES   38
#define EVAI_CLASSES    5
#define EVAI_UNKNOWN    EVAI_CLASSES /* état retourné quand le score d'anomalie dépasse le seuil */

typedef struct {
    float features[EVAI_FEATURES];   /* caractéristiques brutes (log énergies, facteur de crête, kurtosis...) */
    float probs[EVAI_CLASSES];       /* probabilités en sortie du réseau */
    float anomaly;                   /* score d'anomalie normalisé : >= 1 signifie hors domaine connu */
    float rms_g;                     /* valeur efficace en g, gravité retirée */
    int   state;                     /* 0..4 classe connue, EVAI_UNKNOWN si anomalie */
} evai_result_t;

/* Calcule les 38 caractéristiques d'une fenêtre brute int16 (axe Z du capteur). */
void evai_features(const int16_t raw[EVAI_N], float out[EVAI_FEATURES]);

/* Diagnostic complet d'une fenêtre : caractéristiques, inférence int8, anomalie et décision. */
void evai_run(const int16_t raw[EVAI_N], evai_result_t *res);

/* Nom court de l'état (« normal », « balourd »... « inconnu »), utilisé dans la trame série. */
const char *evai_state_name(int state);

#endif
