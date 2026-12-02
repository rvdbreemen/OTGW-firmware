# TASK-3142: print the IPC / flash-stall state from an ESP32-S3 core dump.
#
# Use on the NEXT task-watchdog dump whose backtrace ends in spi_flash_disable_interrupts_caches_and_other_cpu()
# (cache_utils.c, the busy loop on s_flash_op_can_start). The first dump (2026-11-25) showed s_flash_op_can_start=false,
# s_flash_op_complete=false and ipc0/ipc1 idle in ulTaskNotifyTake, but not whether the request ever reached ipc0.
# These variables decide that (IDF components/esp_system/esp_ipc.c:48-50 and :188-190, our copy esp_ipc_stack.c):
#
#   s_no_block_func[0] != 0 and ready[0] == 1 : the request was written and ipc0 did not run it (lost wake-up)
#   s_no_block_func[0] == 0 and ready[0] == 0 : ipc0 ran and cleared it, or esp_ipc_call_nonblocking never got that far
#
# Run (core from GET /api/v2/device/coredump, ELF = the exact build the unit ran, same githash):
#   xtensa-esp32s3-elf-gdb -batch -x scripts/gdb_ipc_state.gdb -ex "core-file <core.elf>" <firmware.elf>
#
# Checked against a real build ELF (2.0.0-beta.294+bcf067a): the symbols below exist in the debug info, but with LTO
# gdb may print "<optimized out>" for a static. The `info variables` lines list the non-debugging address
# (e.g. s_ipc_task_handle$lto_priv); read such a variable with `x/2wx <address>`.

printf "---- symbols (address or <optimized out>) ----\n"
info variables s_no_block
info variables s_ipc_task
info variables s_flash_op
printf "---- IPC / flash stall state ----\n"
printf "s_flash_op_can_start = %d\n", s_flash_op_can_start
printf "s_flash_op_complete  = %d\n", s_flash_op_complete
print s_no_block_func
print s_no_block_func_and_arg_are_ready
print s_no_block_func_arg
print s_func
print s_ipc_task_handle
printf "---- threads ----\n"
info threads
