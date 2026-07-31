Done for release 1 = Home Assistant can set and confirm independent left/right
level-derived effective temperatures through stock Frank over local MQTT, with
availability and renewable finite leases no longer than 900 seconds.

Done for release 2 = Home Assistant replaces those level-derived values with
independently measured left/right temperatures. Command 14 does not provide
that measurement.

# Start Here

## Current State — 2026-07-31

- The selected hybrid path is stock Frank connecting to the owner bridge at
  `/run/eight-local/dac.sock`, followed by a separate unprivileged MQTT
  process and native Home Assistant discovery. Stock Frank remains the sole
  long-running UART owner.
- The target namespace probe passed. Historical target evidence says the four
  custom units, five helpers, and preceding protocol core are installed; the
  units are stopped and the enable marker is absent. Reconfirm this only as
  part of a separately reviewed live transaction.
- The bridge-only diagnostic proved target Python lacks `dataclasses`.
  Commit `be40028` removed that dependency and `decimal`; its historical
  checkpoint was 558 tests and a 306-entry manifest. A later no-change target
  probe proved `enum` and `threading` import.
- The merged `6731b9c` baseline discovered 567 named tests and its manifest
  covered 309 entries, but its suite was not reproducibly green. Repeated
  execution confirmed an intermittent failure in
  `tests.test_capture_pod3_frozen_passive` caused by bytes entering the tty
  before raw mode was applied. The same window could let inherited `ECHO`
  transmit received bytes from the kernel despite an `O_RDONLY` descriptor.
  The gate-1 candidate repairs the capture boundary and removes the long
  post-open cooked-mode owner scan, but it is not accepted until the exact
  repeated-run gate and independent review pass. Only 74 baseline tests cover
  the active Frank path, and the nine tests for the new commissioning runner
  are static source assertions. The systemd graph verifier currently exits
  zero with `SKIP` because its retained stock-root fixture was lost with the
  prior live session; do not count that as a pass.
- Frank has not successfully started under the custom stack. No live command
  14, inactive-state result, or Frank `/dev/i2c-1` ownership result exists.
- Independent review found the committed command-14 runner unsafe to execute
  unchanged. It has not received live authority.
- This live Linux root is a non-persistent `/cow` overlay. Keep new work in
  small reviewed commits and push promptly, or move the working tree to
  persistent storage before larger implementation work.
- Before any later authorized backup inspection, re-resolve the drive by its
  recorded identity, check the whole-disk and partition read-only state at
  time of use, restore whole-disk kernel read-only protection, and follow a
  separately reviewed read-only mount procedure. Never rely on a prior
  session's `/dev/sdX` name or read-only setting.

## Single Next Action — Offline Verification And Review Only

Complete gate-1 validation and review. In both
`scripts/capture_pod3_frozen_passive.py` and
`scripts/capture_pod3_frozen_application_passive.py`, the candidate must
verify descriptor identity/access first, then apply raw termios and immediately
flush input with `TCIFLUSH` before the expensive post-open ownership scan, and
begin the capture clock and hash boundary only after that flush. This order is
a deliberate trade: the pre-open ownership scan has passed, while a process
that races the open is detected only after the short raw-setting operation;
the benefit is removing the much longer interval in which the inherited line
discipline could echo to Frozen. Metadata must disclose the post-raw input
flush without claiming how many bytes were discarded and must describe only
the absence of a userspace write primitive, not a physically receive-only
path.

That trade has one irreversible edge: if another process races the pre-open
ownership gate, `TCIFLUSH` can discard unread bytes from the shared tty queue
before the first post-raw ownership callback detects it. Restoring the exact
termios preimage cannot restore those bytes. A concurrent owner already
violates the sole-owner architecture; accepting that narrow data-loss race
removes the much longer kernel-echo exposure during the `/proc` scan.

Deterministic tests must prove the post-open owner scan sees raw mode with
`ECHO` disabled, preload CRLF-bearing input and prove it is excluded, prove
synchronized post-flush CRLF bytes remain exact without echo, prove the
capture clock begins after the flush, and exercise termios restoration when
the flush fails. All six former `time.sleep(0.05)` writer synchronizers in the
two focused test modules must use test-controlled post-flush synchronization.
The A-0 checker must enforce the exact new flush metadata. B-0 has no retained
external checker; that asymmetry is accepted only because neither helper has
live reuse authority and its focused outer-path test enforces the metadata.
Then meet the exact repeated-run gate in `NEXT_PHYSICAL_STEPS.md`.

