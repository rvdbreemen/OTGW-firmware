"""TASK-3905: FreeRTOS functions that no interrupt uses run from flash instead of internal memory.

ESP-IDF has a setting for this, CONFIG_FREERTOS_PLACE_FUNCTIONS_INTO_FLASH, but our framework libraries are prebuilt without it. This
module makes the same change in our copy of sections.ld (scripts/ble_iram_ld.py, ADR-373): MOVED is the list of ESP-IDF 5.5.1,
components/freertos/linker.lf, for the settings of our framework. tests/test_freertos_flash_3905.py reads that file and compares.
Everything that is not in MOVED stays in internal memory: the functions for interrupts, the task switch, the critical sections.

The linker takes the first rule that fits, and the rule for internal memory comes first. So that rule is replaced by the exact list of
sections that stay, read from libfreertos.a itself, and one rule in flash takes the rest. scripts/check_freertos_flash.py proves the
result on every build.

Pure Python (no SCons). The framework package is never changed. A file that moved stops the build: read the ADR of TASK-3905 again,
compare MOVED with the linker.lf of that version, and only then put the new value here.
"""
import hashlib
import re
import struct
from pathlib import Path

from ble_iram_ld import LinkerScriptError
from iram_trim import ar_members

LIB = "libfreertos.a"
LIB_SHA256 = "1b444ea3f1f7a12525e49049eb9ef2db5c4f2077db2766c3b71aa51b3e6d95b0"
# These objects have their own rules in sections.ld and are in flash already.
FLASH_OBJECTS = ("app_startup", "freertos_compatibility", "idf_additions", "idf_additions_event_groups")
# Our framework has these two of tasks.c in flash already (CONFIG_FREERTOS_PLACE_SNAPSHOT_FUNS_INTO_FLASH).
FLASH_FUNCTIONS = ("uxTaskGetSnapshotAll", "xTaskGetNext")
FLASH_ANCHOR = "    *libfreertos.a:app_startup.*(.literal .literal.* .text .text.*)\n"
FLASH_RULE = "    *libfreertos.a:(.literal .literal.* .text .text.*)\n"
MOVED = {
    "event_groups": """
        xEventGroupCreateStatic xEventGroupCreate xEventGroupSync xEventGroupWaitBits xEventGroupClearBits xEventGroupSetBits
        vEventGroupDelete vEventGroupSetBitsCallback vEventGroupClearBitsCallback prvTestWaitCondition""",
    "list": """
        vListInitialise vListInitialiseItem vListInsert""",
    "queue": """
        xQueueGenericReset xQueueGenericCreateStatic xQueueGenericGetStaticBuffers xQueueGenericCreate prvInitialiseNewQueue
        prvInitialiseMutex xQueueCreateMutex xQueueCreateMutexStatic xQueueGetMutexHolder xQueueGiveMutexRecursive
        xQueueTakeMutexRecursive xQueueCreateCountingSemaphoreStatic xQueueCreateCountingSemaphore xQueueGenericSend
        xQueueReceive xQueueSemaphoreTake xQueuePeek uxQueueMessagesWaiting uxQueueSpacesAvailable vQueueDelete
        uxQueueGetQueueNumber vQueueSetQueueNumber ucQueueGetQueueType prvGetDisinheritPriorityAfterTimeout
        vQueueWaitForMessageRestricted xQueueCreateSet xQueueAddToSet xQueueRemoveFromSet xQueueSelectFromSet""",
    "stream_buffer": """
        xStreamBufferGenericCreate xStreamBufferGenericCreateStatic xStreamBufferGetStaticBuffers vStreamBufferDelete
        xStreamBufferReset xStreamBufferSetTriggerLevel xStreamBufferSpacesAvailable xStreamBufferBytesAvailable
        xStreamBufferSend xStreamBufferReceive xStreamBufferNextMessageLengthBytes xStreamBufferIsEmpty xStreamBufferIsFull
        prvWriteBytesToBuffer prvReadBytesFromBuffer prvInitialiseNewStreamBuffer uxStreamBufferGetStreamBufferNumber
        vStreamBufferSetStreamBufferNumber ucStreamBufferGetStreamBufferType""",
    "tasks": """
        xTaskCreateRestrictedStatic xTaskCreateRestricted prvInitialiseNewTask prvAddNewTaskToReadyList vTaskDelete
        xTaskDelayUntil vTaskDelay eTaskGetState uxTaskPriorityGet vTaskPrioritySet vTaskSuspend vTaskResume
        prvCreateIdleTasks vTaskStartScheduler vTaskEndScheduler vTaskSuspendAll xTaskResumeAll uxTaskGetNumberOfTasks
        pcTaskGetName prvSearchForNameWithinSingleList xTaskGetHandle xTaskGetStaticBuffers xTaskGetIdleTaskHandle
        xTaskCatchUpTicks xTaskAbortDelay vTaskPlaceOnEventList vTaskPlaceOnUnorderedEventList vTaskPlaceOnEventListRestricted
        vTaskRemoveFromUnorderedEventList vTaskSetTimeOutState vTaskInternalSetTimeOutState xTaskCheckForTimeOut
        vTaskMissedYield prvIdleTask vTaskSetThreadLocalStoragePointer pvTaskGetThreadLocalStoragePointer
        prvInitialiseTaskLists prvCheckTasksWaitingTermination prvTaskCheckFreeStackSpace uxTaskGetStackHighWaterMark2
        uxTaskGetStackHighWaterMark prvDeleteTCB xTaskGetCurrentTaskHandle xTaskPriorityInherit xTaskPriorityDisinherit
        vTaskPriorityDisinheritAfterTimeout prvWriteNameToBuffer vTaskList vTaskGetRunTimeStats uxTaskResetEventItemValue
        pvTaskIncrementMutexHeldCount ulTaskGenericNotifyTake xTaskGenericNotifyWait xTaskGenericNotify
        xTaskGenericNotifyStateClear ulTaskGenericNotifyValueClear ulTaskGetIdleRunTimeCounter ulTaskGetIdleRunTimePercent
        prvAddCurrentTaskToDelayedList uxTaskGetSystemState uxTaskGetTaskNumber vTaskSetTaskNumber vTaskGetInfo
        prvListTasksWithinSingleList""",
    "timers": """
        xTimerCreateTimerTask xTimerCreate xTimerCreateStatic prvInitialiseNewTimer xTimerGetTimerDaemonTaskHandle
        xTimerGetPeriod vTimerSetReloadMode xTimerGetReloadMode uxTimerGetReloadMode xTimerGetExpiryTime xTimerGetStaticBuffer
        pcTimerGetName prvReloadTimer prvProcessExpiredTimer prvTimerTask prvProcessTimerOrBlockTask prvGetNextExpireTime
        prvSampleTimeNow prvInsertTimerInActiveList prvProcessReceivedCommands prvSwitchTimerLists
        prvCheckForValidListAndQueue xTimerIsTimerActive pvTimerGetTimerID vTimerSetTimerID xTimerPendFunctionCall
        uxTimerGetTimerNumber vTimerSetTimerNumber""",
    "port": """
        xPortStartScheduler vPortEndScheduler vPortTaskWrapper uxInitialiseStackCPSA uxInitialiseStackTLS
        uxInitialiseStackFrame pxPortInitialiseStack xPortGetTickRateHz vPortTLSPointersDelCb vPortCleanUpCoprocArea
        vPortTCBPreDeleteHook""",
}
MOVED = {obj: frozenset(names.split()) for obj, names in MOVED.items()}


