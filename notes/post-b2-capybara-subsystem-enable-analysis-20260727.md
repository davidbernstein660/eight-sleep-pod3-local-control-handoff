# Post-B-2 Capybara Subsystem-Enable Analysis — 2026-07-27

## Disposition

**OFFLINE/READ-ONLY CAUSE RESOLUTION COMPLETE.**

The B-0/B-1/B-2 silence is now best explained by a missing out-of-band
subsystem reset/enable sequence normally owned by Capybara. The direct
evidence identifies a PCAL6416A I²C expander rather than a UART
modem-control line or a Frank wrapper.

**2026-07-28 correction:** the cause finding remains accepted, but the
OpenSleep register sequence below must not be replayed. Exact decompilation
of this Pod's embedded vendor assemblies now supplies the pin map and safe
output-before-direction ordering. The next live stage is a fixed read of
Output and Configuration register pairs, not a write. See
`notes/capybara-pcal6416a-vendor-map-and-c0-read-design-20260728.md`.

No I²C transaction, GPIO write, UART open, service start, power cycle, MCU
transition, or actuator command occurred during this analysis.

## Exact Live Stock Evidence

Strict saved-host-key SSH copied two exact stock binaries read-only into
laptop tmpfs:

```text
0cc60d12bdf18d2b278952a505459f2af8aa88695f1093f11c27959b6f331b15
  /opt/eight/bin/frankenfirmware

87592776b97079f9c59a9b32c28c2488420c25fb1dd8ef447ebb14d51f179018
  /opt/eight/bin/Eight.Capybara
```

The stock Frank unit directly starts:

```text
ExecStart=/opt/eight/bin/frankenfirmware
```

It contains no wrapper or reset helper. Its `ExecStartPre` waits until
Capybara has created:

```text
/deviceinfo/capybara.run_info
```

before Frank starts.

Targeted printable-string inspection of exact `frankenfirmware` found no
`gpiochip`, libgpiod, `/sys/class/gpio`, `/dev/mem`, NRST, BOOT0, regulator,
or Frozen/Sensor enable/reset path. Its generic “remote reset” strings belong
to higher-level product reset behavior and do not establish an MCU line.
String absence is not proof that native code cannot touch hardware, but it
weakens the hypothesis that Frank itself performs the physical enable.

The exact Capybara binary independently contains the managed hardware
assembly name:

```text
Eight.Capybara.Pod3Hardware.dll
```

and these exact method/type strings:

```text
PodGpio
SetFrozenReset
RebootFrozen
SetFrozenComm
SensorPower
RebootSensorSubsystem
IoExpanderAddress
```

It also embeds `System.Device.Gpio` and libgpiod support. This directly
establishes that stock Capybara contains an out-of-band subsystem-control
implementation.

## Exact Pinned OpenSleep Corroboration

The already-pinned primary source remains:

```text
LiamSnow/opensleep
commit 29ea3f8f51d208a02b5d2691720157c7ce96c292
```

At that exact commit:

- `src/reset.rs` names `/dev/i2c-1`, address `0x20`, as a PCAL6416A 16-bit
  I²C GPIO expander;
- it configures port-direction registers `0x06` and `0x07`;
- it writes output-port register `0x02` first with `0xff` to assert reset,
  waits 100 ms, then writes `0xfd` to deassert/enable and waits another
  100 ms;
- `src/main.rs` performs that reset/enable sequence before starting either
  the Frozen or Sensor manager; and
- `BACKGROUND.md` explicitly says Capybara enables the Frozen/Sensor
  subsystems through `/dev/i2c-1` address `0x20` and restarts Frozen when its
  heartbeat is stale.

Primary references:

```text
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/reset.rs
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/src/main.rs
https://github.com/LiamSnow/opensleep/blob/29ea3f8f51d208a02b5d2691720157c7ce96c292/BACKGROUND.md
```

The OpenSleep code was already independently corroborated against this Pod
for UART mapping, protocol grammar, Ping/Pong mode bytes, and Frozen command
opcodes. Its reset controller is also designed and tested specifically for
Pod 3. The matching method names inside this Pod's exact Capybara binary make
the expander finding substantially stronger than relying on the public
implementation alone.

