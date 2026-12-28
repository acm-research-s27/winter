![ACM Research Banner Light](https://github.com/ACM-Research/paperImplementations/assets/108421238/467a89e3-72db-41d7-9a25-51d2c589bfd9)

# CLADE: Lineage-Robust Prediction of Antibiotic Resistance

**Implementation 1** — a gene-content baseline for *Klebsiella pneumoniae*, tested two ways: the usual way, and a harder way that holds back whole bacterial lineages.

## 📌 Project Summary

Read a bacterium's DNA, predict which antibiotics will work, and you skip the two or three days a lab culture takes. In an infection those days cost something. Models that do this already exist and they report high accuracy.

What that accuracy measures is the problem. *K. pneumoniae* is dominated by a few clones that have spread worldwide. Split the data randomly and near-identical genomes land on both sides. A model can score well by recognising which family a genome came from, without learning anything about resistance. Hand it a lineage it hasn't seen and there's nothing underneath.

This implementation builds the dataset, reimplements a standard baseline, and measures how much accuracy vanishes once whole lineages are withheld. No new method. The point is the baseline and the size of the gap.

## 🎯 Motivation

The reference point is **ALPAR** (Yurtseven, Joeres and Kalinina, *Bioinformatics* 2026;42(8)), which won the 2024 CAMDA AMR Prediction Challenge and placed third in 2025. It reports a strain-weighted average MCC of 0.726 against 0.563 for AMRFinderPlus across 80 bacteria–antibiotic pairs, and *K. pneumoniae* shows up in both CAMDA sets it was built against.

I picked it as much for what it leaves out. ALPAR takes clonal bias seriously in two places. It penalises variants sitting on a single branch of the phylogeny, and it splits data so testing happens across distinct clades. What it never does is report how any individual lineage performed, and its models train on average loss like everyone else's. So lineage shapes how the data gets divided and how features get scored, but never touches what the model is trying to minimise. That gap is where CLADE lives.

Two things to be upfront about.

**This is not a code-for-code reproduction.** I didn't work from ALPAR's implementation. ALPAR isn't really one program; it drives Snippy, Prokka, Panaroo and pyseer over raw genome assemblies, and I didn't have those assemblies, only BV-BRC's precomputed gene calls. Their code is public and Conda-installable at [github.com/kalininalab/ALPAR](https://github.com/kalininalab/ALPAR), and running it properly is Implementation 2.

**ALPAR also isn't a gene-content method.** SNP calling sits at its core, with gene presence/absence as a secondary feature class. What I built reimplements one arm, not the pipeline.

## 🧩 Novelty

- **What CLADE proposes**: Train on the worst lineage instead of the average, and report worst-lineage performance as the headline number.
- **Already done, not claimed here**: Measuring the gap is established work. Lees et al. (2020) reweight samples to handle population structure, though their term is *sequence reweighting* and it runs the opposite way — they *downweight* over-represented lineages, where a worst-group objective *upweights* the ones the model handles worst. That contrast is the argument, not a footnote.
- **Also already done**: Feature weighting for lineage dependency in *M. tuberculosis* (Billows et al. 2023), and the idea of lineage effects itself (Earle et al. 2016).
- **Closest precedent for the method**: ARMD-Predict applies group DRO to hospital records using site as the group and finds it doesn't beat pooling. Read carefully before leaning on it either way: that result is a median across 24 cells at a single hospital, not a headline finding, and hospital sites are administrative groupings where lineages are evolutionary ones.
- **Why *K. pneumoniae***: Most lineage-robustness work sits in *S. aureus* and *M. tuberculosis*, so this adds a species where the question is relatively untouched. Carbapenem resistance here travels on plasmids that move between unrelated bacteria, so resistance can genuinely be separated from ancestry. This is not a claim the problem is solved elsewhere — that literature is about a month old, the two papers in it disagree, and Billows et al. never ran a held-out-lineage evaluation at all.
- **Honest limit on the contribution**: Nobody publishes a worst-lineage figure, so CLADE has no number to beat. It introduces the metric.

## 🧠 Methodology

1. **Dataset**: [BV-BRC](https://www.bv-brc.org) API, with MLST sequence type standing in for lineage. Only results from an actual laboratory test were used. Of 2,112,915 *K. pneumoniae* resistance records, just 170,560 are lab-tested, about 8% — the rest are computational predictions, and training on those teaches you to imitate another model instead of reality. Intermediate and blank phenotypes dropped. Features are CARD and NDARO resistance gene calls; PATRIC rows were left out because they're core efflux systems found in almost every genome, carrying no signal worth having.

   | Stage | Gentamicin | Meropenem |
   |---|---|---|
   | Lab-tested records | 9,920 | 10,746 |
   | Genomes with a usable label | 6,697 | 6,286 |
   | ...that also have gene annotations | **4,601** | **4,217** |

   Most of the loss is annotation coverage: roughly 31% of labelled genomes have no gene calls in BV-BRC at all.

2. **Architecture**: Two standard baselines, deliberately simple.
   - L2 logistic regression, class-weighted for the resistant/susceptible skew
   - Histogram gradient boosting
   - Features are 440 binary gene presence/absence columns (gentamicin), 9% dense

3. **Evaluation**: Identical features and settings scored under two splits, so any difference comes from lineage structure and nothing else.
   - **Random split**: stratified 5-fold, lineage ignored — what the literature usually reports
   - **Leave-one-lineage-out**: hold out one entire sequence type, train on the rest
   - Small and single-class lineages stay in training but are never scored, since removing them would change the training distribution and confound the comparison

4. **Metrics**: Macro-F1, MCC, AUROC and balanced accuracy, each reported as both mean-across-folds and **worst fold**. The mean is what papers publish; the worst is what a clinician facing an unfamiliar lineage actually experiences.

#### Additional Methodology

**Three things will bite anyone repeating this.** BV-BRC writes the same sequence type two different ways, `MLST.klebsiella.11` and `MLST.Klebsiella_pneumoniae.11`, so if you don't merge them the largest lineage quietly becomes two smaller ones. It writes `-` for untypeable isolates, and treating that as a lineage invents a fold made of unrelated genomes — that happened on my first run and scored suspiciously well before I caught it. Filter values containing spaces have to be quoted and percent-encoded or the API returns zero rows without an error, which is why I cross-checked every count against a facet count.

**One note on the dataset.** The project plan makes NCBI Pathogen Detection primary, with PDS SNP-clusters as the lineage grouping and MLST as the fallback. I used the fallback, because NCBI wasn't reachable from where I was working. PDS clusters are finer-grained and would probably yield more usable lineages, which as the results show is the binding constraint, at the cost of thinner label coverage. Testing that tradeoff is the first job for Implementation 2.

## 📊 Results

**Feasibility.** A lineage can only serve as a test fold if it holds enough resistant *and* susceptible genomes. All one or the other, and a model that guesses the same answer every time scores perfectly while you learn nothing.

| Antibiotic | Genomes | Lineages | ≥25 of each | ≥50 of each |
|---|---|---|---|---|
| Gentamicin | 4,601 | 704 | **8** | 6 |
| Meropenem | 4,217 | 672 | **4** | 3 |

The project's own bar was 8 to 10 lineages at 50 per class. Neither drug clears it. Leave-one-lineage-out is workable for gentamicin at the looser threshold and marginal for meropenem.

**The gap** (logistic regression shown; gradient boosting behaves the same):

| Antibiotic | Split | Folds | Mean macro-F1 | Worst macro-F1 | Worst AUROC |
|---|---|---|---|---|---|
| Gentamicin | random | 5 | 0.900 | 0.879 | 0.937 |
| Gentamicin | lineage held out | 8 | 0.774 | **0.508** | **0.545** |
| Meropenem | random | 5 | 0.926 | 0.913 | 0.964 |
| Meropenem | lineage held out | 4 | 0.842 | 0.797 | 0.797 |

Gentamicin falls from 0.900 to 0.774 once lineages are withheld. On the worst one, ST2096, it reaches 0.508 with an AUROC of 0.545, barely distinguishable from guessing. A published average of 0.90 is perfectly compatible with complete failure on a lineage a clinician might actually meet. That is what CLADE was built on, and now it has a number.

Meropenem holds up noticeably better, which fits the biology. Its resistance is mostly plasmid-borne, so it travels across lineages instead of tracking them. I'd hold that loosely. Meropenem has only 4 scoreable folds to gentamicin's 8, so some of the apparent robustness may be fewer chances to draw a bad one.

## ⚠️ Limitations

1. **Not enough folds.** Eight for gentamicin, four for meropenem, under the project's own bar. A worst-of-8 statistic is unstable, and there are no confidence intervals here yet.
2. **That 31% annotation loss.** If it isn't random with respect to lineage, it biases the comparison in a direction I can't measure.
3. **MLST is a coarse proxy for lineage.** A sequence type isn't a phylogeny. It may split real clades and merge distant ones.
4. **Nothing is tuned.** Library defaults throughout, so these are reference points rather than best achievable performance. The lineage-grouped tuning loop is written in `src/splits.py` but unused.
5. **Gene presence/absence only.** No copy number, no SNPs.
6. **One seed, one run.** No repeats, no significance testing.
7. **The proposal's "9,219 genomes" doesn't survive per-drug filtering.** It's 4,601 and 4,217. That needs a footnote.

## 🌍 Impact

Resistance predictors are moving toward the clinic, and the number that gets published is the average. This implementation shows the average can sit at 0.90 while the same model performs at chance on a real lineage. A patient carrying an under-represented clone is exactly the patient a lineage-blind model fails, and nothing in the reported metric would warn anyone.

The practical contribution is a metric worth reporting and the evidence that it moves. The secondary contribution is less comfortable and probably more useful: on the public lab-tested data, there are only eight *K. pneumoniae* lineages with enough of both phenotypes to evaluate this way. Anyone planning lineage-held-out work on this organism should know that before designing around it.

#### Future Work

- **Implementation 2**: Group DRO with lineage as the group, on gentamicin. The first question isn't the method though — it's whether PDS SNP-clusters give enough folds to detect an improvement at all. With eight, a change in the worst case could easily be noise.
- **Run ALPAR properly**: Conda-install it and feed it a small genome subset, for a real code-for-code comparison instead of a reimplemented arm.
- **Confidence intervals**: Bootstrap over folds, so worst-case claims come with uncertainty attached.
- **Clinical error categories**: Very major, major and minor discrepancy, per FDA AST systems guidance.

**Additional Sources:**
- Yurtseven A, Joeres R, Kalinina OV. ALPAR: automated learning pipeline for antimicrobial resistance. *Bioinformatics* 2026;42(8). [doi:10.1093/bioinformatics/btag545](https://doi.org/10.1093/bioinformatics/btag545)
- Yu Y, Wheeler NE, Barquist L. Biased sampling driven by bacterial population structure confounds machine learning prediction of antimicrobial resistance. *PLoS Biology* 2025;23(12):e3003539. [doi:10.1371/journal.pbio.3003539](https://doi.org/10.1371/journal.pbio.3003539)
- Fistarol BF, Gervasio JD, Szöllősi GJ. Gene copy-number features generalize better than SNPs for antimicrobial resistance prediction in *Staphylococcus aureus*. *npj Antimicrobials and Resistance* 2025;3:100. [doi:10.1038/s44259-025-00172-6](https://doi.org/10.1038/s44259-025-00172-6)
- Lees JA, et al. Improved prediction of bacterial genotype-phenotype associations using interpretable pangenome-spanning regressions. *mBio* 2020;11(4):e01344-20. [doi:10.1128/mBio.01344-20](https://doi.org/10.1128/mBio.01344-20)
- Billows N, et al. Feature weighted models to address lineage dependency in drug-resistance prediction from *Mycobacterium tuberculosis* genome sequences. *Bioinformatics* 2023;39(7). [doi:10.1093/bioinformatics/btad428](https://doi.org/10.1093/bioinformatics/btad428)
- Earle SG, et al. Identifying lineage effects when controlling for population structure improves power in bacterial association studies. *Nat Microbiol* 2016;1:16041. [doi:10.1038/nmicrobiol.2016.41](https://doi.org/10.1038/nmicrobiol.2016.41)
- Sagawa S, Koh PW, Hashimoto TB, Liang P. Distributionally robust neural networks for group shifts. *ICLR* 2020.
- Nateghi Haredasht F, et al. ARMD-Predict: multi-site machine learning to predict antibiotic resistance before culture results. arXiv:2610.32998 (2026).

---

### Running it

```bash
cd implementation-1
pip install -r requirements.txt
python src/build_dataset.py gentamicin meropenem
python src/train_baselines.py gentamicin meropenem
```

```
src/lineage.py          lineage naming and eligibility
src/splits.py           random + leave-one-lineage-out
src/evaluate.py         per-fold metrics, mean and worst
src/build_dataset.py    raw pulls -> feature matrix
src/train_baselines.py  both models, both splits -> gap table
results/                feasibility, lineage counts, gap tables, per-fold
```
