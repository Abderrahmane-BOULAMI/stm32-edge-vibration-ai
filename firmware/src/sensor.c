/* Acquisition LSM6DSO (X-NUCLEO-IKS01A3) en I²C : accéléromètre à 1 667 Hz, ±4 g, FIFO en mode continu. */
#include "sensor.h"

#include "lsm6dso_reg.h"

static I2C_HandleTypeDef *s_i2c;
static stmdev_ctx_t s_dev;

static int32_t i2c_write(void *h, uint8_t reg, const uint8_t *buf, uint16_t len)
{
    return HAL_I2C_Mem_Write((I2C_HandleTypeDef *)h, LSM6DSO_I2C_ADD_H, reg, I2C_MEMADD_SIZE_8BIT,
                             (uint8_t *)buf, len, 10) == HAL_OK ? 0 : -1;
}

static int32_t i2c_read(void *h, uint8_t reg, uint8_t *buf, uint16_t len)
{
    return HAL_I2C_Mem_Read((I2C_HandleTypeDef *)h, LSM6DSO_I2C_ADD_H, reg, I2C_MEMADD_SIZE_8BIT,
                            buf, len, 10) == HAL_OK ? 0 : -1;
}

int sensor_init(I2C_HandleTypeDef *i2c)
{
    uint8_t id = 0, rst = 1;
    s_i2c = i2c;
    s_dev.write_reg = i2c_write;
    s_dev.read_reg = i2c_read;
    s_dev.mdelay = HAL_Delay;
    s_dev.handle = s_i2c;

    HAL_Delay(20);                                   /* temps de démarrage du capteur */
    if (lsm6dso_device_id_get(&s_dev, &id) != 0 || id != LSM6DSO_ID) return -1;
    lsm6dso_reset_set(&s_dev, PROPERTY_ENABLE);
    do { lsm6dso_reset_get(&s_dev, &rst); } while (rst);

    lsm6dso_i3c_disable_set(&s_dev, LSM6DSO_I3C_DISABLE);
    lsm6dso_block_data_update_set(&s_dev, PROPERTY_ENABLE);
    lsm6dso_xl_full_scale_set(&s_dev, LSM6DSO_4g);   /* 0,122 mg/LSB */
    lsm6dso_fifo_watermark_set(&s_dev, 64);
    lsm6dso_fifo_xl_batch_set(&s_dev, LSM6DSO_XL_BATCHED_AT_1667Hz);
    lsm6dso_fifo_mode_set(&s_dev, LSM6DSO_STREAM_MODE);
    lsm6dso_xl_data_rate_set(&s_dev, LSM6DSO_XL_ODR_1667Hz);
    return 0;
}

int sensor_read_fifo(int16_t *dst, int max)
{
    uint16_t level = 0;
    int n = 0;
    if (lsm6dso_fifo_data_level_get(&s_dev, &level) != 0) return -1;
    while (level-- && n < max) {
        lsm6dso_fifo_tag_t tag;
        uint8_t raw[6];
        lsm6dso_fifo_sensor_tag_get(&s_dev, &tag);
        lsm6dso_fifo_out_raw_get(&s_dev, raw);
        if (tag == LSM6DSO_XL_NC_TAG) dst[n++] = (int16_t)((uint16_t)raw[5] << 8 | raw[4]);   /* axe Z */
    }
    return n;
}