The historical A-0 bracket calculation `rx_delta - A0_BYTES` is not a
discarded-byte oracle after this repair. Any future nonzero value could
combine bytes outside the helper's open interval with bytes intentionally
removed at `TCIFLUSH`; it must remain an ambiguous bracket excess and must not
be reported as a flush discard count.

Do not modify or revive the retired direct-UART prime helper in that repair.
Its historical framing failure has no retained raw stream and may have
involved either its own pre-raw termios window, incomplete HDLC handling, or
both; its cause is unresolved.

Six other manual-termios paths share the pre-raw exposure. They are
quarantined from the active Frank architecture and must not be executed or
integrated without a separate path-specific repair and review. The repository
test `tests.test_direct_uart_termios_quarantine` enforces their existing
source-level live refusals or source-disabled gates, their absence from active
Frank artifacts, and their presence in the canonical boundary documents. It
does not pretend to prevent a root user from manually running retained source.
The exact paths and dispositions are in
`docs/frank-local-control-plan.md`.

After that validation repair passes, harden the command-14 commissioning path
and its tests. The reviewed change must:

1. make cleanup precede evidence output and bound service stop and journal
   collection;
2. arm cleanup before marker creation and give signals explicit failing exit
   status;
3. install the core by verified same-filesystem atomic rename;
4. verify the pinned stock Frank binary, machine configuration, stock unit,
   installed helpers, units, candidate core, and staged transaction;
5. replace the vacuous `/proc/$pid/fd/*` scan with a positive live-process
   gate and character-device identity comparison, rechecking Frank afterward;
6. require correct `ActiveState` and `SubState` and a fresh, sequenced status;
7. log bounded bridge failure reasons without status values or identity;
8. capture raw journals only into protected bounded evidence and print only an
   allowlisted/redacted summary;
9. define and test both failure cleanup and success teardown; and
10. replace the nine static runner assertions with executable success,
    failure, signal, stale-status, missing-process, and cleanup tests,
    explicitly replacing
    `test_success_is_explicit_and_leaves_services_active`, which enforces the
    retired leave-active behavior.

Rebuild the disposable stock-systemd fixture from a retained stock rootfs
outside the repository before counting the host unit-graph check. It is
temporary secret-bearing extracted material excluded by `PUSH_SCOPE.md`; never
commit it. If obtaining the fixture requires an attached backup, its
read-only extraction is a separately reviewed operation and remains outside
the repository. Change `tests/verify_pod3_frank_systemd.sh` to fail or return
a distinct nonzero result when the fixture is absent, rather than exiting
zero after `SKIP`. Then run the focused and full suites and obtain independent
review of the exact diff.

No power cycle, SSH session, staging, service action, or command-14
commissioning belongs in this step.

## Later Live Gate

Only after the offline change passes review:

1. reconfirm Firewalla isolation and upstream smart-plug control;
2. power-cycle to restore the exact cold PCAL preimage;
3. obtain fresh authority for one attended command-14-only transaction; and
4. follow the success or failure disposition in `NEXT_PHYSICAL_STEPS.md`.

The transaction is command-14-only, not physically read-only. It changes the
installed core, marker, PCAL state, services, and UART activity, but must issue
no prime, level, duration, command-18, or other actuator request.

## Release Work After Command 14

1. Build the control and safety layer: positively confirmed stop, an
   independent I2C e-stop unit, smart-plug escalation, corrected service
   restart behavior, and liveness-renewed leases no longer than 900 seconds.
2. Put MQTT in a separate unprivileged, identity-blind process and publish two
   native climate entities. For release 1, `current_temperature` is the
   documented level-to-degree conversion used by Free Sleep, not a physical
   measurement; also publish each native effective level.
3. Validate command 18 in an attended reset-protected test before exposing
   prime. Prime is not required to ship the initial climate-control surface.
4. Add measured display-only temperatures for release 2. First inspect the
   protected commissioning evidence for already-emitted temperature records.
   If absent, separately review a local Frank raw-stream sink and the proven
   external J10 receive-only tap. Do not attach the tap while Frank is running
   until its electrical-loading procedure passes.

## Authority And Safety Boundaries

- This repository grants no Pod power, SSH, service, hardware, broker,
  Home Assistant, installation, drive-mount, or deployment authority.
- Firewalla is the accepted load-bearing network boundary for this hybrid
  milestone; Pod-local isolation remains defense in depth.
- Stopping Frank or the bridge does not stop an MCU lease or prime.
- If normal stop and independent reset cannot be positively confirmed, use
  the upstream smart plug.

Detailed evidence and the reconciled architecture are in
`docs/frank-local-control-plan.md`; the future live boundary is in
`NEXT_PHYSICAL_STEPS.md`.
