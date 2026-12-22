# Ember: When Do Ink-Detection Models Fail on Unseen Herculaneum Papyri, and Do They Know It?

## 📌 Project Summary
Ember looks at ink detection on 3D X-ray (CT) scans of carbonized Herculaneum papyrus. The scrolls were burned by Mount Vesuvius, so the ink is almost invisible in the scans. An ink-detection model does not read letters. It looks at every tiny pixel of a scan and decides "ink" or "no ink." Then scholars read the map it makes.

Our research question: **when do these models fail on papyri they have never seen, and do they know when they are failing?**

This repo is our **first implementation** (winter 2026). It has:
1. A replication of the Vesuvius Challenge ink-detection tutorial (a small 3D CNN tested on one held-out letter).
2. A 2.5D U-Net trained on two fragments and tested on a third fragment it never saw.
3. A first set of checks on why the model makes false alarms.

The failure taxonomy, confidence scores, and targeted improvements come next (see Future Work).

## 🎯 Motivation
The Herculaneum scrolls are the only library we have left from the Greco-Roman world. They were buried in 79 AD and are now so fragile that many cannot be opened. Machine learning can find their ink inside CT scans, but we saw something important while researching this: **the more hints and labels a model gets, the better it reads. When the ink is faint or labeled poorly, the model barely finds it.** Models also work well on the papyrus they trained on and struggle on new ones, and they never tell us how sure they are.

We want a model that can see better than the human eye and needs less help. Our purpose is to increase AI reliability and find the points where models fail on unseen papyri, so scholars know which letters to trust. Learning about our past is the key to a better future, and we can only retain that knowledge if we can trust what we read.

## 🧩 Novelty
- **Failure analysis, not just accuracy**: Most work builds a better ink detector. We ask *when* and *why* detectors fail on new papyri, then sort the failures into a taxonomy.
- **Confidence we can check**: We plan to give each prediction a confidence score (Monte Carlo dropout and ensembles) and test whether low confidence really points to mistakes. To our knowledge, this has not been tested for this task. This is our safeguard against hallucinated letters.
- **Whole-fragment testing**: We hold out entire fragments, not small boxes, so a result shows how the model does on a papyrus it has truly never seen.
- **Honest comparisons**: We always compare our model to a lazy guess, because a score only means something next to a baseline.

## 🧠 Methodology
The pipeline we are following is: **3D chunk of the scan → ink network → papyrological interpretation** (scholars reading the result). Our project focuses on the middle step, the ink network.

