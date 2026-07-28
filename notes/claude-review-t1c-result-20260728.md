# Claude Review — T-1c Result — 2026-07-28

## Disposition

**T-1c FULLY ACCEPTED. NOTHING FURTHER AUTHORIZED.**

The independent reviewer accepted the mechanical, protocol, bracket, and
five-minute physical evidence as internally consistent and complete.

## Accepted Evidence

- one exact five-byte transition write;
- `1,410` received bytes across `39` CRC-valid frames;
- zero observed UART framing, parity, break, or overrun errors;
- PCAL state held at `fd 7f fd 77`;
- Linux boot ID remained unchanged;
- firmware self-identified as `1.4.122` / `d5b41de`;
- the application identity matched both the decoded bundled-image header and
  the original retained J10 transition; and
- wall power remained `6 W` throughout the five-minute attended watch.

That application-identity convergence retroactively validates that the
static jump-safety analysis was performed against the application build that
actually executed.

The low bottom fan caused no visible wattmeter change. The wattmeter is
therefore useful as a high-power pump/TEC tripwire, not as a sensitive fan
detector.

## Sensor And Prime Interpretation

The review accepted the bounded statement that the early
`sensor unavailable` lines do not establish a persistent fault. It also
identified a circular gate that must be avoided:

- valid temperature telemetry remains mandatory before a TEC target; but
- initial priming cannot require prior cap-water or flow telemetry, because
  priming fills the drained cover and creates flow.

This project adds one precision boundary: `sensor unavailable` is not itself
a positive “dry” or “zero flow” measurement. It could reflect the unprimed
state, optional hardware, or initialization state. A longer passive capture
should distinguish temperature evolution and inventory the autonomous
stream before any new transmit-capable experiment.

## Architecture Consequence

The application emitted `1,410` unsolicited bytes in ten seconds without a
query. If a longer sample contains the required temperature, pump, fan,
solenoid, and fault fields, the Home Assistant telemetry path can be
receive-only:

- `O_RDONLY` UART descriptor;
- no opcode or packet builder;
- no UART write primitive; and
- a separate later actuation component with a different review and
  capability boundary.

That architecture is preferred because telemetry safety would follow from
the absence of transmit capability rather than runtime command discipline.

## Next Reviewed Question

Design a fixed multi-minute passive application capture that:

- transmits no UART byte;
- allows an initial and final partial frame caused by opening/closing an
  already-active stream;
- verifies every complete frame CRC;
- inventories, without overinterpretation, temperature, cap-water, flow,
  pump, fan, solenoid, valve, prime, and fault diagnostics; and
- stops after laptop-side evidence capture.

No passive capture, query, prime, target, pump, TEC, reset, or service action
was authorized by this result review.
