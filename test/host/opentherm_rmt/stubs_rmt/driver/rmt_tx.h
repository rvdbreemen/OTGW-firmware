// Host stub of driver/rmt_tx.h (IDF 5.5): only what the OpenTherm RMT TX path uses. On the include path ONLY for the flag-on build,
// so a build without OPENTHERM_TX_RMT proves the library references no RMT header.
#pragma once
#include "Arduino.h"

typedef int gpio_num_t;
typedef struct rmt_channel_t *rmt_channel_handle_t;
typedef struct rmt_encoder_t *rmt_encoder_handle_t;
typedef enum { RMT_CLK_SRC_DEFAULT = 0 } rmt_clock_source_t;
typedef struct { uint32_t duration0 : 15; uint32_t level0 : 1; uint32_t duration1 : 15; uint32_t level1 : 1; } rmt_symbol_word_t;
typedef struct { size_t num_symbols; } rmt_tx_done_event_data_t;
typedef bool (*rmt_tx_done_callback_t)(rmt_channel_handle_t, const rmt_tx_done_event_data_t *, void *);
typedef struct { rmt_tx_done_callback_t on_trans_done; } rmt_tx_event_callbacks_t;
typedef struct {
    gpio_num_t gpio_num; rmt_clock_source_t clk_src; uint32_t resolution_hz; size_t mem_block_symbols; size_t trans_queue_depth; int intr_priority;
    struct { uint32_t invert_out : 1; uint32_t with_dma : 1; uint32_t io_loop_back : 1; uint32_t io_od_mode : 1; uint32_t allow_pd : 1; uint32_t init_level : 1; } flags;
} rmt_tx_channel_config_t;
typedef struct { int loop_count; struct { uint32_t eot_level : 1; uint32_t queue_nonblocking : 1; } flags; } rmt_transmit_config_t;

esp_err_t rmt_new_tx_channel(const rmt_tx_channel_config_t *, rmt_channel_handle_t *);
esp_err_t rmt_tx_register_event_callbacks(rmt_channel_handle_t, const rmt_tx_event_callbacks_t *, void *);
esp_err_t rmt_enable(rmt_channel_handle_t);
esp_err_t rmt_disable(rmt_channel_handle_t);
esp_err_t rmt_transmit(rmt_channel_handle_t, rmt_encoder_handle_t, const void *, size_t, const rmt_transmit_config_t *);
esp_err_t rmt_del_channel(rmt_channel_handle_t);
