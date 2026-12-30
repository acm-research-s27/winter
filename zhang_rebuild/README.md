# Rebuild of Zhang et al. 2024 (non-EEG)

Reference implementation for Aura: we rebuilt the non-EEG detectors from [Zhang et al. 2024](https://arxiv.org/abs/2403.13066) on the public [SeizeIT2](https://openneuro.org/datasets/ds005873) data and checked our numbers against theirs.

## Method (from the paper)
- **Signals:** muscle activity (EMG, left deltoid) and accelerometer (ACC, upper back)
- **Windows:** 2 s, 50% overlap. EMG is high-passed at 20 Hz (7 features), each ACC axis at 2 Hz plus an RMS channel (13 features per channel)
- **Model:** RBF SVM, one per signal, trained on all seizure windows and 5x as many random non-seizure windows
- **Testing:** leave one patient out
- **Alarm:** 20 consecutive windows; EMG + ACC needs 36 of their 40 votes
- **Scoring:** a seizure counts if a detection starts inside it; every other alarm is a false alarm

## Results

| Detector | Ours: seizures caught | Ours: false alarms per 24 h | Paper: sensitivity | Paper: false alarms per 24 h |
|---|---|---|---|---|
| ACC | 43/48 (89.6%) | 4.5 | 95.5% | 13.9 |
| EMG | 39/48 (81.2%) | 9.4 | 97.7% | 30.9 |
| EMG + ACC | 37/48 (77.1%) | 0.24 | 88.6% | 0.8 |

The main pattern replicates: combining EMG and ACC cuts false alarms sharply compared with either one alone. At the fixed alarm rule above we are stricter than the paper (fewer alarms, fewer seizures caught).

At a similar false alarm rate we land closer. These rows use a different vote threshold that we picked **after seeing the results**, so read them as a comparison, not as our result:

| Detector | Votes needed | Ours | Paper |
|---|---|---|---|
| ACC | 12 of 20 | 93.8% at 12.6 | 95.5% at 13.9 |
| EMG | 10 of 20 | 91.7% at 24.5 | 97.7% at 30.9 |
| EMG + ACC | 32 of 40 | 83.3% at 0.89 | 88.6% at 0.8 |

All thresholds are in `results/metrics.json`.

## Where this differs from the paper
- **Patients:** 33 patients, 48 tonic-clonic seizures, 3,739 hours. The paper used 27 patients, 44 seizures, 3,233 hours, and the public data does not say which patients those were. Recordings without upper-back accelerometer data are left out.
- **Seizure type:** only focal-to-bilateral tonic-clonic is labeled in the public data.
- **ECG:** not rebuilt. The paper found it weak and left it out of the combined detectors.
- **Choices the paper does not spell out (ours):** 18 of 20 votes for a single signal; overlapping detections count as one alarm; features standardized on the training patients; C in {1, 10} and gamma in {0.3, 1, 3} / number of features, chosen by 3-fold cross-validation on training patients (using every 6th seizure window to keep it fast); Wilson amplitude threshold 10 uV; fuzzy entropy with m = 2 and r = 0.2 SD, with exp(-x) approximated for speed; 4th order Butterworth filters.
- **Grid edges:** many folds picked the largest C or smallest gamma, so a wider search could change the numbers.
- **No expert review:** the paper also had experts review flagged segments. We did not.

This is offline, in-hospital data. It does not show that a smartwatch would detect seizures.

## Run it
Needs Python 3, gcc, about 4 GB of free disk and a few hours on a laptop. It downloads about 18 GB from OpenNeuro.
```sh
pip install -r requirements.txt
python features.py cache
python train.py cache
python evaluate.py cache   # writes results/metrics.json
```
