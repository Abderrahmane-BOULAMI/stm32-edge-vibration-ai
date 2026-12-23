/*
 * Démonstrateur Edge AI : diagnostic vibratoire sur NUCLEO-F401RE + X-NUCLEO-IKS01A3 (LSM6DSO).
 * Toutes les 307 ms : 512 échantillons de l'axe Z, 38 caractéristiques, réseau int8, score d'anomalie,
 * puis une ligne JSON sur l'USART2 (port COM virtuel du ST-LINK, 115 200 bauds).
 * LED LD2 : clignote à chaque fenêtre si la machine est saine, reste allumée si un défaut est détecté.
 */
#include <string.h>

#include "evai.h"
#include "sensor.h"
#include "stm32f4xx_hal.h"
#include "stream.h"

I2C_HandleTypeDef hi2c1;
UART_HandleTypeDef huart2;

static int16_t s_acq[EVAI_N];      /* fenêtre en cours d'acquisition */
static int16_t s_win[EVAI_N];      /* fenêtre en cours de traitement */
static char s_line[STREAM_MAX];

static void clock_84mhz(void);
static void gpio_init(void);
static void i2c1_init(void);
static void usart2_init(void);

static void uart_puts(const char *s)
{
    HAL_UART_Transmit(&huart2, (uint8_t *)s, (uint16_t)strlen(s), 100);
}

int main(void)
{
    HAL_Init();
    clock_84mhz();
    gpio_init();
    i2c1_init();
    usart2_init();

    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;   /* compteur de cycles pour mesurer l'inférence */
    DWT->CYCCNT = 0;
    DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;

    if (sensor_init(&hi2c1) != 0) {
        for (;;) {                                    /* capteur absent : message et LED rapide */
            uart_puts("{\"err\":\"LSM6DSO introuvable sur I2C1 (PB8/PB9)\"}\r\n");
            HAL_GPIO_TogglePin(GPIOA, GPIO_PIN_5);
            HAL_Delay(100);
        }
    }
    uart_puts("{\"boot\":\"evai\",\"fs\":1667,\"n\":512,\"classes\":[\"normal\",\"balourd\",\"desalignement\","
              "\"roulement\",\"jeu\"]}\r\n");

    uint32_t seq = 0;
    int filled = 0;
    evai_result_t res;
    for (;;) {
        int got = sensor_read_fifo(&s_acq[filled], EVAI_N - filled);
        if (got > 0) filled += got;
        if (filled < EVAI_N) continue;

        memcpy(s_win, s_acq, sizeof(s_win));          /* la FIFO du capteur continue de se remplir */
        filled = 0;
        uint32_t t0 = DWT->CYCCNT;
        evai_run(s_win, &res);
        uint32_t us = (DWT->CYCCNT - t0) / (SystemCoreClock / 1000000u);

        int len = stream_format(s_line, seq++, &res, s_win, us);
        HAL_UART_Transmit(&huart2, (uint8_t *)s_line, (uint16_t)len, 200);
        if (res.state == 0) HAL_GPIO_TogglePin(GPIOA, GPIO_PIN_5);
        else HAL_GPIO_WritePin(GPIOA, GPIO_PIN_5, GPIO_PIN_SET);
    }
}

/* HSI 16 MHz -> PLL -> 84 MHz (fréquence maximale du STM32F401). */
static void clock_84mhz(void)
{
    RCC_OscInitTypeDef osc = {0};
    RCC_ClkInitTypeDef clk = {0};
    __HAL_RCC_PWR_CLK_ENABLE();
    __HAL_PWR_VOLTAGESCALING_CONFIG(PWR_REGULATOR_VOLTAGE_SCALE2);
    osc.OscillatorType = RCC_OSCILLATORTYPE_HSI;
    osc.HSIState = RCC_HSI_ON;
    osc.HSICalibrationValue = RCC_HSICALIBRATION_DEFAULT;
    osc.PLL.PLLState = RCC_PLL_ON;
    osc.PLL.PLLSource = RCC_PLLSOURCE_HSI;
    osc.PLL.PLLM = 16;
    osc.PLL.PLLN = 336;
    osc.PLL.PLLP = RCC_PLLP_DIV4;
    osc.PLL.PLLQ = 7;
    HAL_RCC_OscConfig(&osc);
    clk.ClockType = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK | RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
    clk.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
    clk.AHBCLKDivider = RCC_SYSCLK_DIV1;
    clk.APB1CLKDivider = RCC_HCLK_DIV2;
    clk.APB2CLKDivider = RCC_HCLK_DIV1;
    HAL_RCC_ClockConfig(&clk, FLASH_LATENCY_2);
}

static void gpio_init(void)
{
    GPIO_InitTypeDef g = {0};
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_GPIOB_CLK_ENABLE();
    g.Pin = GPIO_PIN_5;                               /* LED LD2 */
    g.Mode = GPIO_MODE_OUTPUT_PP;
    HAL_GPIO_Init(GPIOA, &g);
}

/* I2C1 sur PB8 (SCL) et PB9 (SDA) : connecteur Arduino D15/D14 de la carte d'extension, 400 kHz. */
static void i2c1_init(void)
{
    GPIO_InitTypeDef g = {0};
    __HAL_RCC_I2C1_CLK_ENABLE();
    g.Pin = GPIO_PIN_8 | GPIO_PIN_9;
    g.Mode = GPIO_MODE_AF_OD;
    g.Pull = GPIO_PULLUP;
    g.Speed = GPIO_SPEED_FREQ_VERY_HIGH;
    g.Alternate = GPIO_AF4_I2C1;
    HAL_GPIO_Init(GPIOB, &g);
    hi2c1.Instance = I2C1;
    hi2c1.Init.ClockSpeed = 400000;
    hi2c1.Init.DutyCycle = I2C_DUTYCYCLE_2;
    hi2c1.Init.AddressingMode = I2C_ADDRESSINGMODE_7BIT;
    HAL_I2C_Init(&hi2c1);
}

/* USART2 sur PA2/PA3, relié au port COM virtuel du ST-LINK. */
static void usart2_init(void)
{
    GPIO_InitTypeDef g = {0};
    __HAL_RCC_USART2_CLK_ENABLE();
    g.Pin = GPIO_PIN_2 | GPIO_PIN_3;
    g.Mode = GPIO_MODE_AF_PP;
    g.Speed = GPIO_SPEED_FREQ_VERY_HIGH;
    g.Alternate = GPIO_AF7_USART2;
    HAL_GPIO_Init(GPIOA, &g);
    huart2.Instance = USART2;
    huart2.Init.BaudRate = 115200;
    huart2.Init.WordLength = UART_WORDLENGTH_8B;
    huart2.Init.StopBits = UART_STOPBITS_1;
    huart2.Init.Parity = UART_PARITY_NONE;
    huart2.Init.Mode = UART_MODE_TX_RX;
    huart2.Init.HwFlowCtl = UART_HWCONTROL_NONE;
    huart2.Init.OverSampling = UART_OVERSAMPLING_16;
    HAL_UART_Init(&huart2);
}

void SysTick_Handler(void)
{
    HAL_IncTick();
}
