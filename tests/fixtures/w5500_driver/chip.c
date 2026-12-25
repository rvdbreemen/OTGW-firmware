// A simulated W5500 around the real driver source, for tests/test_w5500_rx_loop.py. It has 16 KB of receive memory and
// the registers that the driver uses. What the real chip reports after a read pointer that went too far is a model here,
// not a measurement: received size = write pointer minus the read pointer of the last RECV command, in 16 bits.
//
// Per case: 6 frames wait at the first wake-up, with one fault in them. After that 400 good frames come, one per wake-up.
// Output: case|result|good frames|wrong frames|how many of the 400 arrived
#include "host_stub.h"
#include <setjmp.h>

enum Fault { NONE, READ_ERROR, IN_CHIP, RESET_BETWEEN, BUS_ONES, NO_MEMORY };
enum { WAITING = 6, LATER = 400, FIRST_LEN = 100, LOOP_READS = 300000 };

esp_eth_mac_t *esp_eth_mac_new_w5500(const eth_w5500_config_t *, const eth_mac_config_t *);
void (*g_task)(void *);
void *g_arg;

static jmp_buf leave;
static uint8_t common[64], sock[64], mem[16384];
static uint16_t rd, rdDone, wr;             // read pointer, the same at the last RECV command, write pointer
static enum Fault fault;
static int faultFrame, faultHeader;
static int wake, headers, good, wrong, goodFirst, struck;
static long reads, sleptMs;

int64_t esp_timer_get_time(void) { static int64_t t; return t += 10; }
int gpio_get_level(int pin) { (void)pin; return (sock[2] & 4) ? 0 : 1; }
void vTaskDelay(uint32_t ms) { sleptMs += ms; }

static void put(uint16_t p, uint8_t v) { mem[p & 16383] = v; }

static void frameArrives(int len)
{
  if ((uint16_t)(wr - rdDone) + len + 2 > (int)sizeof(mem)) return;   // full: the chip drops it
  put(wr, (uint8_t)((len + 2) >> 8));
  put(wr + 1, (uint8_t)(len + 2));
  for (int i = 0; i < len; i++) put(wr + 2 + i, i < 14 ? 0xA5 : (i == 14 ? (uint8_t)len : 0));
  wr += len + 2;
  sock[2] |= 4;
}

static void chipReset(void)
{
  memset(common, 0, sizeof(common));
  memset(sock, 0, sizeof(sock));
  rd = rdDone = wr = 0;
}

void *hostMalloc(size_t n)
{
  if (fault == NO_MEMORY && wake == 1 && headers == faultFrame) return NULL;
  return malloc(n);
}

static esp_err_t chipRead(void *ctx, uint32_t cmd, uint32_t addr, void *data, uint32_t n)
{
  (void)ctx;
  uint8_t *b = data;
  const int block = (addr >> 3) & 31;
  if (++reads > LOOP_READS) longjmp(leave, 2);
  if (fault == BUS_ONES && struck) { memset(b, 0xFF, n); return ESP_OK; }
  memset(b, 0, n);
  if (block == 0) {
    common[0x39] = 4;
    common[0x2E] = 0xFF;
    memcpy(b, common + cmd, n);
  } else if (block == 1) {
    if (cmd == 0x26 && wake == 1 && good == faultFrame - 1 && !struck) {
      if (fault == RESET_BETWEEN) { struck = 1; chipReset(); }
      if (fault == BUS_ONES) { struck = 1; memset(b, 0xFF, n); return ESP_OK; }
    }
    const uint16_t waiting = (uint16_t)(wr - rdDone);
    for (uint32_t i = 0; i < n; i++) {
      const uint32_t a = cmd + i;
      b[i] = a == 0x26 ? waiting >> 8 : a == 0x27 ? waiting & 255 : a == 0x28 ? rd >> 8 : a == 0x29 ? rd & 255
           : a == 0x2A ? wr >> 8 : a == 0x2B ? wr & 255 : sock[a];
    }
  } else if (block == 3) {
    for (uint32_t i = 0; i < n; i++) b[i] = mem[(cmd + i) & 16383];
    if (n == 2 && ++headers == faultFrame && fault == READ_ERROR) {
      b[0] = (uint8_t)(faultHeader >> 8);
      b[1] = (uint8_t)faultHeader;
    }
  }
  return ESP_OK;
}

