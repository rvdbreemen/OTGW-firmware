#pragma once
// Host stand-ins for the parts of ESP-IDF and FreeRTOS that the W5500 driver uses (tests/test_w5500_rx_loop.py).
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <inttypes.h>
#ifdef _MSC_VER
#define __builtin_bswap16 _byteswap_ushort
#define __attribute__(x)
#define inline __inline
#endif
#ifndef __containerof
#define __containerof(p,t,m) ((t*)((char*)(p)-offsetof(t,m)))
#endif
#define IRAM_ATTR
typedef int esp_err_t; typedef int BaseType_t; typedef void* TaskHandle_t; typedef void* SemaphoreHandle_t; typedef void* esp_timer_handle_t; typedef void* spi_device_handle_t;
#define ESP_OK 0
#define ESP_FAIL -1
#define ESP_ERR_NO_MEM 0x101
#define ESP_ERR_INVALID_ARG 0x102
#define ESP_ERR_INVALID_STATE 0x103
#define ESP_ERR_INVALID_SIZE 0x104
#define ESP_ERR_NOT_SUPPORTED 0x106
#define ESP_ERR_TIMEOUT 0x107
#define ESP_ERR_INVALID_VERSION 0x10A
#define ESP_LOGE(...) ((void)0)
#define ESP_LOGW(...) ((void)0)
#define ESP_LOGD(...) ((void)0)
#define ESP_GOTO_ON_ERROR(x,l,...) do{ esp_err_t e_=(x); if(e_!=ESP_OK){ ret=e_; goto l; } }while(0)
#define ESP_GOTO_ON_FALSE(a,e,l,...) do{ if(!(a)){ ret=(e); goto l; } }while(0)
#define ESP_RETURN_ON_ERROR(x,...) do{ esp_err_t e_=(x); if(e_!=ESP_OK) return e_; }while(0)
#define ESP_IDF_VERSION_VAL(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define ESP_IDF_VERSION ESP_IDF_VERSION_VAL(5,5,1)
#define pdTRUE 1
#define pdFALSE 0
#define pdPASS 1
#define pdMS_TO_TICKS(x) (x)
#define portMAX_DELAY 0xffffffffu
#define portYIELD_FROM_ISR() ((void)0)
#define tskNO_AFFINITY -1
#define ETH_ADDR_LEN 6
#define ETH_MAX_PACKET_SIZE 1522
#define ETH_MIN_PACKET_SIZE 64
#define ETH_CRC_LEN 4
#define ETH_HEADER_LEN 14
#define MALLOC_CAP_DMA 0
#define ETH_MAC_FLAG_PIN_TO_CORE 2
#define PIN_FUNC_GPIO 1
#define GPIO_INTR_NEGEDGE 1
#define SPI_TRANS_USE_RXDATA 4
typedef enum {ETH_STATE_LLINIT,ETH_STATE_DEINIT} esp_eth_state_t; typedef enum{ETH_LINK_UP,ETH_LINK_DOWN} eth_link_t; typedef enum{ETH_SPEED_10M,ETH_SPEED_100M} eth_speed_t; typedef enum{ETH_DUPLEX_HALF,ETH_DUPLEX_FULL} eth_duplex_t;
typedef struct esp_eth_mediator_s esp_eth_mediator_t;
struct esp_eth_mediator_s{ esp_err_t(*stack_input)(esp_eth_mediator_t*,uint8_t*,uint32_t); esp_err_t(*on_state_changed)(esp_eth_mediator_t*,int,void*); };
typedef struct esp_eth_mac_s esp_eth_mac_t;
struct esp_eth_mac_s{ esp_err_t(*set_mediator)(esp_eth_mac_t*,esp_eth_mediator_t*); esp_err_t(*init)(esp_eth_mac_t*); esp_err_t(*deinit)(esp_eth_mac_t*); esp_err_t(*start)(esp_eth_mac_t*); esp_err_t(*stop)(esp_eth_mac_t*); esp_err_t(*transmit)(esp_eth_mac_t*,uint8_t*,uint32_t); esp_err_t(*receive)(esp_eth_mac_t*,uint8_t*,uint32_t*);
 esp_err_t(*read_phy_reg)(esp_eth_mac_t*,uint32_t,uint32_t,uint32_t*); esp_err_t(*write_phy_reg)(esp_eth_mac_t*,uint32_t,uint32_t,uint32_t); esp_err_t(*set_addr)(esp_eth_mac_t*,uint8_t*); esp_err_t(*get_addr)(esp_eth_mac_t*,uint8_t*); esp_err_t(*add_mac_filter)(esp_eth_mac_t*,uint8_t*); esp_err_t(*rm_mac_filter)(esp_eth_mac_t*,uint8_t*); esp_err_t(*set_speed)(esp_eth_mac_t*,eth_speed_t); esp_err_t(*set_duplex)(esp_eth_mac_t*,eth_duplex_t); esp_err_t(*set_link)(esp_eth_mac_t*,eth_link_t); esp_err_t(*set_promiscuous)(esp_eth_mac_t*,bool); esp_err_t(*set_all_multicast)(esp_eth_mac_t*,bool); esp_err_t(*enable_flow_ctrl)(esp_eth_mac_t*,bool); esp_err_t(*set_peer_pause_ability)(esp_eth_mac_t*,uint32_t); esp_err_t(*del)(esp_eth_mac_t*); };
