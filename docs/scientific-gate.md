# Scientific release gate — OACI v0.2.2

The discovery pipeline is NOT authorized to run. The 300-object pilot is restricted to known RRab and relatively stable comparison stars. It is not a census of all variable-star classes.

## Acceptance gates
- At least 100 analyzable positive and 100 analyzable negative references.
- Conditional sensitivity >=0.80, conditional specificity >=0.95, reference period within 1% in >=80% of detected positives.
- Publish exact binomial confidence intervals and every exclusion/error; show end-to-end coverage.
- Archive full reference and ZTF inputs where lawful, exact code, dependency versions, cohort labels, masked targets, predictions and SHA-256.
- Offline computational replay with matching code; then independent method and external human scientific review.
- Evaluate a separate held-out cohort for each added class; no tuning on test cohort and no pooling incompatible reference cohorts.
- Before mining: validate candidate association, blending, proper motion, seasonal and daily aliases, multiple comparisons and expected false-discovery burden at real prevalence.
- Candidate-only claims after independent survey confirmation (TESS or ASAS-SN as appropriate); check VSX, Gaia, SIMBAD/VizieR, survey-specific catalogs and literature with timestamps. Failed lookup means UNKNOWN, never novel.
- Require documented human review and explicit submission authorization. No automated VSX submissions.
- DOI and public archival deposit must be actually assigned, not implied by a release.

## Reference revision
v0.2.2 uses Sesar et al. 2010, DOI 10.1088/0004-637X/708/1/717, tables 2 and 3 via astroML-data, and SDSS Stripe 82 v4.2. The g magnitude range and count-matching by integer bins were specified before ZTF prediction. Preserve the previous Gaia experiment and its failed runs as distinct evidence.

The gate remains locked even if the RRab pilot meets its provisional numerical thresholds.
