/*
***************************************************************************
**  Program  : StatisticsShare.h
**  TASK-3835 (ADR-401): what the gateway remembers about its registration. The web page sends the registration; the gateway only
**  keeps three things in NVS, namespace "statistics": "share" (1 on, 0 off, absent = the user never answered), "answer" (see
**  below) and "reported" (the release that was registered last). NVS and not settings.ini, so "off" survives a filesystem flash
**  and a restored settings.ini.
**
**  TASK-3955 (ADR-431): "answer" says which question "share" answers: QUESTION * 2 + share. Only when it fits, the answer counts;
**  otherwise the user never answered. So an answer from before 2.0.2 (no "answer"), yes or no, is asked again, and so is one that
**  2.0.1 changed after a downgrade (it writes only "share"). "share" is written first: 2.0.1 then follows the last answer.
**
**  Requests come from the REST task; the loop task does every write. The state in RAM changes only after the write succeeded, so
**  the settings answer never shows "on" while that is not stored.
**  SHARE_UNREAD = not read yet, or NVS cannot be read: the settings answer then leaves the keys out, so the page asks nothing and
**  sends nothing, and an owner who said no to this question is not asked again.
**
**  tests/test_statistics_share_3835.py compiles this header as it is.
***************************************************************************
*/
#pragma once

#include <atomic>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include "nvs.h"

namespace statshare {

enum : uint8_t { SHARE_OFF = 0, SHARE_ON = 1, SHARE_NEVER = 2, SHARE_UNREAD = 3 };
enum : uint8_t { REPORTED_NONE = 0, REPORTED_OLDER = 1, REPORTED_THIS = 2 };
static const size_t RELEASE_SIZE = 32;
static const uint8_t QUESTION = 1;                        // 1 = the question of 2.0.2. One higher asks every gateway again (at most 127)
inline uint8_t answerMark(uint8_t on) { return (uint8_t)(QUESTION * 2 + on); }

inline std::atomic<uint8_t> share{SHARE_UNREAD};
inline std::atomic<uint8_t> reported{REPORTED_NONE};
inline char older[RELEASE_SIZE] = "";                     // the stored release when it is not this one; written only by setup()
inline std::atomic<int8_t> askShare{-1};                  // REST task to loop task: -1 = nothing asked, 0 = off, 1 = on
inline std::atomic<bool> askReported{false};

// Every change names the screen it comes from. A posted copy of the settings answer has no source and so changes nothing.
inline bool sourceOk(const char *s) { return !strcmp_P(s, PSTR("wizard")) || !strcmp_P(s, PSTR("card")) || !strcmp_P(s, PSTR("settings")); }

// "2.0.0-beta.876+1a2b3c4" -> "2.0.0-beta.876". False when nothing is left or it does not fit.
inline bool release(const char *version, char (&out)[RELEASE_SIZE]) {
  const size_t n = strcspn(version, "+");
  if (n == 0 || n >= RELEASE_SIZE) return false;
  memcpy(out, version, n);
  out[n] = 0;
  return true;
}

inline bool sameRelease(const char *posted, const char *running) {
  char a[RELEASE_SIZE], b[RELEASE_SIZE];
  return release(posted, a) && release(running, b) && !strcmp(a, b);
}

// From setup(). Read only: a gateway that was never asked gets no entry in NVS.
inline esp_err_t setup(const char *running) {
  uint8_t s = SHARE_NEVER, r = REPORTED_NONE;
  nvs_handle_t nvs;
  esp_err_t err = nvs_open("statistics", NVS_READONLY, &nvs);
  if (err == ESP_OK) {
    err = nvs_get_u8(nvs, "share", &s);
    if (err == ESP_ERR_NVS_NOT_FOUND) { s = SHARE_NEVER; err = ESP_OK; }
    else if (err == ESP_OK) {
      if (s != SHARE_ON) s = SHARE_OFF;                   // any other stored value sends nothing
      uint8_t mark = 0;
      err = nvs_get_u8(nvs, "answer", &mark);
      if (err == ESP_ERR_NVS_NOT_FOUND) err = ESP_OK;     // any other error: SHARE_UNREAD below
      if (mark != answerMark(s)) s = SHARE_NEVER;
    }
    if (err == ESP_OK) {
      size_t len = sizeof(older);
      err = nvs_get_str(nvs, "reported", older, &len);
      if (err == ESP_OK) r = sameRelease(older, running) ? REPORTED_THIS : REPORTED_OLDER;
      else if (err == ESP_ERR_NVS_NOT_FOUND) err = ESP_OK;
    }
    nvs_close(nvs);
  } else if (err == ESP_ERR_NVS_NOT_FOUND) err = ESP_OK;  // the namespace does not exist: never asked
  reported.store(r);
  share.store(err == ESP_OK ? s : (uint8_t)SHARE_UNREAD);
  return err;
}

inline void requestShare(bool on) { askShare.store(on ? 1 : 0); }   // two quick requests: the last one wins
inline void requestReported() { askReported.store(true); }          // always this release: the caller checked it

inline esp_err_t storeShare(uint8_t on) {
  nvs_handle_t nvs;
  esp_err_t err = nvs_open("statistics", NVS_READWRITE, &nvs);
  if (err != ESP_OK) return err;
  err = nvs_set_u8(nvs, "share", on);
  if (err == ESP_OK) err = nvs_set_u8(nvs, "answer", answerMark(on));   // last: a power cut between the two asks again
  if (err == ESP_OK) err = nvs_commit(nvs);
  nvs_close(nvs);
  return err;
}

// nullptr removes the entry.
inline esp_err_t storeReported(const char *rel) {
  nvs_handle_t nvs;
  esp_err_t err = nvs_open("statistics", NVS_READWRITE, &nvs);
  if (err != ESP_OK) return err;
  err = rel ? nvs_set_str(nvs, "reported", rel) : nvs_erase_key(nvs, "reported");
  if (!rel && err == ESP_ERR_NVS_NOT_FOUND) err = ESP_OK;
  if (err == ESP_OK) err = nvs_commit(nvs);
  nvs_close(nvs);
  return err;
}

// From loop(). ESP_OK also when there was nothing to do. After a failed read at boot nothing is written: the old answer is unknown.
inline esp_err_t loop(const char *running) {
  const int8_t on = askShare.exchange(-1);
  const bool rep = askReported.exchange(false);
  if (share.load() == SHARE_UNREAD) return ESP_OK;
  esp_err_t err = ESP_OK;
  if (on >= 0 && share.load() != (uint8_t)on) {
    err = storeShare((uint8_t)on);
    if (err == ESP_OK) share.store((uint8_t)on);
  }
  char rel[RELEASE_SIZE];
  if (rep && reported.load() != REPORTED_THIS && release(running, rel)) {
    const esp_err_t e = storeReported(rel);
    if (e == ESP_OK) reported.store(REPORTED_THIS);
    else err = e;
  }
  return err;
}

// Loop task, after a new telemetry ID was made: the new ID is not registered yet.
inline esp_err_t forgetReported() {
  askReported.store(false);
  const esp_err_t err = storeReported(nullptr);
  if (err == ESP_OK) reported.store(REPORTED_NONE);
  return err;
}

// One consistent copy for a settings answer.
struct Live {
  uint8_t share = statshare::share.load();
  char reported[RELEASE_SIZE] = "";
  explicit Live(const char *running) {
    const uint8_t r = statshare::reported.load();
    if (r == REPORTED_THIS) release(running, reported);
    else if (r == REPORTED_OLDER) memcpy(reported, older, sizeof(reported));
  }
};

}  // namespace statshare