static esp_err_t chipWrite(void *ctx, uint32_t cmd, uint32_t addr, const void *data, uint32_t n)
{
  (void)ctx;
  const uint8_t *b = data;
  const int block = (addr >> 3) & 31;
  if (block == 0) {
    memcpy(common + cmd, b, n);
    common[0] &= 0x7F;                       // the reset bit clears itself
  } else if (block == 1) {
    for (uint32_t i = 0; i < n; i++) {
      const uint32_t a = cmd + i;
      if (a == 0x28) rd = (uint16_t)((rd & 0x00FF) | (b[i] << 8));
      else if (a == 0x29) rd = (uint16_t)((rd & 0xFF00) | b[i]);
      else if (a == 2) sock[2] &= (uint8_t)~b[i];
      else if (a == 1) { if (b[i] == 0x40) rdDone = rd; sock[1] = 0; }
      else sock[a] = b[i];
    }
  }
  return ESP_OK;
}

static void *spiInit(const void *cfg) { (void)cfg; return (void *)1; }
static esp_err_t spiDeinit(void *ctx) { (void)ctx; return ESP_OK; }
static esp_err_t onState(esp_eth_mediator_t *eth, int state, void *args) { (void)eth; (void)state; (void)args; return ESP_OK; }

static esp_err_t stackInput(esp_eth_mediator_t *eth, uint8_t *buf, uint32_t len)
{
  (void)eth;
  int ok = len >= 60 && len <= 1518;
  for (int i = 0; ok && i < 14; i++) ok = buf[i] == 0xA5;
  if (ok && buf[14] == (len & 255)) good++; else wrong++;
  free(buf);
  return ESP_OK;
}

// The receive task waits here for work, so every fresh start of its loop passes this point.
uint32_t ulTaskNotifyTake(int clear, uint32_t ticks)
{
  (void)clear; (void)ticks;
  reads = 0;
  sleptMs = 0;
  wake++;
  if (wake == 1) {
    uint16_t at = 0;
    for (int i = 0; i < WAITING; i++) {
      if (fault == IN_CHIP && i == faultFrame - 1) at = wr;
      frameArrives(FIRST_LEN + i);
    }
    if (fault == IN_CHIP) { put(at, (uint8_t)(faultHeader >> 8)); put(at + 1, (uint8_t)faultHeader); }
    return 1;
  }
  if (wake == 2) goodFirst = good;
  if (wake > LATER + 1) longjmp(leave, 1);
  frameArrives(FIRST_LEN + wake % 50);
  return 1;
}

static esp_eth_mediator_t mediator = { stackInput, onState };

static void run(const char *name, enum Fault f, int frame, int header)
{
  chipReset();
  memset(mem, 0, sizeof(mem));
  wake = headers = good = wrong = goodFirst = struck = 0;
  reads = 0;
  fault = NONE;                              // the setup of the driver runs without a fault
  eth_w5500_config_t cfg;
  memset(&cfg, 0, sizeof(cfg));
  cfg.int_gpio_num = 4;
  cfg.custom_spi_driver.init = spiInit;
  cfg.custom_spi_driver.deinit = spiDeinit;
  cfg.custom_spi_driver.read = chipRead;
  cfg.custom_spi_driver.write = chipWrite;
  const eth_mac_config_t macCfg = { 100, 4096, 15, 0 };
  esp_eth_mac_t *mac = esp_eth_mac_new_w5500(&cfg, &macCfg);
  if (!mac) { printf("%s|no driver|0|0|0\n", name); return; }
  mac->set_mediator(mac, &mediator);
  fault = f;
  faultFrame = frame;
  faultHeader = header;
  const int how = setjmp(leave);
  if (how == 0) g_task(g_arg);
  const int later = wake > 1 ? good - goodFirst : 0;
  const char *result = how == 2 ? (sleptMs > 1000 ? "loop that sleeps" : "loop") : later >= LATER - WAITING ? "receives" : "stuck";
  printf("%s|%s|%d|%d|%d\n", name, result, good, wrong, later);
}

int main(void)
{
  static const int HEADERS[] = { 0, 1, 10, 61, 900, 5000, 65535 };
  char name[80];
  run("no fault", NONE, 0, 0);
  for (int kind = 0; kind < 2; kind++)
    for (int frame = 1; frame <= 3; frame += 2)
      for (int i = 0; i < 7; i++) {
        snprintf(name, sizeof(name), "%s, frame %d, header %d", kind ? "in the chip" : "read error", frame, HEADERS[i]);
        run(name, kind ? IN_CHIP : READ_ERROR, frame, HEADERS[i]);
      }
  run("chip reset between frame 2 and 3", RESET_BETWEEN, 3, 0);
  run("only ones on the bus from frame 3", BUS_ONES, 3, 0);
  run("no memory for frame 3", NO_MEMORY, 3, 0);
  return 0;
}
