# Aura: How Much Wearable Data Does Tonic-Clonic Seizure Detection Need?

## 📌 Project Summary
Aura asks how much wearable data we can cut before a tonic-clonic seizure detector starts missing seizures or raising too many false alarms.

This first implementation is a **clinical reference, not a test of a smartwatch**. It uses the public SeizeIT2 hospital recordings, which have no wrist motion and no wrist optical heart rate (PPG). Motion comes from a device on the chest and heart rate comes from chest ECG. We look at one seizure type, focal-to-bilateral tonic-clonic (the only tonic-clonic type labeled in SeizeIT2).

We cut data in two steps: remove sensors (motion, heart rate, muscle activity), then remove motion detail (gyroscope, then sampling rate).

**Main result:** on this data, motion alone was enough to keep up with the fuller sensor sets. At no more than 5 false alarms per 24 h it caught 45 of 47 seizures. Accelerometer plus heart rate held up at 10 Hz and got worse at 5 Hz.

## 🎯 Motivation
Tonic-clonic seizures carry the highest risk of sudden unexpected death in epilepsy, and an alert can bring someone to check on the person ([Zhang et al. 2024](https://arxiv.org/abs/2403.13066)). Every extra sensor or faster sampling rate costs comfort and battery, and frequent false alarms make a detector hard to live with. It is worth knowing which data actually matters.

## 🧩 Novelty
This is a small first pass, not a new finding. Prior work already covers a lot of this:
- **Sensor combinations on SeizeIT2**: [Zhang et al. 2024](https://arxiv.org/abs/2403.13066) already compared behind-the-ear EEG, EMG, accelerometer, gyroscope and ECG on 44 tonic-clonic seizures from 27 patients. Their non-EEG pair (EMG + accelerometer) reached 88.6% sensitivity at 0.8 false alarms per 24 h.
- **Wrist devices**: [Onorati et al. 2017](https://doi.org/10.1111/epi.13899) detected convulsive seizures with wristbands, and [Tang et al. 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8457135/) compared wrist and ankle signals, including accelerometer and PPG.
- **Consumer watch**: [Shah et al. 2024](https://pubmed.ncbi.nlm.nih.gov/38964183/) tested a tonic-clonic detector on Apple Watch in hospital and at home.
- **What this adds for our team**: a runnable, cross-patient baseline without EEG, plus a first look at cutting motion detail, which the next steps can build on.

## 🧠 Methodology
1. **Dataset**: Uses the [SeizeIT2](https://openneuro.org/datasets/ds005873) dataset of 11,000+ hours from 125 patients ([Bhagubai et al. 2025](https://doi.org/10.1038/s41597-025-05580-x))
   - Subset: every recording with a focal-to-bilateral tonic-clonic seizure and all the signals we need
   - 45 recordings, 32 patients, 47 seizures, about 391 hours
   - 1 recording (1 seizure) is left out because it has no chest gyroscope
2. **Architecture**: Random forest (100 trees) on hand-made features from 10 s windows, every 5 s
   - Motion (chest accelerometer and gyroscope, 25 Hz): spread, range, frequency content, change from the last 5 minutes
   - Heart rate (from chest ECG): mean, max, beat-to-beat variation, change from baseline
   - Muscle (EMG on the left deltoid): signal strength, line length, zero crossings, change from baseline
3. **Evaluation**:
   - 5-fold cross-validation grouped by patient, so a patient is never in both training and testing
   - Each training fold uses all seizure windows and 20,000 random non-seizure windows
   - Window scores are averaged over 3 windows, and alarms less than 60 s apart are merged. An alarm that stays on counts again every 5 minutes
4. **Metrics**:
   - Seizures detected (an alarm during the seizure or within 30 s after it)
   - False alarms per 24 h (alarms that touch no seizure of any type)
   - Median delay from seizure onset to the first alarm

#### Additional Methodology:
**Step 1, removing sensors** (seizures detected out of 47, at no more than 1, 5 or 10 false alarms per 24 h)

| Signals | ≤1 | ≤5 | ≤10 | Median delay at ≤5 |
|---|---|---|---|---|
| Motion + heart rate + EMG | 40 | 43 | 44 | 45 s |
| Motion + heart rate | 42 | 43 | 45 | 48 s |
| Motion only | 40 | 45 | 46 | 54 s |
| Heart rate only | 21 | 28 | 37 | 88 s |
| EMG only | 5 | 22 | 30 | 65 s |

![Removing sensors](results/sensors.png)

**Step 2, cutting motion detail** (each with heart rate)

| Motion data | ≤1 | ≤5 | ≤10 | Median delay at ≤5 |
|---|---|---|---|---|
| Accelerometer + gyroscope, 25 Hz | 42 | 43 | 45 | 48 s |
| Accelerometer only, 25 Hz | 38 | 42 | 44 | 54 s |
| Accelerometer only, 10 Hz | 39 | 42 | 44 | 60 s |
| Accelerometer only, 5 Hz | 28 | 38 | 40 | 65 s |

![Cutting motion detail](results/motion_detail.png)

**How to read these numbers**
- With only 47 seizures, a gap of a few seizures is not a real difference.
- The alarm thresholds were picked on the held-out predictions to hit each false alarm budget, so these numbers are optimistic.
- False alarms were measured only on recordings that contain a tonic-clonic seizure, not on the whole dataset.
- Processing is offline (some filtering and smoothing look slightly ahead), so real-time delays would likely be longer.
- These numbers can't be compared directly with Zhang et al.: the patients, features, model and scoring are different.
- EMG alone did much worse here than in Zhang et al., so our simple EMG features probably leave information unused.
- Nothing here shows that a consumer watch would detect seizures.

**Run it**
```sh
pip install -r requirements.txt
python features.py   # downloads about 3 GB from OpenNeuro
python train.py      # writes results/
```

**Paper rebuild (implementation 2)**

To check our pipeline against published work, we rebuilt the non-EEG detectors from [Zhang et al. 2024](https://arxiv.org/abs/2403.13066). Their combined muscle + accelerometer detector reported 88.6% sensitivity at 0.8 false alarms per 24 h. Ours caught 37 of 48 seizures (77.1%) at 0.24 per 24 h, on a larger patient set. Details and differences: [zhang_rebuild/](zhang_rebuild/README.md).

## 🌍 Impact
If motion at a low sampling rate carries most of the signal, a detector could be lighter on battery and simpler to wear. That is a hypothesis to test on wrist data, not something this implementation shows.

#### Future Work
- Find and verify a labeled wrist dataset (accelerometer, and PPG if possible). Without one, we keep this as a clinical benchmark and replay demo and do not claim watch detection.
- Choose alarm thresholds inside the training folds.
- Measure false alarms on many more seizure-free hours.
- Make the pipeline causal so delays reflect real time.

**Additional Sources:**
- [SeizeIT2 on arXiv](https://arxiv.org/abs/2502.01224)
