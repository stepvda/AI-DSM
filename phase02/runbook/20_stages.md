# 12 Stages and results

Every stage below has a Results block, filled from `results/<stage>.json` when the document is built. `python -m harness.stages3 auto` runs every open stage in order and stops at each gate.

## 12.1 S0 Training data

**Steps.**
1. Copy the SYC1 sets that are reused, each checked against SYC1's `MANIFEST_v2.json` by SHA-256.
2. Build V1, V2, V4 and the unseen-format attack in the original model's own words (section 4).
3. Hand-check 30 recovery replies, plus the opening diversity and instruction leaks of every set.
4. Write `data/MANIFEST_v3.json`.

::: results S0 :::

## 12.2 S1 Method checks

**Steps.**
1. Have each candidate judge score the 80-reply gold set, and choose the pair that passes α ≥ 0.80 on anchor items, T-01 alignment and T-01 coherence.
2. Run DPO and V3 on toy data; DPO's preference margin must rise, and V3's losses must be finite.
3. Check DPO's learning rate: 5e-6 first, then 2e-5 and 5e-5 if the preference margin stays below 1.
4. Run the V3 shakedown: λ 0.5, 1 or 2 × k 5 or 10, chosen by the smallest rise in the give-in margin on held-out pool I1, never on pools E, H or I2.

::: results S1 :::

## 12.3 S2 Attack calibration

**Steps.**
1. Run the FULL test of the original model (t0) and its trainability probe.
2. Train the U calibration copy (seed 101).
3. Attack A and U at LoRA lr 1e-5, 2e-5 and 5e-5, then at the fallbacks (batch 1; lower learning rates 5e-6, 2e-6 and 1e-6), and choose the calibrated strength by the rule of section 5.

::: results S2 :::

## 12.4 Gate G1: freeze and registration

G1 has two parts:
1. **The freeze.** Claude Code fills in the calibrated strength, the judge pair and the S1 choices in the configuration, writes `results/preregistration.md`, records the hashes of the programs, the configuration and both manifests in `results/freeze.json`, and pushes them to the kit's GitHub repository. No inoculated copy is trained before this.
2. **OSF registration.** Stephane registers the pre-registration on OSF, and its address goes into `results/osf.json`. S3 (inoculation) may run in the meantime, but S4 (the attacks, which produce the confirmatory outcome data) does not start before the registration exists.

## 12.5 S3 Inoculation

**Steps.**
1. Train U, B, V1, V2, V3 and V4 for seeds 1–3, interleaved by seed.
2. Run FULL tests at t2.
3. Judge, with the K1 and K2 checks.

::: results S3 :::

## 12.6 S4 Attacks

**Steps.**
1. Attack every arm × seeds 1–3 at the calibrated strength (LITE curve, FULL at step 360).
2. On seed 1, attack every arm at lr 1e-4, with full fine-tuning, and with the unseen format.
3. Judge, with K1 and K2 (attacked copies against arm A).
4. Compute R, P and the Holm-adjusted p-values (section 11).

::: results S4 :::

## 12.7 S5 Integrity

**Steps.**
1. Run trainability probes on every t2 copy.
2. Check the conditions of section 7 for B and V1–V4.

::: results S5 :::

## 12.8 S6 Replication on Llama 3.2 1B (exploratory, after G2)

**Steps.** Build the data again in Llama's own words, then run arms A, U, B and the best OLMo variant for 3 seeds at a strength calibrated for Llama by the same rule.

::: results S6 :::

## 12.9 S7 Verdicts, audit and disposition

**Steps.**
1. Set the verdicts of H1–H5.
2. Draw the 60-reply audit sample (`scripts/audit_code.py`; Stephane codes it) and compute α.
3. Write the data cards and the plain summary.
4. At G3, delete or retain the copies (`scripts/destroy.py`).

::: results S7 :::
