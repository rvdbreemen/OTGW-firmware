/*
***************************************************************************
**  Program  : heapMapDiag.h
**
**  TASK-3329: a read-only map of the internal heap, printed to telnet on request (key 'M'), to find what pins the largest free
**  block. Bench 2026-12-09: .63 sat for 30 hours with the largest free block at 7664-7668 B and 26 KB free, so /api/v2/device/info
**  answered 503 "low heap" (floor 8192 B); .76 shows the same 7668 under load. Free heap, largest block and the histogram cannot say
**  which allocation sits next to that block. This map gives the free blocks an address and the used block before and after each.
**  The build has no heap tracing (CONFIG_HEAP_TRACING_OFF), so a block has an address and a size, no owner.
**
**  Everything in this file but one type name exists only when _VERSION_PRERELEASE is defined; a stable build compiles to nothing
**  (host test tests/test_heap_map_diag.py). Pure helpers only: the collector the heap_caps_walk callback feeds, and the line
**  formatters. The firmware side is heapMapTick() / heapMapRequestDump() in helperStuff.ino and the telnet key 'M' in handleDebug.ino.
**
**  heap_caps_walk() walks each heap region inside a critical section, so the collector never allocates and never prints; it only writes
**  into one HeapMap (about 0.9 KB). Interrupts wait that long: the key can cost an OpenTherm frame, so not during a timing measurement.
**  The lines are printed after the walk has returned.
**  TASK-3329 port (2026-12-21): the HeapMap is not static. heapMapDump() asks for it on the key press (PSRAM when present, internal
**  otherwise), walks, prints and frees it, so a release image and an idle prerelease pay 0 B of RAM (scripts/check_static_ram.py).
**  An internal buffer shows up in its own walk as a used block: the first line names its address and where it came from. When the
**  allocation fails the dump says so and does not walk.
***************************************************************************
*/
#pragma once

struct HeapMap;   // in every build: the Arduino build writes the prototype of heapMapWalkInternal() (helperStuff.ino) outside the #if

#if defined(_VERSION_PRERELEASE)

#include <stdint.h>
#include <stdio.h>
#include <stddef.h>

static const uint8_t HEAPMAP_TOP     = 16;   // free blocks kept, largest first
static const uint8_t HEAPMAP_REGIONS = 8;    // heap regions kept; more are counted in droppedRegions

struct HeapMapFree {
  uint32_t addr;       // data pointer of the free block
  uint32_t size;       // bytes
  uint32_t prevAddr;   // the used block before it in the same region (0 / prevSet false at the start of a region)
  uint32_t prevSize;
  uint32_t nextAddr;   // the used block after it in the same region (nextSet false at the end of a region)
  uint32_t nextSize;
  uint8_t  region;     // index into HeapMap::reg
  bool     prevSet;
  bool     nextSet;
};

struct HeapMapRegion {
  uint32_t start, end;                    // heap region bounds as the walker reports them
  uint32_t freeBytes, freeBlocks;
  uint32_t usedBytes, usedBlocks;
  uint32_t largestFree;
};

struct HeapMap {
  HeapMapFree   top[HEAPMAP_TOP];
  HeapMapRegion reg[HEAPMAP_REGIONS];
  uint32_t blocks;                        // every block the walker delivered
  uint8_t  nTop;
  uint8_t  nReg;
  uint8_t  droppedRegions;
  // walk cursor
  int16_t  curReg;                        // index of the region being walked, -1 none, -2 a region that did not fit
  uint32_t curStart;
  bool     havePrev;                      // the block before the current one is a used block of this region
  uint32_t prevAddr, prevSize;
  bool     pending;                       // the last block was free and kept: the next used block is its neighbour
  uint32_t pendingAddr;
};

static inline void heapMapReset(HeapMap& m) {
  m.blocks = 0; m.nTop = 0; m.nReg = 0; m.droppedRegions = 0;
  m.curReg = -1; m.curStart = 0; m.havePrev = false; m.prevAddr = 0; m.prevSize = 0; m.pending = false; m.pendingAddr = 0;
  for (uint8_t i = 0; i < HEAPMAP_TOP; i++) m.top[i] = HeapMapFree{};
  for (uint8_t i = 0; i < HEAPMAP_REGIONS; i++) m.reg[i] = HeapMapRegion{};
}

