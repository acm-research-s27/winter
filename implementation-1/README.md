![ACM Research Banner Light](https://github.com/ACM-Research/paperImplementations/assets/108421238/467a89e3-72db-41d7-9a25-51d2c589bfd9)

# Spring 2027 Paper Implementations

---

# Language-Guided Semantic Segmentation of Martian Surface Terrain

## 📌 Project Summary
This research is a study expanding on previous work on using foundational models for terrain segmentaion on mars. The project explores whether training vision foundation models  on better, more detailed, captions can improve the detection of diverse martian terrain. 

**Does fine-tuning CLIP on detailed captions, compared with simple labels, improve text-prompted segmentation of Martian sand and bedrock, and if so, does any improvement carry over to a terrain feature never named in training?**

## 🎯 Motivation

Communication delay is a huge issue with Mars rovers, with one way communications taking upto 22 minutes. In this case, it is imperative to find an easy way for hazard detection. 

Although today's rovers have a strong understanding of fundamental terrain features, they lack deep expertise. For example, In the Perserverance Rover, there was 75 m stretch where existing Visual Odometry algorithms failed to identify certain features inducing slipage accounting for 42% of all Visual Odometry failures seen during the mission[1]

Image based segmentation models do work, but they are not well equipped for handling the diversity of Mars terrain. Text based segmentation is the natural next step to offload the need to extensively train models once new images. New terrain rarely arrives with labels. A model that responds to text descriptions could, in principle, look for something new without first collecting pixel-level labels and retraining. CLIP supports zero-shot prediction from text, but has been reported to struggle on Martian terrain[2]. We study whether detailed captions can help close that gap.


## 🧩 Novelty
- **Applications of vision foundational models is relatively novel**: This is a new Approach To Existing Problem. Solutions for sand detection for sand detection have been applied, but because VLMs are relatively novel, their applications to terrain segemntation are less explored. 
- **Focus on Sand**: Furthermore, this study focuses on imporving detection of specific labels the models have been shown to not perform well on[2]
-**Caption Detail**: We change how detailed the training captions are while keeping images, model and training setup the same. Text-guided Martian segmentation already exists (e.g., MTSNet[3]), so this comparison is the intended contribution.

## 🧠 Methodology
1. **Dataset**: Uses the [hassanjbara/AI4MARS](https://huggingface.co/datasets/hassanjbara/AI4MARS) dataset of AI4MARS (origianlly provided by NASA, but presented on HuggingFace by Hassan Jbara)
2. **Architecture**: ClipSeg
   - Frozen CLIP backbone: It uses a pre-trained CLIP model (keeping CLIP's weights frozen) so it can leverage CLIP's shared text-and-image understanding across broad concepts.
   - Lightweight transformer decoder: CLIPSeg adds a relatively small, U-Net-style transformer decoder with skip connections from CLIP's visual encoder blocks, conditioned on your prompt via FiLM.
   - Segmentation mask output: It produces a spatial mask highlighting the regions in your target image that match the text or visual prompt.
3. **Evaluation**:
   - **Threshold selection:** Tried score thresholds for each prompt from 0.05 to 0.95 (steps of 0.05) on 25 images and kept the one with the highest IoU.
   - **Held-out reporting:** applied those thresholds, unchanged, to 45 separate images.
   - **Baseline:** compared each prompt with predicting its class at every pixel (threshold 0).
   - **Precision** = TP / (TP + FP) and Recall = TP / (TP + FN)
4. **Metrics**:
   - Intersection over Union
   - IoU = TP / (TP + FP + FN)
   - Used to measure how accurately the pixel mask overlaps the ground-truth annotation form teh AI4mars dataset. 

5. **Additional Methodology: Experimental Setup**
1) Looked at the dataset to make sure we understand its labels + we only use stuff that has a label and mask
2) Drew 50 images with at least 5% sand and 20 with no sand, which lets us measure false alarms as well as hits. Each image has a different sol (mars day it was taken on) and location and at least 20% scoreable pixels. They were split into 25 threshold and 45 reporting.
3) Ran a text based segmentation model, CLIPSeg, to see how it perofrms. We input an image and a text prompt, and it outputs a grid of scores for each prompt. The scores aren't true probabilities.
4) Picked one threshold per prompt, the one with the best IoU on the 25 threshold images.
5) Ran the model on all 45 reporting images, and then we used that threshold to determine what the model thinks that area is. Then we compared those predictions with the true masks using precision, recall and IoU, against threshold being 0 (ie everything is flagged as tah class-- a bare minimum baseline)

**Note: table with specific IoU results in repo. If you try running the code, beware some of the contents of the files  have been reorganized so file paths may need fixing**


## Limitations
- Small pilot (45 reporting images), with no error bars
- Sample deliberately balanced for sand, so scores don't reflect all Curiosity images
- Grayscale images, while CLIPSeg expects three channels
- Crowdsourced labels may contain errors
- The best sand thresholds fell at the low edge of the tested range

## 🌍 Impact
What is the impact of your research project?

This project tests whether more detailed captions help a text-based model recognize Martian sand and bedrock. A positive or negative result would guide later work on describing terrain hazards in plain language. It is an exploratory step, not a system ready for use on a rover.

#### Future Work
The pilot above does no training. The next phase will:
- Build simple and detailed captions from AI4Mars masks, and hand-check a sample.
- Main idea is to extend to unseen terrain types (ie rippled vs. smooth sand)
   - Conisdering using transfer learning with soil images from earth to mars, but haven't reserched to back this up yet. Also, technically, ClipSeg already does this so need to evaluate where the gap is coming from to give more detailed trainning captions. 
- Fine-tune CLIP with LoRA on each caption type. This differs from the pilot, where CLIP stays frozen.
- Choose how to turn the fine-tuned model into masks (MaskCLIP-style, or reusing the CLIPSeg decoder).
- Track soil as well as sand and bedrock, to catch errors that simply move between classes.
- Repeat runs with different random seeds.
- Use a small DINOv2 segmenter as an image-only reference.
- Establish with other models like SigLip


**Additional Sources:**
[1]https://robotics.jpl.nasa.gov/media/documents/2026_RO_AAS_final.pdf#page=7.15
[2]https://dspace.lib.cranfield.ac.uk/server/api/core/bitstreams/e81bb730-8bef-4e74-84ab-dca0a9eb799a/content#page=4.10 (this one is kinda long, the sections I focused on were section 4.1, 4.2, 4.3, 6.1, 3.7)
[3]https://dl.acm.org/doi/10.1145/3664647.3681430 
