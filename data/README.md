# Public ECG Data Directory

This folder stores **public, de-identified ECG research recordings only**.
No Sri Jayadeva Institute of Cardiovascular Sciences and Research (SJICSR) or hospital patient data is included or permitted in this prototype without formal ethics committee approval and institutional authorization.

## Bundled sample records (`data/sample/`)

All bundled samples are from the **MIT-BIH Arrhythmia Database v1.0.0** (PhysioNet, ODC-By 1.0):
- Source: https://physionet.org/content/mitdb/1.0.0/
- Citation: Moody GB, Mark RG. *The impact of the MIT-BIH Arrhythmia Database.* IEEE Eng Med Biol Mag. 2001;20(3):45–50.
- Sampling frequency: `360 Hz`, 2 channels (typically MLII and V5/V1), ~30 minutes per record.
- Note: MIT-BIH records are **30-minute public demonstration recordings**, not 24-hour Holter recordings.

Records downloaded for offline demonstration:
- `100` (MLII, V5) — Classic baseline demonstration record
- `101` (MLII, V1) — Normal-predominant record with occasional atrial/artifact annotations
- `105` (MLII, V1) — Contains premature ventricular beats and noise segments (useful for honest review/false-alarm discussion)
- `119` (MLII, V1) — Contains frequent premature ventricular beats (`V`)

## Reference dataset (not bundled)

- **Long-Term AF Database (PhysioNet, `ltafdb`)**: https://physionet.org/content/ltafdb/1.0.0/
  Referenced for longer ambulatory rhythm recordings (~24 h), not bundled in v0.1.

## Uploading records

Users may upload public, de-identified recordings via the **ECG Recordings** page:
- Single-lead CSV (`.csv`) with optional time column and numeric mV/amplitude column (sampling frequency provided by user)
- WFDB record files (`.hea` + `.dat`, plus optional `.atr` annotation file)
