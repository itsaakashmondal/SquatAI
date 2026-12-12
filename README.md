# SquatAI — local squat analysis prototype

Upload a side-view barbell squat video, track estimated body landmarks and plate centers, identify candidate repetitions, and receive reference-grounded feedback. This is an experimental hiring-assignment prototype, not a safety certification.

## Run on Windows (64-bit Python 3.12)
1. Download this repository using Code → Download ZIP and extract it.
2. Double-click `setup.bat` (internet required for free dependencies).
3. Double-click `check.bat` (36 automated tests expected).
4. Double-click `launch.bat`; open http://127.0.0.1:8501 if needed. Keep the terminal open.
5. Upload MP4/MOV/AVI, choose lift type honestly, and click Analyze squat. Select a repetition, expand findings and export reports. Stop with Ctrl+C in the terminal.

No accounts, API keys, environment variables or paid services required. Local launch is the delivery method: cloud hosting has not been tested and video inference needs compatible dependencies and CPU resources. The local URL is not a public URL.

## Recording requirements
Stationary side view, whole lifter, feet and bar visible; up to 100 MB, 60 seconds, 3600 frames and 4K pixel area. Prefer constant frame rate MP4. Video processing is local; temporary files are removed after processing, results retained in session memory. Annotated video is silent. Original and annotated players are independent, not synchronized.

## Architecture
`app.py` → `pipeline.py` → MediaPipe pose (`pose_tracker.py`, `video_processor.py`) → OpenCV movement/plate tracking (`movement.py`) and evidence checks (`evidence.py`) → deterministic skill interpreter (`assessment.py`, `skill_loader.py`) → strict validation (`finding_validator.py`) → readable feedback (`presentation.py`) and H.264 video. The original YAML and agent instructions live in `skill/`. The YAML is loaded at runtime; no runtime LLM is used. C09 intentionally emits no finding; 15 findings per rep. Measurement-only criteria do not invent thresholds.

## Verification and submission
See [build note](BUILD_REPORT.md), [AI usage](AI_USAGE.md), [evidence](evidence/README.md), and [walkthrough](WALKTHROUGH.md). The Stage 5.7.1 browser run on Windows completed on the user's sample, with two candidate reps, 91.5% side-view proxy, camera proxy passed, and 78.8% plate coverage. The final layout refinement is syntax-tested but needs a quick browser retest. No definitive real-video pass/fail verdict has been demonstrated. Real difficult-video QA remains outstanding. Historical notes in `documentation/` describe earlier checkpoints, not current status.
