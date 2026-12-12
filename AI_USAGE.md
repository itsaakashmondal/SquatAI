# AI-assisted development

Claude generated the initial document-derived YAML, agent instructions, validator and example findings. ChatGPT assisted with architecture, implementation, tests, packaging and troubleshooting. The candidate ran Windows scripts, supplied actual video outputs and screenshots, and tested the browser flow. The original skill is retained and loaded by the deterministic assessment code; the instructions are implemented in code, not executed by a runtime language model.

Meaningful failure: Stage 5.7 browser upload returned “Invalid clip metadata” although the standalone scripts worked. The direct pipeline passed NumPy scalar metadata to a strict validator expecting native Python values. The fix reads the serialized movement JSON before assessment, preserving validation rather than relaxing it. A regression test was added. The candidate reran the browser application and confirmed successful analysis. Another issue: reference guidance could sound like an observed positive verdict; wording was separated from observations and evidence notes made more specific.

AI-generated code and test passes are not proof of anatomical accuracy. Candidate should explain the pipeline, evidence gates, source mapping and limitations during the walkthrough.