def base_name(name):
    """The function of a section or symbol: the compiler adds $constprop$0, $part$0 and so on to a copy of it."""
    return re.sub(r"^\.(?:text|literal)\.", "", name).split("$")[0]


def goes_to_flash(obj, section):
    """True when this code section of this object file of libfreertos.a belongs in flash."""
    return obj in FLASH_OBJECTS or base_name(section) in MOVED.get(obj, ()) or (obj == "tasks" and base_name(section) in FLASH_FUNCTIONS)


def code_sections(obj):
    """The names of the sections with code of one object file (ELF32, little endian), without the empty ones."""
    if obj[:6] != b"\x7fELF\x01\x01":
        raise LinkerScriptError(f"{LIB} holds something that is not an object file")
    shoff, = struct.unpack_from("<I", obj, 32)
    size, count, strings = struct.unpack_from("<HHH", obj, 46)
    heads = [struct.unpack_from("<10I", obj, shoff + i * size) for i in range(count)]
    names = heads[strings][4]
    out = []
    for h in heads:
        start = names + h[0]
        if h[2] & 4 and h[5]:
            out.append(obj[start:obj.index(b"\0", start)].decode("ascii"))
    return out


def stay_rules(archive):
    """The rules for internal memory: one per object file, with every section that stays."""
    out = []
    for member, obj in ar_members(archive):
        name = member.split(".")[0]
        # .iram1 sections have their own rule in sections.ld
        stay = [s for s in code_sections(obj) if re.match(r"\.(text|literal)(\.|$)", s) and not goes_to_flash(name, s)]
        if stay:
            out.append(f"    *{LIB}:{name}.*({' '.join(stay)})\n")
    return out


def patch(text, archive):
    """The text of our copy of sections.ld -> the same with the FreeRTOS rules changed. Every anchor must be there exactly once."""
    head, sep, rest = text.partition("  .iram0.text :\n")
    body, sep2, tail = rest.partition("  } > iram0_0_seg\n")
    lines = body.splitlines(keepends=True)
    old = [i for i, line in enumerate(lines) if LIB in line]
    if not sep or not sep2 or len(old) != 2 or old[1] != old[0] + 1:
        raise LinkerScriptError("sections.ld: the two FreeRTOS rules for internal memory are not where TASK-3905 expects them")
    if tail.count(FLASH_ANCHOR) != 1 or FLASH_RULE in text:
        raise LinkerScriptError("sections.ld: the FreeRTOS rules for flash are not where TASK-3905 expects them")
    lines[old[0]:old[1] + 1] = stay_rules(archive)
    return head + sep + "".join(lines) + sep2 + tail.replace(FLASH_ANCHOR, FLASH_ANCHOR + FLASH_RULE)


def patcher(libs_dir, memory_type):
    """patch() bound to the pinned library of the framework, for ble_iram_ld.generate()."""
    path = Path(libs_dir) / memory_type / LIB
    if not path.is_file():
        raise LinkerScriptError(f"{path} not found")
    data = path.read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != LIB_SHA256:
        raise LinkerScriptError(f"{LIB} has sha256 {got[:12]}, expected {LIB_SHA256[:12]}: read scripts/freertos_flash_ld.py first")
    return lambda text: patch(text, data)
