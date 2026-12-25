"""TASK-3848: the include line that gives a cut-out piece of firmware its RTC records (src/OTGW-firmware/RtcRecords.h).

Before TASK-3848 each source file declared its own record. A piece of that older code brings its own types, so it gets no include.
The caller defines RTC_NOINIT_ATTR (empty) before this line."""
from pathlib import Path

HEADER = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "RtcRecords.h"


def include_for(piece):
    return "" if "static RTC_NOINIT_ATTR" in piece else '#include "%s"\n' % HEADER.as_posix()
