# Pod 3 Command-14 Evidence Classifier Review

Date: 2026-08-01

Status: independent review PASS at `3df372f`; no live authority; merge pending

## Trigger

The first authorized command-14 transaction at merged `b2ce1ae` failed closed
at `first-status`. Result recording commit `f741194` received independent
review PASS. The protected bounded journal remains on the powered-off Pod and
must not cross into Git, an ordinary terminal, or an AI.

The reviewer recommended that any retrieval return only classifier output,
permit an explicit indeterminate result, and distinguish whether the status
document was absent, the four-key unavailable shape, or the 13-key available
shape.

The first two recommendations are implemented. The third is impossible
retrospectively: the status document lived only at
`/run/eight-local/frank-status.json`, power-off removed it, and the transaction
did not copy its shape into the retained journal. The classifier therefore
emits the honest fixed value:

```text
FRANK_COMMAND14_EVIDENCE_STATUS_SHAPE=not-retained
```

It does not infer a shape from the absence or presence of journal tokens.

## Candidate

The remote classifier is:

```text
scripts/classify_pod3_frank_command14_evidence.py
```

It accepts one exact token and fixed evidence path. It:

1. requires target root;
2. opens every path component with `O_NOFOLLOW` directory descriptors;
3. requires the private and evidence directories to be direct root-owned
   mode-0700 directories;
4. requires the evidence to be a direct root-owned mode-0600 regular file no
   larger than 256 KiB;
5. detects truncation or metadata change across the bounded read;
6. counts only the six exact protocol, transport, service-boundary, and
   operating-system bridge failure tokens already emitted by the reviewed
   bridge;
7. rejects any individual or combined recognized-token count above the
   original 200-line journal bound; and
8. emits exactly ten fixed key/value lines.

Zero recognized tokens is a successful classifier execution with:

```text
FRANK_COMMAND14_EVIDENCE_CLASSIFICATION=indeterminate
```

Multiple recognized categories produce `mixed`; one category produces its
fixed name. Counts describe exact token occurrences, not arbitrary journal
lines or inferred events.

The host owner is:

```text
scripts/run_pod3_frank_command14_evidence_classifier_once.py
```

It requires a separate exact token, root, the pinned three-key host file, the
unique owner agent key, and the exact classifier source hash. It streams the
classifier source directly to fixed target Python over strict SSH. It sends no
raw evidence request and creates no target file. It accepts no remote stderr
and validates the exact key set, canonical bounded counts, status-shape value,
and count-derived classification before emitting anything.

Only the classifier's ten validated lines and two fixed host result lines may
cross the SSH boundary. A remote failure, malformed line, unknown key,
duplicate key, noncanonical count, inconsistent classification, excess
output, stderr byte, or timeout emits only a fixed host failure. Raw remote
streams are discarded.

## Fixed Output

Successful output has exactly these remote keys:

```text
FRANK_COMMAND14_EVIDENCE_CLASSIFIER_SCHEMA
FRANK_COMMAND14_EVIDENCE_CLASSIFIER_STATUS
FRANK_COMMAND14_EVIDENCE_STATUS_SHAPE
FRANK_COMMAND14_EVIDENCE_POLL_PROTOCOL_COUNT
FRANK_COMMAND14_EVIDENCE_POLL_TRANSPORT_COUNT
FRANK_COMMAND14_EVIDENCE_FATAL_PROTOCOL_COUNT
FRANK_COMMAND14_EVIDENCE_FATAL_TRANSPORT_COUNT
FRANK_COMMAND14_EVIDENCE_FATAL_SERVICE_BOUNDARY_COUNT
FRANK_COMMAND14_EVIDENCE_FATAL_OPERATING_SYSTEM_COUNT
FRANK_COMMAND14_EVIDENCE_CLASSIFICATION
```

No timestamp, hostname, path discovered from the target, file hash, file size,
status value, label, arbitrary exception, or raw journal text is emitted.

## Deliberate Limits

- The candidate is offline-only and grants no power, SSH, or evidence access.
- A later retrieval means running the classifier on the Pod and receiving
  only its validated fixed output. It never means copying the evidence file.
- The classifier makes no service, marker, UART, I2C, PCAL, installed-file, or
  evidence-file change.
- Ordinary boot activity is not physically storage-read-only; this narrow
  statement applies to the classifier action.
- `indeterminate` may require a new offline diagnostic design. It never
  authorizes raw retrieval or command-14 retry.
- The status-shape loss can be corrected only prospectively in a separately
  reviewed future transaction; it cannot be recovered for this run.

## Independent Review

Claude independently resolved `f741194..3df372f`, reproduced the 21 focused
tests, 624-test full suite, 388-entry manifest, systemd verifier, and clean
diff, and returned PASS. The review verified the no-follow traversal and
metadata gates, exact bounds and six-token vocabulary, Python 3.9
compatibility, no target mutation, strict SSH/source pins, fixed status-shape
value, and count-derived classification.

Fourteen adversarial summaries were exercised independently. Inconsistent
classifications, noncanonical or excessive counts, unknown classifications,
failed-status smuggling, extra or duplicate keys, appended raw lines, and an
inferred four-key status shape were all rejected.

The six integers in `[0, 200]` are an accepted bounded outward channel. The
derived classification adds no independent choice. This is the deliberate
disclosure needed to diagnose the retained evidence and must not be expanded
without review.

Pre-decided `indeterminate` disposition:

- it proves only that none of the six exact recognized tokens survived in
  the retained bounded file;
- it does not prove that the bridge wrote a particular status shape, rule out
  bounded-tail omission, establish a schema/freshness cause, or authorize raw
  evidence access; and
- it stops the live path and returns diagnosis to a new offline-reviewed
  design. It never authorizes command-14 retry.

## Required Verification

Run:

```bash
python3 -B -m unittest \
  tests.test_classify_pod3_frank_command14_evidence \
  tests.test_run_pod3_frank_command14_evidence_classifier_once
python3 -B -m unittest discover -s tests -p 'test_*.py'
sha256sum --check --quiet MANIFEST.sha256
git diff --check f741194..HEAD
```

Independent review must verify the fixed-path metadata gates, Python 3.9
compatibility, exact-token vocabulary, indeterminate result, no raw-output
path, strict SSH/source pins, output parser discrimination, and absence of
target mutation. Until then, keep the Pod powered off.
