# Pod 3 B-0 First Attempt — Pre-Open Import Failure — 2026-07-27

## Disposition

**Safe pre-open failure. No UART was opened. The corrected source subsequently
passed independent delta review; a retry now requires fresh owner
authorization.**

The owner authorized one attended 60-second B-0 passive Frozen capture after
confirming:

- approximately 6 W wall power;
- no abnormal heat, odor, sound, pump/water movement, or LED cycling; and
- all external debug fixtures disconnected.

The repository was pushed first. Local and remote `main` both pointed at
`7f0cbcc`.

## Preflight

Immediately before the attempt:

```text
production source:
771ee5122bb9f20c00e80c9140a76d1a93e442f13f78a3daca2ba165cb29156a

host-only tests:
ca58bd5ce382f6ce782a03ac4f6f241ca3f2470dae60ff099f2406cea50b1223

tests: 11 passed
owner key: loaded in ssh-agent
strict saved host key: used
capture directory: mode 0700
capture files: mode 0600
```

These are the exact independently accepted `76975c7` hashes.

## Observed Failure

The single SSH invocation began at approximately
`2026-07-27T20:32:18Z` and exited `1` in under one second. The protected
metadata contains:

```text
Traceback (most recent call last):
  File "<stdin>", line 26, in <module>
ModuleNotFoundError: No module named 'dataclasses'
```

Artifact facts:

```text
ssh exit status: 1
raw size:        0 bytes
raw SHA256:      e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
metadata size:   125 bytes
metadata SHA256: 36ffa00c30f0b28a5d6434595d857898f14d16e42b5e554170f86ad01ea1d78d
```

The artifacts remain in a mode-0700 tmpfs directory under `/run/user/1000`
and are excluded from Git.

## Why The UART Was Not Opened

Python failed while executing the top-level import:

```python
from dataclasses import dataclass
```

This occurred before Python defined `CaptureResult`, any helper function, or
`main()`. The sole `os.open` call exists inside
`_open_and_capture_fixed_frozen()`, which was never defined or invoked.

Therefore this was not:

- a zero-byte B-0 observation;
- a platform-gate rejection after opening the port;
- a termios change;
- a UART descriptor open; or
- an MCU interaction.

It was solely an unavailable-module failure in the minimal Yocto Python
installation.

## Live Interpreter Inventory

A separate read-only, no-UART SSH check identified:

```text
Python 3.9.9
```

Every remaining production import succeeded:

```text
copy
errno
fcntl
glob
hashlib
json
os
select
signal
stat
sys
termios
time
typing
```

Only `dataclasses` was unavailable.

## Corrected Source

The correction:

- removes `from dataclasses import dataclass`;
- removes the `@dataclass(frozen=True)` decorator;
- replaces the five-field result record with a dependency-free class using
  `__slots__`; and
- adds a static test forbidding `dataclasses` from returning.

It does not change:

- target device or identity gates;
- root/Frank/machine mapping gates;
- descriptor flags;
- baud, duration, byte limit, or polling interval;
- termios configuration or restoration;
- ownership scans;
- signal/error/close behavior;
- stdout ordering;
- any forbidden-transmit invariant; or
- the no-argument interface.

Corrected hashes:

```text
d90b7e3ebb8306c0c74d53446faf014a4d281468e04c5867ca23f851b9d19a95  scripts/capture_pod3_frozen_passive.py
ec0df946e7b51913d92a97c4544a00a1d9164014db29eb916ce662b08096d855  tests/test_capture_pod3_frozen_passive.py
```

Host validation:

```text
Python 3.9 grammar parse: PASS
py_compile:               PASS
unit tests:               11/11 PASS
```

## Target Import-Only Probe

The corrected exact source was streamed to the live target with one deliberate
argument:

```text
sudo -n /usr/bin/python3 -B - --import-only-probe
```

The production interface rejects every argument before platform validation or
UART access. The observed result was:

```text
exit status: 64
stdout size: 0 bytes
stderr:
  B0_STATUS=failed
  B0_ERROR=production helper accepts no arguments
```

This establishes on the actual target that:

- all corrected imports succeed;
- the complete module is defined successfully;
- `main()` is reached;
- the argument gate runs first; and
- no platform validation, UART open, or termios operation occurs.

The probe stdout was empty and all three evidence files are mode 0600.

## Next Gate

Do not retry automatically. Required sequence:

1. commit the exact corrected source, test, and this sanitized result;
2. independently review the small dependency-removal/result-record delta and
   confirm that the reviewed capability boundary is unchanged—**complete,
   PASS**;
3. obtain fresh owner authorization for one fixed 60-second live attempt; and
4. rerun from a new protected directory rather than overwriting this evidence.

The accepted correction review is recorded in
`notes/claude-review-dd6cba1-b0-portability-disposition-20260727.md`.

No query, Sensor access, service change, Home Assistant action, or thermal
command is authorized.
