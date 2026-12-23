# VibraEdge : diagnostic vibratoire par IA embarquée sur STM32

[![ci](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)

Un démonstrateur Edge AI pensé pour un salon : un accéléromètre **LSM6DSO** posé sur une machine tournante,
une carte **NUCLEO-F401RE** (Cortex-M4F, 84 MHz) qui diagnostique l'état de la machine toutes les 307 ms,
et un tableau de bord qui montre en direct le signal, le spectre, la décision du réseau de neurones et le
score d'anomalie. Tout le calcul se fait **sur le microcontrôleur** : aucune donnée brute ne quitte la carte.

**Démo en ligne** : la page GitHub Pages de ce dépôt (dossier `docs/`) rejoue les trames du firmware ;
avec une carte branchée, le même tableau de bord se connecte en USB depuis Chrome ou Edge.

![Tableau de bord](docs/dashboard.png)

## Ce que fait la carte

| Étape | Détail |
|---|---|
| Acquisition | LSM6DSO en I²C (400 kHz), 1 667 Hz, ±4 g, FIFO en mode continu |
| Fenêtre | 512 échantillons de l'axe Z (307 ms), gravité retirée |
| Spectre | FFT 512 points en float32 sur la FPU, fenêtre de Hann |
| Caractéristiques | 38 : énergie de 32 bandes de 26 Hz, valeur efficace, crête, facteur de crête, kurtosis, asymétrie, centroïde |
| Réseau de neurones | 38 → 24 → 5, **quantifié int8** (accumulation int32), 1,1 Ko de poids |
| Défauts inconnus | score d'anomalie : distance aux 5 états appris, seuil calibré à 99,5 % |
| Sortie | une ligne JSON par fenêtre sur l'USART2 (port COM du ST-LINK), LED LD2 allumée en cas de défaut |

Le firmware occupe **22 Ko de flash et 11 Ko de RAM** sur les 512 Ko et 96 Ko du STM32F401RE.
Le temps d'inférence est mesuré sur la carte par le compteur de cycles DWT et affiché dans le tableau de bord.

## Les états reconnus

| État | Signature physique |
|---|---|
| Normal | petit 1x résiduel, passage des 7 pales, résonance de structure |
| Balourd | pic dominant à 1x la vitesse de rotation (24,6 Hz) |
| Désalignement | pics à 2x et 3x |
| Défaut de roulement | chocs à la fréquence BPFO qui excitent une résonance vers 530 Hz, kurtosis élevé |
| Jeu mécanique | harmoniques jusqu'à 10x, demi-harmoniques, signal écrêté |
| **Défaut inconnu** | tout ce qui sort du domaine appris (testé avec un défaut de pale jamais montré au réseau) |

![Signatures](docs/signatures.png)

Les fenêtres d'apprentissage viennent d'un simulateur physique (`tools/simulate.py`) : vitesse de rotation
variable (±8 %), gain de fixation du capteur variable, bruit, résonance de structure et machine voisine aléatoires,
quantification du LSM6DSO (0,122 mg/LSB). Le même firmware fonctionne sur un vrai moteur : il suffit de remplacer
les fenêtres simulées par des enregistrements réels et de relancer l'apprentissage.

## Résultats

Jeu de test indépendant (tirage aléatoire différent de l'apprentissage) :

| Mesure | Résultat |
|---|---|
| Exactitude du réseau int8, 5 états | **95,7 %** sur 1 500 fenêtres |
| Accord int8 / float32 | 99,6 % |
| Défauts inconnus détectés | **88,3 %** sur 300 fenêtres |
| Fausses alertes d'anomalie sur les états connus | 0,3 % |
| Taille des poids | 1 148 octets en int8, contre 4 244 en float32 |
| Même code C sur Cortex-M4F émulé (QEMU) | 60 états sur 60 identiques au PC, écart de probabilité 1e-6 |

![Matrice de confusion](docs/confusion.png)

Les erreurs restantes concernent surtout les défauts très faibles, confondus avec l'état normal : c'est le
comportement attendu quand la signature est noyée dans le bruit de la machine.

![Défaut inconnu](docs/dashboard_unknown.png)

## Une seule source de vérité

Le cœur du diagnostic (`core/evai.c`) est du C99 sans allocation dynamique. Il est compilé :

1. **sur PC**, pour être comparé à la référence Python (`tools/evai_ref.py`) à chaque test ;
2. **pour la NUCLEO-F401RE**, avec la HAL et le pilote LSM6DSO officiels de STMicroelectronics ;
3. **pour un Cortex-M4F émulé** (QEMU, carte netduinoplus2), qui exécute 60 fenêtres et compare ses résultats au PC.

Le mode démo du tableau de bord rejoue les trames produites par ce même code (`tools/stream_runner.c`) :
la démo montre exactement ce que la carte envoie.

Le modèle est aussi exporté en **ONNX** (`artifacts/model.onnx`), format accepté par **STM32Cube.AI (X-CUBE-AI)**
et ST Edge AI Developer Cloud pour comparer avec la chaîne de génération de code de ST.

## Matériel et câblage

| Élément | Référence |
|---|---|
| Carte | NUCLEO-F401RE |
| Capteurs | X-NUCLEO-IKS01A3 (LSM6DSO), enfichée sur les connecteurs Arduino |
| I²C1 | PB8 (SCL, D15), PB9 (SDA, D14), adresse 0x6B |
| USART2 | PA2 / PA3, port COM virtuel du ST-LINK, 115 200 bauds |
| LED | LD2 (PA5) : clignote si la machine est saine, fixe en cas de défaut |

Horloge : HSI 16 MHz, PLL à 84 MHz. Configuration équivalente sous STM32CubeMX : I2C1 en Fast Mode,
USART2 en asynchrone, SYS en Serial Wire.

## Utilisation

```bash
pip install -r requirements.txt
make            # outils C, apprentissage, export, vecteurs de test, démo, tableau de bord
make test       # tests : simulateur, modèle int8, parité C / Python, trame série, ONNX

make firmware   # récupère HAL, CMSIS et pilote LSM6DSO (versions figées), compile build/evai_nucleo.bin
make qemu-test  # exécute le code sur Cortex-M4F émulé et compare au PC
```

Pour flasher : glisser `firmware/build/evai_nucleo.bin` sur le lecteur `NODE_F401RE`, ou importer
`firmware/` dans STM32CubeIDE. Ouvrir ensuite `dashboard/index.html` dans Chrome ou Edge,
cliquer sur « Carte STM32 (USB) » et choisir le port du ST-LINK.

Exemple de trame :

```json
{"n":82,"st":3,"a":331,"rms":79,"us":0,"p":[0,0,0,1000,0],"b":[...32 bandes...],"w":[...128 points en mg...]}
```

## Organisation

```
core/         diagnostic embarqué (C99) : FFT, caractéristiques, réseau int8, anomalie ; model_data.h généré
firmware/     NUCLEO-F401RE : main, acquisition LSM6DSO, trame série ; Makefile ; test QEMU
tools/        simulateur, apprentissage et quantification, référence Python, export démo et figures
dashboard/    tableau de bord (Web Serial) avec mode démo intégré
tests/        pytest
artifacts/    modèle ONNX, modèle quantifié, métriques
```
