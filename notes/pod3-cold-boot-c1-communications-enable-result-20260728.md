# Pod 3 Cold-Boot C-1 Communications Enable Result — 2026-07-28

## Disposition

**PASS.** One separately authorized invocation of the unchanged, previously
reviewed C-1 helper enabled only the volatile Frozen communications pin.

Exact observed state chain:

```text
ff 7f ff 77
fd 7f ff 77
fd 7f fd 77
```

The run stopped after final readback. No UART was opened and no Ping,
firmware transition, service start, fan command, pump command, or other
actuator command followed.

## Preconditions

The immediately preceding cold-boot C-0 read established
`ff 7f ff 77`. Before C-1:

- the Pod was on active slot A with boot ID
  `f88f4d62-8431-4563-bb1e-44d830a4baf6`;
- Capybara and Frank remained masked;
- Wi-Fi power saving remained disabled for this boot;
- the owner reported approximately 6 W, green LEDs, no sound, and no leak;
  and
- C-1 source pins and 19 focused tests passed locally.

Execution used clean synchronized commit:

```text
c40b30433da5ba18a32c8eefae78acdd4fc66eba
```

Reviewed source pins:

```text
8b865f44f86908d0b90afd968e2f425d9f3d1013a4c303434fc4bd3719d60677
  scripts/enable_pod3_frozen_comm_once.py

6398aab4df3f0d48416ca56925b50c4bee170e1d6743d9f75c9fe4742b024e7e
  scripts/check_pod3_frozen_comm_enable.py

e23b5b20fbb1db38091235e002fc67c35ee64c8868ebee0e4117b43b729040ee
  tests/test_enable_pod3_frozen_comm_once.py
```

## Mechanical Result

The live helper and laptop checker both exited `0`.

```text
C1_STATUS=success
C1_ACCEPTANCE=pass
C1_PRE_STATE=ff7fff77
C1_LATCH_STATE=fd7fff77
C1_FINAL_STATE=fd7ffd77
C1_ONLY_P0_1_CHANGED=yes
C1_PORT1_UNCHANGED=yes
C1_RESET_SAFE=yes
C1_COMM_ENABLED=yes
C1_READ_TRANSACTIONS=6
C1_DATA_WRITE_TRANSACTIONS=2
C1_DATA_WRITE_TOTAL_BYTES=4
C1_REGISTER_DATA_WRITE_BYTES=2
C1_PORT1_REGISTER_DATA_WRITE_BYTES=0
C1_OWNER_CHECKS=11
C1_BINDING_CHECKS=11
C1_UNEXPECTED_OWNER_OBSERVED=no
C1_KERNEL_DRIVER_BOUND=no
C1_RESET_DIRECTION_CHANGED=no
C1_RESET_LATCH_FINAL=high
C1_COMM_FINAL=output-low-enabled
```

The raw 12-byte evidence was:

```text
ff 7f ff 77  fd 7f ff 77  fd 7f fd 77
```

Raw SHA-256:

```text
811f344612e82334498988cd90fcdf4f0022e0adb98dcd332b1fd8d916404c67
```

## Interpretation

The first fixed write changed only Output Port 0 from `0xff` to `0xfd`,
preparing the active-low P0_1 communications latch while both Frozen pins
remained inputs. The second fixed write changed only Configuration Port 0
from `0xff` to `0xfd`, making P0_1 output-low.

P0_0 remained input/high-impedance with its latch high throughout, so Frozen
reset was neither asserted nor pre-armed. Port 1 was untouched. The final
`fd 7f fd 77` state enables the communications path and remains volatile
across full Pod power loss.

Afterward the owner reported approximately 5 W, all LEDs green, no sounds,
and no leaks.

## Boundary And Next Gate

C-1 authorization is consumed. Bootloader Ping remains a separate
authorization and must be bracketed by read-only PCAL state. Firmware
transition remains behind the explicit operator fan hold; no pump action is
permitted before the separate operator pump hold.