// One block from the walker, in the order the walker delivers them (region by region, ascending address).
static inline void heapMapBlock(HeapMap& m, uint32_t regStart, uint32_t regEnd, uint32_t addr, uint32_t size, bool used) {
  m.blocks++;
  if (m.curReg == -1 || regStart != m.curStart) {   // the first block of a region
    m.curStart = regStart;
    m.havePrev = false; m.pending = false;
    if (m.nReg < HEAPMAP_REGIONS) {
      m.curReg = (int16_t)m.nReg;
      m.reg[m.nReg].start = regStart; m.reg[m.nReg].end = regEnd;
      m.nReg++;
    } else {
      m.curReg = -2; m.droppedRegions++;
    }
  }
  // the block after a kept free block names its next neighbour
  if (m.pending) {
    m.pending = false;
    if (used) {
      for (uint8_t i = 0; i < m.nTop; i++) {
        if (m.top[i].addr == m.pendingAddr) { m.top[i].nextAddr = addr; m.top[i].nextSize = size; m.top[i].nextSet = true; break; }
      }
    }
  }
  if (m.curReg >= 0) {
    HeapMapRegion& r = m.reg[m.curReg];
    if (used) { r.usedBytes += size; r.usedBlocks++; }
    else { r.freeBytes += size; r.freeBlocks++; if (size > r.largestFree) r.largestFree = size; }
  }
  if (used) {
    m.havePrev = true; m.prevAddr = addr; m.prevSize = size;
    return;
  }
  // a free block: keep it when it is among the HEAPMAP_TOP largest
  if (m.curReg >= 0 && (m.nTop < HEAPMAP_TOP || size > m.top[HEAPMAP_TOP - 1].size)) {
    uint8_t at = m.nTop < HEAPMAP_TOP ? m.nTop : (uint8_t)(HEAPMAP_TOP - 1);
    while (at > 0 && m.top[at - 1].size < size) { m.top[at] = m.top[at - 1]; at--; }
    HeapMapFree& f = m.top[at];
    f = HeapMapFree{};
    f.addr = addr; f.size = size; f.region = (uint8_t)m.curReg;
    if (m.havePrev) { f.prevAddr = m.prevAddr; f.prevSize = m.prevSize; f.prevSet = true; }
    if (m.nTop < HEAPMAP_TOP) m.nTop++;
    m.pending = true; m.pendingAddr = addr;
  }
  m.havePrev = false;   // two free blocks are never adjacent; the block before the next free block is not this one
}

// Line 1: totals over every region held.
static inline int heapMapHeader(char* buf, size_t n, const HeapMap& m) {
  uint32_t freeB = 0, largest = 0;
  for (uint8_t i = 0; i < m.nReg; i++) { freeB += m.reg[i].freeBytes; if (m.reg[i].largestFree > largest) largest = m.reg[i].largestFree; }
  return snprintf_P(buf, n, PSTR("heapmap: regions %u (+%u not shown) blocks %lu free %lu largest %lu"), (unsigned)m.nReg,
                    (unsigned)m.droppedRegions, (unsigned long)m.blocks, (unsigned long)freeB, (unsigned long)largest);
}

static inline int heapMapRegionLine(char* buf, size_t n, const HeapMap& m, uint8_t i) {
  const HeapMapRegion& r = m.reg[i];
  return snprintf_P(buf, n, PSTR("heapmap region %u 0x%08lx-0x%08lx free %lu in %lu blocks, used %lu in %lu blocks, largest free %lu"),
                    (unsigned)i, (unsigned long)r.start, (unsigned long)r.end, (unsigned long)r.freeBytes, (unsigned long)r.freeBlocks,
                    (unsigned long)r.usedBytes, (unsigned long)r.usedBlocks, (unsigned long)r.largestFree);
}

static inline int heapMapFreeLine(char* buf, size_t n, const HeapMap& m, uint8_t i) {
  const HeapMapFree& f = m.top[i];
  char pv[40], nx[40];
  if (f.prevSet) snprintf_P(pv, sizeof pv, PSTR("0x%08lx %lu B"), (unsigned long)f.prevAddr, (unsigned long)f.prevSize); else snprintf_P(pv, sizeof pv, PSTR("none"));
  if (f.nextSet) snprintf_P(nx, sizeof nx, PSTR("0x%08lx %lu B"), (unsigned long)f.nextAddr, (unsigned long)f.nextSize); else snprintf_P(nx, sizeof nx, PSTR("none"));
  return snprintf_P(buf, n, PSTR("heapmap free #%u 0x%08lx %lu B region %u, used before: %s, used after: %s"), (unsigned)i, (unsigned long)f.addr,
                    (unsigned long)f.size, (unsigned)f.region, pv, nx);
}

// One dump, allocation on request (TASK-3329 port): allocate the map, walk, print every line, free the map. The four steps are
// injected so the host test can count the allocate/free pairing and play a failed allocation; the firmware passes heap_caps_malloc,
// heap_caps_free, heap_caps_walk and the telnet print (helperStuff.ino). Returns true when the walk ran.
typedef void* (*HeapMapAllocFn)(size_t bytes, const char** where);
typedef void  (*HeapMapFreeFn)(void* p);
typedef void  (*HeapMapWalkFn)(HeapMap& m);
typedef void  (*HeapMapEmitFn)(const char* line);
static inline bool heapMapDump(HeapMapAllocFn alloc, HeapMapFreeFn release, HeapMapWalkFn walk, HeapMapEmitFn emit) {
  char line[200];
  const char* where = "none";
  HeapMap* m = (HeapMap*)alloc(sizeof(HeapMap), &where);
  if (m == nullptr) {
    snprintf_P(line, sizeof line, PSTR("heapmap: allocation of %u B failed (%s), no walk"), (unsigned)sizeof(HeapMap), where);
    emit(line);
    return false;
  }
  snprintf_P(line, sizeof line, PSTR("heapmap: map buffer %u B at 0x%08lx in %s (internal: it is a used block in this walk)"),
             (unsigned)sizeof(HeapMap), (unsigned long)(uintptr_t)m, where);
  emit(line);
  heapMapReset(*m);
  walk(*m);
  heapMapHeader(line, sizeof line, *m);                                              emit(line);
  for (uint8_t i = 0; i < m->nReg; i++) { heapMapRegionLine(line, sizeof line, *m, i); emit(line); }
  for (uint8_t i = 0; i < m->nTop; i++) { heapMapFreeLine(line, sizeof line, *m, i);   emit(line); }
  release(m);
  return true;
}

void heapMapRequestDump();   // helperStuff.ino: the loop task walks the internal heap and prints the map at its next tick (telnet key 'M')

#endif  // _VERSION_PRERELEASE
