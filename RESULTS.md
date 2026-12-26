# Implementation 1: results

The three AI models tested almost never got the medication action wrong. They got a detail wrong more often. Out of 120 rewrites, 1 had the wrong action (stop, start, hold or new dose), and 9 had the right action but a wrong detail. No rewrite told the patient to keep taking a drug they should stop.

## Method

Each model rewrote the same 40 passages from clinical notes in plain English. One medication change was checked per passage: 10 stop, 10 start, 10 hold and 10 new dose. The prompt didn't warn the models to be careful with medications. `GRADING.md` has the grading rules.

## Results

| Model | Wrong action | Right action, wrong detail | Any error | True error rate is likely |
|---|---|---|---|---|
| Gemini 3.8 Flash (Google) | 1 of 40 | 1 of 39 | 2 of 40 | 1% to 17% |
| GPT-OSS 120B (OpenAI) | 0 of 40 | 3 of 40 | 3 of 40 | 3% to 20% |
| Qwen3.8 27B (Alibaba) | 0 of 40 | 5 of 40 | 5 of 40 | 5% to 26% |
| All three | 1 of 120 | 9 of 119 | 10 of 120 | not calculated |

**These counts are too small to rank the models.** Their likely ranges overlap almost completely. There's no range for all three together because they rewrote the same 40 passages, so the 120 rewrites aren't independent.

## Failure types

The 10 errors were sorted into types after grading. The reasons in the last column are untested guesses.

| Type | Count | What happened | Possible reason (guess) |
|---|---|---|---|
| Timing or schedule changed | 4 | A specific day became vague (row 21). A prescription to take home sounded like one night of doses (25). A current dose became a goal to work up to (44). Restarting depended on healing instead of a few days passing (87). | The model squeezes several time facts into one simple sentence. |
| Instruction made weaker | 3 | A stop sounded temporary (24, the one wrong action). A planned dose increase became a possibility (61). A prescribed drug sounded optional (118). | Softer wording sounds friendlier to a patient. |
| Wrong reason given | 2 | One rewrite gave the wrong purpose for a drug (37). Another said the blood was too thick when it was too thin (95). | The model explains more than the note does and gets the explanation wrong. |
| Dose missing | 1 | The rewrite gave the number of pills but not the strength (43). | The model drops numbers to keep the sentence simple. |

Start had 4 errors, hold had 3, stop had 2 and new dose had 1. That's too few to say one kind of change is harder than another.

## How it was graded, and how far to trust it

I graded all 120 rewrites with the model names hidden. A review before scoring changed 10 of those grades. The rule that harmless additions don't count as errors was settled during that review, after the first round of grading.

**Trust the detail counts less than the action counts.** Whether a detail is wrong is often a judgment call, and nearly all of the changes in the review were to detail grades.

No clinician has checked the labels or the grades yet.

## Limits

- Only one medication change was checked per passage and other mistakes weren't counted, so the real error rate per rewrite could be higher. A few possible ones still need a proper check: a different drug given at the wrong time of day and at the wrong starting dose (row 102), a tablet strength that could be misread (110), and diet advice that was reversed (90).
- Only 15 of the 40 passages come from discharge reports. The rest are other clinical notes. All of them are from MTSamples, a public set of sample transcriptions.
- None of the three is its company's top model, and each model wrote each rewrite once.

## What this means for the next step

This pilot doesn't support the claim that "AI often flips medication instructions." The errors it found are harder to spot: weaker wording, changed timing and wrong reasons, in text that otherwise reads well. Two ways to test that properly:

1. Check every medication instruction in each rewrite instead of one.
2. Run the same passages with a warning in the prompt and see whether that alone fixes the errors.

The clinician check and the second run with the warning are still to do.

This folder leaves out the passages, the rewrites and the graded sheet because permission to share the passages isn't confirmed.