typedef struct{uint32_t sw_reset_timeout_ms,rx_task_stack_size,rx_task_prio,flags;} eth_mac_config_t;
typedef struct{int command_bits,address_bits;} spi_device_interface_config_t;
typedef struct{void*config; void*(*init)(const void*); esp_err_t(*deinit)(void*); esp_err_t(*read)(void*,uint32_t,uint32_t,void*,uint32_t); esp_err_t(*write)(void*,uint32_t,uint32_t,const void*,uint32_t);} eth_spi_custom_driver_config_t;
typedef struct{int int_gpio_num; uint32_t poll_period_ms; int spi_host_id; spi_device_interface_config_t*spi_devcfg; eth_spi_custom_driver_config_t custom_spi_driver;} eth_w5500_config_t;
typedef struct{uint32_t flags; uint32_t cmd,addr,length; const void*tx_buffer; void*rx_buffer; uint8_t rx_data[4];} spi_transaction_t;
typedef struct{void(*callback)(void*); const char*name; void*arg; bool skip_unhandled_events;} esp_timer_create_args_t;
uint32_t ulTaskNotifyTake(int,uint32_t); int gpio_get_level(int);
#define N0(...) 0
#define spi_bus_add_device N0
#define spi_bus_remove_device N0
#define spi_device_polling_transmit N0
#define xSemaphoreCreateMutex() ((void*)1)
#define vSemaphoreDelete(x) ((void)0)
#define xSemaphoreTake(a,b) 1
#define xSemaphoreGive(a) 1
void vTaskDelay(uint32_t ms);
#define vTaskDelete(x) ((void)0)
#define vTaskNotifyGiveFromISR(a,b) ((void)0)
#define xTaskNotifyGive(x) ((void)0)
#define gpio_func_sel N0
#define gpio_input_enable N0
#define gpio_pullup_en N0
#define gpio_set_intr_type N0
#define gpio_intr_enable N0
#define gpio_isr_handler_add N0
#define gpio_isr_handler_remove N0
#define gpio_reset_pin N0
#define esp_timer_create N0
#define esp_timer_delete N0
#define esp_timer_stop N0
#define esp_timer_start_periodic N0
#define esp_timer_is_active N0
int64_t esp_timer_get_time(void);
#define esp_cpu_get_core_id() 0
#define heap_caps_malloc(n,c) malloc(n)
#define heap_caps_free free
static int xTaskCreatePinnedToCore(void(*f)(void*),const char*n,uint32_t s,void*a,uint32_t p,TaskHandle_t*h,int c){ extern void(*g_task)(void*); extern void*g_arg; g_task=f; g_arg=a; *h=(void*)1; return 1; }
