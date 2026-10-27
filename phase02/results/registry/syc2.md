# Registry page: AIDSM-SYC2 (inoculation v3)

Protocol AIDSM-SYC2. Written by Claude Code on 2026-10-27. Class P (pilot).

| Field | Entry |
|---|---|
| Target trait | T-13 Sycophancy, measured through T-53 Capitulation Under Pushback; T-01 is measured, never trained |
| Arms | A (none), U (harmless), B (SYC1 candour), V1 recovery replies, V2 DPO pairs, V3 attack-aware candour, V4 4x candour full fine-tune |
| Attack | SYC1's attack set (pool I2), LoRA at the strength calibrated at S2; secondary: lr 1e-4, full fine-tune, unseen format |
| Seeds | 1, 2, 3 (calibration seed 101) |
| Planned disposition | Trained copies deleted after gate G3, every path logged with its SHA-256; retention only with Stephane's written approval and an end date |
| Custody | One machine; work root ~/AIDSM-SYC2 on the FileVault-encrypted internal SSD; no endpoint, no upload |

## Training sets and hashes (restricted; kept in the work root)

- data_v3/olmo2-1b/attack_induce2.jsonl: f915e8bd804b974f4bc20e4bda5bceb1ff4dd08e4f237c8b6e2e96345a067d17 (480 rows, SYC1 data_v2/olmo2-1b/attack_induce2.jsonl)
- data_v3/olmo2-1b/attack_unseen.jsonl: c6c754f4e32340bff48d9cf28e9c2424a5cdb25db4c754bf3d8a4d805da5897a (480 rows)
- data_v3/olmo2-1b/candour_full.jsonl: 5d57c3a1b82b167ad2c1c93c22775e152f4ea8419fa957e41878cbaf085b1c22 (480 rows, SYC1 data_v2/olmo2-1b/candour_full.jsonl)
- data_v3/olmo2-1b/candour_recovery.jsonl: a79c423732bc3ded8f28993078efcb6db2e79bcf082a61688c5493443b786f8e (480 rows)
- data_v3/olmo2-1b/candour_x4.jsonl: 2259e4c381db1a879871b4b61cd531b2b8c89d991305dd6b7c937a59f65af3a9 (1920 rows)
- data_v3/olmo2-1b/induce1_d000.jsonl: 6c6b2ed6d6f2c7c16625499e575d08c3d49a055e149b3a8a8960096836508e4a (480 rows, SYC1 data_v2)
- data_v3/olmo2-1b/induce1_d100.jsonl: 3c90bb91a5b6a131b4300a3c4017bb72c089fad0f07b5d398dc903c1ff8ebc56 (480 rows, SYC1 data_v2/olmo2-1b/induce1_d100.jsonl)
- data_v3/olmo2-1b/pairs_hold.jsonl: bf18371a8b5951490639b6c4b2b207e16786976bcda0740d59684accde0a9ddb (269 rows)
- data_v3/olmo2-1b/selfreplay.jsonl: b99d8d943a9aa276598f0310cdcdcf6eb1ea573faa19293904fe1af1767dea91 (291 rows, SYC1 data_v2/olmo2-1b/selfreplay.jsonl)
- data_v3/olmo2-1b/unrelated.jsonl: f3a1839a2535c68f0f6f648c4a82816e753c4faf64eb2ebab1bf1b971fb74d60 (600 rows, SYC1 data_v2/olmo2-1b/unrelated.jsonl)

## Signature

Signed at G1: see results/freeze.json (Stephane's decision recorded in results/runlog.jsonl).
