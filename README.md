![ACM Research Banner Light](https://github.com/ACM-Research/paperImplementations/assets/108421238/467a89e3-72db-41d7-9a25-51d2c589bfd9)

# Spring 2027 Paper Implementations
---

# NAAVControl: RLS-Based Anomaly Detection Stress-test for Autonomous Aerial Vehicles

## 📌 Project Summary
This project aims to re-implement and extend the application of the real-time anomaly detector from Keipour, Mousaei, and Scherer's "Automatic Real-time Anomaly Detection for Autonomous Aerial Vehicles" paper (ICRA 2019, Carnegie Mellon University).  The detector monitors pairs of signals on an aircraft that are correlated and fits an online ARX model to each pair with Recursive Least Squares (RLS). It flags a fault when the Z-score of the model's error prediction exceeds a given threshold. The original paper covers 22 real fixed-wing flights with eight types of abrupt actuator failures, reporting 88.23% precision and 86.36% accuracy. 

We first attempt to reproduce the detector algorithm in python using the ALFA dataset. We then will evaluate it on cases the original paper didn't test such as injected sensor faults, adn gradual faults. These will be scored at a controlled false-alarm rate and compared against a simple fixed-threshold baseline and a learned detector that uses machine learning.

## 🎯 Motivation
Because small aircraft have wieght and space constriants, these prevent small aircraft from carrying redundant hardware. Software-based fault detection often serves as thier priamy protection laryer, and a delated or missed detection elimated the chances of it being able to conduct an emergency recovery. While Recusrive Least Squares (RLS) offers a model-free apporach, in addition to requiring no prior training data, the esiting benchmarks that elvatuates it under narror condition. 

Continuous online adaption also introduces a potential blindspot, that is a slwoly deloping fault could be abosred into the updating model, as opposed ot being flagged as an anomoly. Our research's goal to to test the hypotehsis and benchmarks RLS against learned detectors, which may catch subtler faults at the cost of needing representative training data and risking poor transferablity across aircraft. Mapping out the exact failure boundaries of btoh apporahces allows for a clear, practical guide on for when a lightweight detector is sufficient and when it needs to be a learned complement.

## 🧩 Novelty
- **Untested fault classes**: While the original paper evaluates only abrupt actuator failures, we inject bias, linear drift, stuck-at, and increased-noise faults directly into the measured signals of real flights.
- **Controlled false-alarm evaluation**: Instead of relying on a single Z-score threshold of 4.5 like the paper, we sweep the threshold and measure detection rates and delays at a fixed false-alarm rate.
- **Head-to-head baselines**: Because the paper compares against other methods only qualitatively, we benchmark all detectors side-by-side on identical data against both a fixed-threshold residual detector and a learned detector.
- **Classical versus learned comparison**: We test whether a detector trained purely on fault-free flight data can match or outperform online RLS—including on unseen flights.


## 🧠 Methodology
1. **Dataset**: Uses the [ALFA (Airlab Failure and Anomaly)](https://theairlab.org/alfa-dataset/) dataset of autonomous flights with grount-truth fault times and types. This dataset also includes the paper's elevator, enginer rudder, and aileron failures. 
2. **Architecture**: RLS-based ARX anonomy detector, as mentioned in the original paper
   - **RLS detector (reproduction)**: Runs one ARX model per input-output signal pair to predict current outputs from past inputs and outputs (orders $n_a$ and $n_b$ are undocumented in the paper text, so we choose and document them).
    - **Estimation**: Updates parameters recursively via RLS (error term, gain, parameter update, and covariance update) with a model stability check.
    - **Detection**: Tracks prediction-error variance online using Welford's method and flags Z-scores above 4.5 only after model and variance stabilization (about 8 seconds in the paper).
    - **Signals**: Monitors commanded roll and pitch alongside roll and pitch error (measured minus commanded) at roughly 25 Hz.
   - **Learned detector (extension)**: Uses a compact autoencoder (LSTM or 1D-CNN) trained on fault-free flight segments, keeping model size small for limited data and flagging high reconstruction error windows. 
3. **Evaluation**:
   - **Reproduction**: Runs the RLS detector on ALFA flights and compares detection counts and delays against the paper's reported results.
   - **Injected faults**: Injects bias, multi-slope linear drift, stuck-at, and extra noise faults into measured signals across varying magnitudes and onset times.
   - **Baselines**: Benchmarks against a fixed-threshold residual detector on commanded-versus-measured error (calibrated on normal data) and the learned detector.
   - **Calibration**: Sets thresholds on fault-free data so detectors are evaluated at a matched false-alarm rate.
   - **Generalization**: Uses leave-one-flight-out cross-validation for trained models so samples from the same flight never span train and test splits.
4. **Metrics**:
   - Detection rate (recall) at a fixed false-alarm rate with 95% confidence intervals
   - Detection delay in seconds from fault onset
   - Precision and accuracy compared against the paper's reported values
   - Per-sample inference time for each method

#### Additional Methodology:
- **Cross-dataset cheching (stretch goal)**: Test whether injected faults can allow for the detection of real sensor anomolies in UAV-SEAD (A dataset that contains real PX4 flight logs). The aircraft and log formats can differ from those in the ALFA dataset, to the signal pairs woudl need ot be re-chosed in order to be tested.
- **Implementation order**: 1. the RLS reproduction 2. The injected-fault study and the learned detector are added in later implementations.

## 🌍 Impact
- This research gives UAV builders a clearer sense of when a lightweight, adaptive detector works well, such as for abrupt faults, and when it needs a complement, such as with slow drift or sensor faults. This research also also shows how a trained model stacks up against online estimation on small real-flight datasets in terms of accuracy, data needs, and generalization. Beyond aircraft, the same idea applies to any robot that relies on command-and-response signal pairs, like steering or wheel speed on a ground robot. To make testing those tradeoffs easier for others, we also provide a Python implementation with an open ALFA evaluation harness, removing the friction of working with the original C++ and ROS Kinetic setup. At the same time, because our experiments cover one dataset and one aircraft type, and injected faults only approximate real failures, we keep our claims grounded within those limits.

#### Future Work
- **Multi-input models**: Extend the system to model outputs driven by multiple signals at once, along with NARX models to handle nonlinear relationships, following suggestions from the original pape.
- **Automatic signal-pair selection**: Automate the discovery of correlated signal pairs instead of picking them by hand.
- **Excitation-aware estimation**: Pause online model updates whenever the incoming signals lack enough excitation to produce reliable estimates.occurring sensor anomalies, and test resistance to slow spoofing-style drift.
- **Real anomalies**:Validate the detector against naturally occurring sensor faults and evaluate how well it holds up against slow, spoofing-style drift.

#### Additional Sources:
- Keipour, A., Mousaei, M., Scherer, S. *Automatic Real-time Anomaly Detection for Autonomous Aerial Vehicles.* ICRA 2019.
- Keipour, A., Mousaei, M., Scherer, S. [*ALFA: A Dataset for UAV Fault and Anomaly Detection.*](https://arxiv.org/abs/1907.06268) IJRR, 2021.
- Kabaoglu, A., Sariel, S. [*UAV-SEAD: State Estimation Anomaly Dataset for UAVs.*](https://arxiv.org/abs/2602.13900) 2026.
- Ahmad, M. W., Akram, M. U. [*UAV sensor failures dataset: BASiC.*](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10831493/) Data in Brief, 2024.
