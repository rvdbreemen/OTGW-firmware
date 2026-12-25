// nothrowNew.cpp -- our own new (std::nothrow) (ADR-393, TASK-3235)
// Part of OTGW-firmware, GNU GPLv3
//
// The version in libstdc++ calls the normal new and catches its std::bad_alloc. Making that error needs memory too (about 100 B), and
// without it the firmware restarts. These two only ask malloc, so they really return null. The normal new also uses malloc, and every
// delete uses free, so the memory comes from and goes back to the same place.
//
// The normal new stays as it is: code that catches std::bad_alloc needs it.
// scripts/check_nothrow_new.py stops the build when the linker takes the version of libstdc++ after all.
#include <cstddef>
#include <cstdlib>
#include <new>

void *operator new(std::size_t n, const std::nothrow_t &) noexcept { return std::malloc(n ? n : 1); }
void *operator new[](std::size_t n, const std::nothrow_t &) noexcept { return std::malloc(n ? n : 1); }
