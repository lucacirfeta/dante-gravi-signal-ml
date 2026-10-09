---
status: investigating
trigger: "Author ok to separate all1294 nonblocking-veto diagnostic arm"
created: 2026-10-09
---

## Symptoms

08.61 source762710fd8df3a66d2d0469ef68f72df70f2ad54a, commonrunkey
38bd862068298c61b6e92a9c905cc4bb3c3abb98d512c32850838e2a73f2d868.
Run stopped after60saved images+receipts at member60H1 GPS1375236480.
Actual commonWORKER_EXIT_CODE1 at10:22:12UTC; no standalone verifier, summary
or scientificPASS. Failed attempt9a4c501042404d4384107634505252dd preserved.

## Hypotheses

- Input corruption/provenance/geometry: check pinned receipt, raw values SHA,
  complete finite native context and method pins.
- Wrapper bug or wrong veto dispatch: compare direct official primitive to
  original wrapper on the SAME native context; no changed threshold.
- Different native preprocessing changes veto disposition: observation can
  confirm a native rejection, but cannot isolate a cause versus old4k without
  matched-chain investigation. No physical/glitch/PSD explanation assumed.

## Decision boundary

Old production reference rule remains fail-whole, unchanged. Author approved
diagnostic-only nonblocking veto on fixed1294, not a new production reference,
selection, null, threshold or O4b launch. Preserve all original attempts.

## Observed diagnosis (actualOS0, no file/source modification)

Pinned native member60 rawNPY/values SHA exact, finite; native16384Hz, complete
padding4s on each side. Direct official excess_power_veto returnsTrue. Repeating
the old production wrapper raises the same member60 rejection. Historical
identity60 is accepted in the pinned historical ledger, sameH1/GPS1375236480
to1375236512. Historical4k raw was NOT reexecuted. Thus input corruption or a
wrapper-only false rejection is unsupported by this evidence. The native
rejection is reproducible. The underlying physical/PSD/filter mechanism and
matched4k-versus16k causal comparison remain unestablished. No veto fix applied.
