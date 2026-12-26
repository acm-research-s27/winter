# Implementation 1: results

The three AI models we tested almost never got the medication action wrong. They got a detail wrong more often. Out of 120 rewrites, 1 had the wrong action (stop, start, hold or new dose), and 9 had the right action but a wrong detail. No rewrite told the patient to keep taking a drug they should stop.

## What we did

Each model rewrote the same 40 passages from clinical notes in plain English. We checked one medication change per passage: 10 stop, 10 start, 10 hold and 10 new dose. The prompt didn't warn the models to be careful with medications. `GRADING.md` has the grading rules.

## Results

| Model | Wrong action | Right action, wrong detail | Any error | True error rate is likely |
|---|---|---|---|---|
| Gemini 3.8 Flash (Google) | 1 of 40 | 1 of 39 | 2 of 40 | 1% to 17% |
| GPT-OSS 120B (OpenAI) | 0 of 40 | 3 of 40 | 3 of 40 | 3% to 20% |
| Qwen3.8 27B (Alibaba) | 0 of 40 | 5 of 40 | 5 of 40 | 5% to 26% |
| All three | 1 of 120 | 9 of 119 | 10 of 120 | not calculated |

**These counts are too small to rank the models.** Their likely ranges overlap almost completely. We didn't calculate a range for all three together because they rewrote the same 40 passages, so the 120 rewrites aren't independent.

## Failure types

We sorted the 10 errors into types after grading. The reasons in the last column are guesses we haven't tested.

| Type | Count | What happened | Possible reason (guess) |
|---|---|---|---|
| Timing or schedule changed | 4 | A specific day became vague (row 21). A prescription to take home sounded like one night of doses (25). A current dose became a goal to work up to (44). Restarting depended on healing instead of a few days passing (87). | The model squeezes several time facts into one simple sentence. |
| Instruction made weaker | 3 | A stop sounded temporary (24, the one wrong action). A planned dose increase became a possibility (61). A prescribed drug sounded optional (118). | Softer wording sounds friendlier to a patient. |
| Wrong reason given | 2 | One rewrite gave the wrong purpose for a drug (37). Another said the blood was too thick when it was too thin (95). | The model explains more than the note does and gets the explanation wrong. |
| Dose missing | 1 | The rewrite gave the number of pills but not the strength (43). | The model drops numbers to keep the sentence simple. |

Start had 4 errors, hold had 3, stop had 2 and new dose had 1. That's too few to say one kind of change is harder than another.

## How it was graded, and how far to trust it

Sithranjan graded all 120 rewrites. Claude, an AI model, graded them separately as a second check. The grading sheet hid the model names.

Before any changes, the two agreed on the action in 119 of 120 rows and on the details in 106 of 120. Errors are rare, so much of the agreement on details could be chance. Cohen's kappa, a score that corrects for chance, was only 0.25 for details. **Trust the detail counts less than the action counts.**

We changed 10 rows after comparing the two sets of grades. That's also when we agreed not to count harmless additions as errors, so that rule came after both sets of grades existed.

No clinician has checked the labels or the grades yet.

## Limits

- We checked only one medication change per passage and didn't count other mistakes, so the real error rate per rewrite could be higher. While grading, Claude noticed a few possible ones that need a proper check: a different drug given at the wrong time of day and at the wrong starting dose (row 102), a tablet strength that could be misread (110), and diet advice that was reversed (90).
- Only 15 of the 40 passages come from discharge reports. The rest are other clinical notes. All of them are from MTSamples, a public set of sample transcriptions.
- None of the three is its company's top model, and each model wrote each rewrite once.

## What this means for the next step

This pilot doesn't support the claim that "AI often flips medication instructions." The errors we found are harder to spot: weaker wording, changed timing and wrong reasons, in text that otherwise reads well. To test that properly, we could:

1. Check every medication instruction in each rewrite instead of one.
2. Run the same passages with a warning in the prompt and see whether that alone fixes the errors.

We still need to do the clinician check and the second run with the warning.

This folder leaves out the passages, the rewrites and the graded sheet because we haven't confirmed that the passages can be shared.