1. **Dataset**: [Vesuvius Challenge - Ink Detection](https://www.kaggle.com/competitions/vesuvius-challenge-ink-detection) (Kaggle, 2023). Each fragment has 65 CT slices, a mask showing where the papyrus is, and ink labels drawn from matching infrared photos. The competition's test folder is only dummy data, so we froze one training fragment as our own test set. We use 16 slices (slices 24 to 39). The data is not included in this repo because of the competition rules.

   | Fragment | Size in pixels (width × height) | Total pixels | Role |
   |---|---|---|---|
   | 1 | 6,330 × 8,181 | about 51.8 million | train (and tutorial replication) |
   | 2 | 9,506 × 14,830 | about 141.0 million | train |
   | 3 | 5,249 × 7,606 | about 39.9 million | **frozen test** |

   With 16 slices each, fragment 3 alone is about 639 million values for the model to look at.
   <img width="666" height="366" alt="Screenshot 2026-12-22 at 12 43 56 AM" src="https://github.com/user-attachments/assets/e9a61e34-6ab3-4f5d-9550-394cea0aca28" />

3. **Architecture**: Two models.
   - **Stage 1, the tutorial model**: a small 3D CNN. It looks at a 61 × 61 × 10 chunk (about 37,000 pixels in 3D) and decides if the center pixel is ink.
   - **Stage 2, the Ember baseline**: a 2.5D U-Net. It takes 256 × 256 pixel tiles (65,536 pixels each) with the 16 slices stacked as channels, and gives back an ink map for the whole tile. It has a dropout layer (turned off for now) so we can add Monte Carlo dropout later.
     - We train on tiles from fragments 1 and 2, and show the model ink-heavy tiles more often so it does not just learn "no ink."
     - The loss ignores pixels outside the papyrus.

4. **Evaluation**:
   - **Stage 1**: one held-out box (700 × 950 pixels, about 665,000 pixels) around the Greek letter rho ("P") on fragment 1. The model never trains inside the box.
   - **Stage 2**: the whole of fragment 3. We slide a 256 × 256 window across it, average the overlaps into one probability map, and score only pixels on the papyrus. The threshold is fixed at 0.5 and never tuned on the test fragment.
   - **Checks**: we tested whether simple features (brightness, distance to the fragment edge, local texture) explain the false alarms.
      <img width="427" height="436" alt="Screenshot 2026-12-22 at 12 40 41 AM" src="https://github.com/user-attachments/assets/5f58b3ca-63b6-428c-b7b8-de1fe60662aa" />


5. **Metrics**:
   - **Dice** (1.0 is a perfect match, 0 is none).
   - **Precision** (of what the model marked as ink, how much was ink) and **recall** (of the real ink, how much the model found).

#### Results

| Experiment | Model | Test region | Dice |
|---|---|---|---|
| Stage 1 | tutorial 3D CNN | box on fragment 1 | 0.697 |
| Stage 2 | 2.5D U-Net | whole fragment 3 | **0.407** |

On fragment 3, precision was **0.354** and recall was **0.478**.

The two rows should not be compared. The Stage 1 box is mostly ink and comes from the same fragment the model trained on, so it is an easy test. Stage 2 is harder and fairer. In both cases the model did better than a lazy guess of marking everything as ink.



<img width="877" height="398" alt="Screenshot 2026-12-22 at 12 38 00 AM" src="https://github.com/user-attachments/assets/27f53416-b2d4-4707-b493-0a809a095912" />


**What we see:** the model finds some real ink on a papyrus it has never seen, but it is far from clean. It fires in blobs and along edges, the letters in the labels are not clearly rebuilt, and faint grid lines from the sliding tiles show up in the map.

**Why the false alarms?** We checked brightness, distance to the edge, and local texture. None of them clearly explains the false alarms. There is a small sign the model fires a bit more near the edge while real ink sits a bit more toward the middle. These were simple checks, so other causes are still possible.

#### Additional Methodology
- **Hardware**: Kaggle notebook with a T4 GPU. Loading the data takes the longest, training takes about 10 minutes, and predicting a whole fragment takes under a minute.
- **Notebook**: `ember_baseline_unet.ipynb` 
- **Limitations**: one train/test split, one training run, short training (the loss was still going down), a fixed threshold, and no confidence scores yet. Fragment 3's labels may not cover all of its ink, so some "false alarms" might be real ink nobody labeled.

## 🌍 Impact
Scholars already mark uncertain letters with an underdot and record unreadable passages as traces instead of guessing. We want ink models to do the same thing: show which parts of a prediction to trust and which to doubt. If we know when and why models fail on new papyri, we can build ones that generalize, which matters because only a few fragments have good labels and the sealed scrolls have none. The bigger goal is the one the Vesuvius Challenge points to: the hidden library is no longer a question of *if* it can be read, but how quickly and how trustworthily we can return it to scholarship.

#### Future Work
- **Leave-one-fragment-out**: train on two fragments, test on the third, for all three combinations.
- **Longer training**, and compare against a strong public model.
- **Confidence scores**: Monte Carlo dropout and ensembles, then test whether low confidence marks real mistakes.
- **Failure taxonomy**: test causes like scan resolution (pixel size compared to ink thickness), slice depth, ink and papyrus condition, and label quality.
- **Targeted fixes**: re-measure on the frozen test fragment after each change.
- **Optional**: pretrain on Greek letter shapes (real vs. fake) and compare to the baseline; smooth out the tile-grid artifacts.

**Additional Sources:**
- [Vesuvius Challenge - Ink Detection (Kaggle)](https://www.kaggle.com/competitions/vesuvius-challenge-ink-detection) and its tutorial notebook
- [Vesuvius Challenge ink detection tutorial](https://scrollprize.org/tutorial5)
- Angelotti et al., [Ink Detection from Surface Topography of the Herculaneum Papyri](https://arxiv.org/abs/2603.27698)
- Angelotti et al., [Complete virtual unwrapping and reading of a rolled Herculaneum papyrus](https://arxiv.org/abs/2606.29085)
- Parsons et al., [EduceLab-Scrolls](https://arxiv.org/abs/2304.02084)<img width="887" height="443" alt="Screenshot 2026-12-22 at 12 37 08 AM" 