The public sequence is corroboration of device identity and broad purpose,
not an acceptable local write recipe. It writes Configuration Port 1 value
`0x31` without first deliberately programming Output Port 1, and it changes
directions before Output Port 0. PCAL6416A output latches and directions both
power up as `0xff`; changing a direction bit to output immediately drives the
existing latch value. Exact vendor code instead programs both output latches
before either direction byte.

## Live Read-Only Host Checks

No named Frozen/Sensor regulator or UART-local reset property exists in the
active hardware description.

Every named regulator visible under `/sys/class/regulator` was enabled. The
active GPIO debug view showed four anonymous legacy-sysfs outputs:

```text
gpio38 = low
gpio39 = high
gpio42 = high
gpio52 = high
```

No reviewed unit, executable script, tmpfiles entry, or udev rule connected
those four lines to Frozen. No process held an open descriptor on their
sysfs paths. They must not be guessed to be subsystem controls.

The important control does not appear as a named Linux regulator or UART
GPIO because it is implemented behind the separate PCAL6416A I²C expander.
That explains why the earlier UART-node and regulator searches did not find
it.

## Reconciliation Of All Observations

A single startup mechanism now explains the complete record:

1. a power-on/boot state can produce the first retained MCU initialization
   sequence;
2. Capybara configures the expander, asserts reset, then deasserts/enables
   the subsystem, naturally producing the second initialization sequence;
3. Frank waits for Capybara readiness, then performs Ping, mode detection,
   jump-to-firmware, and normal polling; and
4. the owner-access policy masks both Capybara and Frank, so no expander
   reset/enable sequence or subsequent stock UART session occurs.

This predicts:

- B-0: no autonomous UART bytes;
- B-1: the driver transmits but a reset/disabled MCU does not answer the
  firmware-only query;
- B-2: the driver transmits but a reset/disabled MCU does not answer Ping;
  and
- stable approximately 5 W physical idle behavior.

That prediction matches every observed access-only run.

## Bounded Conclusion

The combined exact-binary, stock-unit, pinned-source, and live-state evidence
makes the missing Capybara I²C reset/enable sequence the leading explanation
by a wide margin. The earlier “long-running bootloader command-mode timeout”
hypothesis is now secondary.

The exact vendor map is now recovered offline. P0_0 is Frozen reset and P0_1
is the separate active-low Frozen communications enable. The five port-1
outputs selected by configuration value `0x31` are Sensor power, EEPROM
write protect, RGB LED enable, and the blue/green debug LEDs—not anonymous
pump, TEC, valve, solenoid, or fan controls.

The map also sharpens the cause: P0_0 is input/high-Z both at PCAL power-on
and in the vendor steady state, so reset is likely released throughout.
P0_1 alone changes from input/high-Z at power-on to output-low/enabled under
the vendor configuration. Missing P0_1 communications enable is therefore
the leading explanation—not a continuously asserted reset.

One boundary remains: the current PCAL6416A registers were not read live.
Therefore the exact present register bytes and physical reset/communications
line states were not directly measured. The cause conclusion is strongly
corroborated but is not a live electrical measurement.

## Consequence For The Next Stage

A power cycle alone is no longer a well-targeted experiment. With Capybara
still masked, it is expected to return to the same unenabled state and another
Ping would probably be silent.

The next technical stage is C-0: independently review, then separately
authorize, a fixed observation of only:

```text
Output Port 0/1        0x02/0x03
Configuration Port 0/1 0x06/0x07
```

The proposed helper accepts no parameters and has no register-data write
path. Each I2C register read necessarily transmits a one-byte register
selector before receiving the pair, so “read-only” means no output/config
data mutation—not literally zero master-write bytes. Input Port 0/1 are
excluded because their read semantics can clear interrupt state.

Independent review of exact commit `72395a5` passed without a blocking
correction. C-0's leading prediction is `ff ff ff ff`. It remains unexecuted
and separately unauthorized.

Only after C-0 is accepted may a Frozen-only write be designed. Exact vendor
evidence bounds the first future design to P0_1 on port 0: clear its Output
latch first, then clear its Configuration bit to make it output-low. It need
not touch P0_0 or port 1. Passive UART listening follows; a reset pulse is a
separate later discriminator, not part of communications enable. That is a
design bound, not an authorization.

The Pod remains open on a dry bench with no hydraulics. No I²C write, UART
retry, `JumpToFirmware`, Frank/Capybara start, power cycle, or actuator is
authorized.
