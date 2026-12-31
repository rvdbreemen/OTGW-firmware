/*
***************************************************************************
**  File     : OTHoldTraceHook.h
**
**  TASK-3920: the stamps of the hold trace (OTHoldTrace.h has the question and the arithmetic). A bench tool, compiled only
**  with -DOTGW_HOLD_TRACE (PLATFORMIO_BUILD_FLAGS=-DOTGW_HOLD_TRACE); without it this file is empty, every use of it is left
**  out, and the image is the normal one. With it, scripts/platformio_linker_script.py also puts the wrapper around the two IDF
**  functions that turn the flash cache off and on.
***************************************************************************
*/
#ifndef OT_HOLD_TRACE_HOOK_H
#define OT_HOLD_TRACE_HOOK_H

#if defined(OTGW_HOLD_TRACE)
#include <stddef.h>
#include "OTHoldTrace.h"

// What GET /api/v2/debug/othold answers: this head, then head.records times an OtHoldRecord. Little endian.
struct OtHoldHead {
  char     magic[8];                // "OTHOLD1"
  uint16_t headBytes, recordBytes;
  uint32_t windowMs;                // length of the window
  uint32_t frames;                  // frames sent in the window, the one that opened it not counted
  uint32_t lateFrames;              // a gap of more than 1150 ms
  uint32_t noTaskFrames;            // otHoldNoTaskInTime()
  uint32_t records, recordsLost;    // kept, and not kept because the store was full
  uint32_t ringLost;                // frames whose parts are not complete
  uint32_t uploads;                 // upload handlers that got the first piece of a file
  uint32_t pauseMs;                 // pause after each written piece (arm D)
  uint32_t flashId;                 // JEDEC id of the flash chip
  uint32_t freezeN[3], freezeMaxUs[3];   // per task that started it: OT_HOLD_BY_*
  uint64_t freezeSumUs[3];
  uint32_t shortN;                  // of them under 1 ms
  uint32_t loopReady, loopBlocked;  // state of the loop at the start of them. All freezes of the window, as freezeN; a record has those of its own hold
  uint32_t ipcRunUs[2];             // run time of ipc0 and ipc1, the tasks that hold the other core still: about the frozen time, a check on the clock
  uint32_t bookedMaxUs;             // most run time that async_tcp had to book before a sample of itself. 0 with uploads: the booking does not work
  OtHoldSum late, dueOver, left, need;   // us: due to sent / due after the first 1000 ms / freeze left at due / those two together
};

void otHoldHandlerOpen(uint8_t bit);
void otHoldHandlerClose();
bool otHoldCallOpen(uint8_t bit);   // false on another task than the loop: then there is nothing to close
void otHoldCallClose();
void otHoldUploadStart();
void otHoldPause();
void otHoldStep(uint8_t tag);                                    // loop task: a probe of the loop
void otHoldPass(uint32_t prevEndUs);                             // loop task: once per pass, before the sender
void otHoldAnswer(uint32_t answerUs);                            // loop task: the last frame had an answer
uint32_t otHoldSending();                                        // loop task: right before a send; answers the time
bool otHoldFrame(uint32_t prevEndUs, uint32_t startUs, bool haveStart);   // loop task: a frame went out; true when it opened a window
bool otHoldAsk(bool start, uint32_t pauseMs);                    // any task; the loop does it at the next frame. False: no memory
bool otHoldBusy();                                               // a window is open or asked for
size_t otHoldRead(uint8_t* buf, size_t maxLen, size_t index);    // the binary answer from byte index on; 0 at the end

struct OtHoldHandlerScope { explicit OtHoldHandlerScope(uint8_t bit) { otHoldHandlerOpen(bit); } ~OtHoldHandlerScope() { otHoldHandlerClose(); } };
struct OtHoldCallScope { bool open; explicit OtHoldCallScope(uint8_t bit) : open(otHoldCallOpen(bit)) {} ~OtHoldCallScope() { if (open) otHoldCallClose(); } };
#endif

#endif // OT_HOLD_TRACE_HOOK_H
