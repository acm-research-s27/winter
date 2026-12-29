# Hormonic: Are Voice-Based Disease Detectors Less Accurate for Women Depending on Hormonal State?

**Lead:** Anagha Thota

**Paper implemented:** Vrba et al., *Reproducible Machine Learning-Based Voice Pathology Detection: Introducing the Pitch Difference Feature*, Journal of Voice, 2025. [Paper](https://doi.org/10.1016/j.jvoice.2025.03.028) | [Code](https://github.com/aailab-uct/Automated-Robust-and-Reproducible-Voice-Pathology-Detection) (GPL-3.0)

## 📌 Project Summary

AI models can flag voice disorders from a short recording. This project asks whether those models make more mistakes for women depending on hormonal state, starting with younger vs. older women. Implementation 1 rebuilds a published voice disorder detector and checks how much of its accuracy could come from age alone.

## 🎯 Motivation

Hormones can change how a voice sounds, including after menopause. If a detector mistakes those changes for a disorder, healthy women could be flagged, or real problems could be missed.

## 🧩 Novelty

The original model is given each person's age and sex along with their voice features. In this dataset, most healthy women are young and most women with disorders are older, so I compare the full model with one that sees only age.

| Women | Healthy | Disordered |
|---|---|---|
| 18-39 | 371 | 156 |
| 40-54 | 23 | 185 |
| 55+ | 21 | 200 |

## 🧠 Methodology

**Data:** 948 recordings of women saying /a/ at normal pitch, from the [Saarbrücken Voice Database](https://zenodo.org/records/16874898). I followed the paper's rules for leaving out corrupted files, minors, singer categories and repeat recordings. Those rules select 956 recordings (counted in the table above), but 8 were not in the public download.

**Features:** pitch, pitch difference, jitter, shimmer, harmonics-to-noise ratio, formants, MFCCs, LFCCs and other spectral measures, using the authors' code.

### Architecture: Specific model used

Support vector machine with an RBF kernel (C = 100, gamma = 0.005), after balancing the classes with SMOTE and scaling. This is the paper's best RBF SVM setup for women. The age-only model is a single cutoff on age.

### Evaluation

10-fold cross-validation, repeated 10 times (the paper repeats it 100 times).

### Metrics

| Model | Balanced accuracy | Disorders caught | Healthy cleared | MCC |
|---|---|---|---|---|
| Paper's reported result | 0.853 | 0.846 | 0.859 | 0.703 |
| My re-implementation | 0.852 | 0.844 | 0.860 | 0.702 |
| Age only, no audio | 0.853 | 0.908 | 0.799 | 0.717 |

![Results](results_implementation1.png)

**What this shows:** My version closely matches the paper's result. A model that never hears the voice and only knows age does just as well, so this dataset's accuracy can't show on its own that the detector is picking up voice disorders rather than age. It doesn't prove the paper's model ignores the voice, which is what Implementation 2 will test.

### Additional Methodology

I ran only the paper's best RBF SVM setup for women, not its full search over thousands of combinations. A few women have both a healthy and a disordered recording, so the same person can appear in both training and test data, as in the original code.

## 🌍 Impact

A detector that leans on age may look accurate overall and still be unreliable for older women. Finding that out early matters before these tools are used for screening.

### Future Work

- Remove age from the model and compare errors by age group (Implementation 2)
- Run the same comparison in men to help separate aging from hormones
- Test real hormone information. Age is only a rough stand-in for menopause here
