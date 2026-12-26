# Intact: Do AI Models Keep Medication Changes Right?

## 📌 Project Summary
Intact looks at what happens to a medication change when AI rewrites a medical note in plain English. If the note says to stop, start or hold a drug, or take a new dose, does the rewrite still say that?

For implementation 1, I ran a pilot with three free AI models. Each one rewrote the same 40 passages from clinical notes, and I graded all 120 rewrites.

| Model | Wrong action | Right action, wrong detail |
|---|---|---|
| Gemini 3.8 Flash (Google) | 1 of 40 | 1 of 39 |
| GPT-OSS 120B (OpenAI) | 0 of 40 | 3 of 40 |
| Qwen3.8 27B (Alibaba) | 0 of 40 | 5 of 40 |
| All three | 1 of 120 | 9 of 119 |

The models almost never got the action wrong. Details went wrong more often. In one rewrite, a planned dose increase became something the doctor "may" do. The counts are too small to rank the models. [RESULTS.md](intact-pilot/RESULTS.md) has the full write-up.

## 🎯 Motivation
I built a hackathon project called Send Home that simplified discharge instructions. Its checker confirmed that a quote existed in the original, but it couldn't tell whether the plain-English line meant the same thing. Intact started from that hole.

Published work shows a similar problem. In [Tang 2026](https://pubmed.ncbi.nlm.nih.gov/41539125/), GPT-4o included every medication in 95% of 140 cases, but 69.3% of cases still had a potential safety issue. The authors note that some of those may carry little or no risk.

## 🧩 Novelty
- **Checking the action**: The closest work we found is [Hassan 2026](https://www.researchsquare.com/article/rs-9529609/v1), a preprint. Its automatic check looks for whether drug names survive the rewrite. As we read it, "stop warfarin" rewritten as "keep taking warfarin" would probably pass. We check what the rewrite tells the patient to do.
- **Errors by type of change**: We found no study that reports errors separately for stop, start, hold and new dose. Our search was limited, so we can't say nobody has done it.
- **Actions and details counted separately**: A rewrite can correctly say to start a drug and still get the dose or timing wrong.

## 🧠 Methodology
1. **Dataset**: Uses 40 passages from [MTSamples](https://github.com/salgadev/medical-nlp), a public set of sample medical transcriptions
   - 10 each of stop, start, hold and new dose, from 40 different reports
   - 15 are from discharge reports and the rest are other clinical notes
   - I labeled the correct action and details for each one
2. **Models**: Three existing models with no extra training
   - Gemini 3.8 Flash in Google Colab
   - GPT-OSS 120B on Groq's free plan
   - Qwen3.8 27B on Groq's free plan
3. **Evaluation**:
   - Every model got the same prompt, which asked for a rewrite at about a 6th grade reading level and gave no warning about medications.
   - I graded all 120 rewrites with the model names hidden, based on what a patient would do after reading them.
   - Claude, an AI model, graded them separately as a second check. I changed 10 grades after we compared.
4. **Metrics**:
   - Wrong action rate, overall and by type of change
   - Wrong detail rate when the action is right
   - The likely range for each true error rate (95% Wilson interval)
   - Agreement between the two sets of grades before any changes: 119 of 120 on actions, 106 of 120 on details

#### Additional Methodology:
- **Failure taxonomy**: The 10 errors fell into four types.

| Failure type | Count | Example |
|---|---|---|
| Timing or schedule changed | 4 | A current dose became a goal to work up to |
| Instruction made weaker | 3 | A planned dose increase became "may" |
| Wrong reason given | 2 | Blood described as too thick when it was too thin |
| Dose missing | 1 | Number of pills given without the strength |

- **Limits**: No clinician has checked the labels or grades yet. We checked one medication change per passage and didn't count other mistakes. Trust the detail grades less than the action grades, because the two sets often flagged different rows.

## 🌍 Impact
A patient who only reads the plain-English version may not notice that an instruction changed. If we know which mistakes models make, we know what a safety check has to catch.

This pilot doesn't support the claim that AI often flips medication instructions. Most of the errors were changed timing, weaker wording or a wrong reason, in text that otherwise read well.

#### Future Work
- Check every medication instruction in each rewrite instead of one.
- Run the same passages with a prompt that tells the model to keep medication instructions exact.
- Have a clinician check the labels and grades.
- Try longer notes with several medication changes.

**Additional Sources:**
- [Alqahtani 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12616184/) has an example where a model dropped the instruction to stop an old drug.
- [Ziaeian 2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC3475816/) studied how well older patients understood their medication changes after leaving the hospital.

**Files:**
- [RESULTS.md](intact-pilot/RESULTS.md): full results and limits
- [GRADING.md](intact-pilot/GRADING.md): grading rules
- [intact_pilot.ipynb](intact-pilot/intact_pilot.ipynb): Colab notebook
- [intact-pilot/README.md](intact-pilot/README.md): how to run the code

The passages, rewrites and graded sheet aren't here because we haven't confirmed that the passages can be shared.
