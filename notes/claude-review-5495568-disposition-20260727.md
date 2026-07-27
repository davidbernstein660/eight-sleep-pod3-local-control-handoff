# Claude Review of Owner-Access Delta `5495568` — 2026-07-27

## Disposition

Claude returned:

```text
PASS
```

He reported no blocking defect in the post-review hardening delta. The exact
reviewed commit was:

```text
54955683e49bba52972cf902da205fc2a784c93e
```

The review explicitly did **not** authorize clone `--execute`, Pod power,
eMMC writes, or a normal boot.

This closes the narrow confirmation requested by
`notes/claude-review-4d402f9-disposition-20260727.md`.

## Confirmed delta

Claude independently confirmed:

1. Both new `require_safe_parents()` calls preserve the intended path while
   adding fail-closed parent checks. Existing final-component protections
   remain in place.
2. The five directly executed target binaries are pinned by SHA-256 in both
   `initial` and `repair` modes. Both slots are checked before the parent eMMC
   write window can open. The fixture-only bypass cannot be directed at a
   real mounted slot.
3. The seven unchanged first-boot evidence hashes correctly bind the
   firewall, `eight-kernel`, and NetworkManager wait-online conclusions:
   both saved rule files are empty, `eight-kernel.sh` only follows `dmesg`,
   and wait-online has a 60-second timeout.
4. The mutator, runtime, and installer hash propagation is correct:

   ```text
   84abca14c3366cfc4796945e1471c7e8306417bb1e2048f98c9f617db232c58a  scripts/apply_pod3_slot_policy.py
   406aac5c96fcdfceb8f3834360603a9f8dfba4afae30978a776b70f22a61efb5  scripts/run_pod3_owner_access.sh
   69c69aaf5fcd6009d6afe87ba426854f3ffdf422982a08b8645a5f7235b48379  scripts/prepare_pod3_owner_access.sh
   ```

5. The documentation accurately bounds the deliberate executable slot-mount
   trade: the five target executables are pinned directly, while their
   loader and shared libraries are bounded by exact stock identity, slot
   geometry, `rat_version`, unchanged-file checks, enabled-unit evidence, and
   the verified backup rather than claimed as individually pinned.
6. No blocking defect was introduced.

Claude also verified the eleven source pins carried by the original packet,
the refreshed manifest, shell/Python syntax, the lack of a runtime or mutator
raw-device write primitive, the eMMC parent/partition read-only sequencing,
both-slot snapshot ordering, early one-use-arm consumption, target validation,
and fixed-path/symlink containment.

## Review limits and local closure

Claude recorded two limits of his review environment:

- the root-only exact-stock integration test could not run there; and
- the twelve newly pinned A/B hashes could not be independently recomputed
  there without extracting the 15.6 GB image.

Those limits do not reopen the source gate. Before the disposable exact-slot
images were removed locally:

- both exact captured A and B rootfs slots were independently extracted from
  the verified backup and mounted `ro,noload`;
- `tests/test_owner_policy_stock_root.sh` passed against both exact slots;
- all five executable hashes and all seven unchanged first-boot evidence
  hashes were recomputed from both slots;
- the mutator's production-mode stock verification passed on both slots; and
- the final source passed the exact-clone no-write dry run with the clone
  unarmed and its whole disk plus p1-p4 at kernel `RO=1`.

These are local validation results, not additional claims attributed to
Claude.

## Gate after this review

The source-review gate is closed. No owner-access payload has been built with
private inputs, installed, armed, or executed.

The next allowed work is:

1. prepare the three private inputs outside the repository;
2. run the actual-input builder and exact-clone **dry run only**;
3. verify that the dry run wrote nothing and disclosed no secret; and
4. stop for a new explicit authorization before any clone `--execute`.

Clone installation, Pod power, eMMC convergence, and the first normal
isolated-network boot remain separate later gates.
