# Andaaz Se: Turning Informal Cooking Videos into Reproducible Recipes

## 1. The Problem

Many cooking demonstrations, especially informal videos shared online, rely on intuition rather than precise measurements or structured instructions. Creators may say things like “add a little,” “cook until it looks right,” or switch between languages while explaining a process. For beginners, translating these demonstrations into a recipe they can reliably follow is difficult.

Existing recipe-generation approaches can miss important details because they rely heavily on either spoken instructions or visual information alone. A spoken ingredient may not be clearly visible, while an ingredient or technique visible in the video may never be explicitly mentioned.

This creates a gap between watching someone cook and being able to reproduce the dish independently.

## 2. What We Built

**Andaaz Se** converts informal cooking demonstration videos into structured, beginner-friendly recipes by combining speech and visual understanding.

Users upload a cooking video, which is stored in Amazon S3. The system extracts timestamped speech segments while preserving multilingual and Hinglish expressions. Selected video frames are also analysed to identify visible ingredients, quantities, utensils, and cooking context.

A Strands-based agent orchestrates the workflow, retrieving both the transcript and visual observations and reconciling them to generate a structured recipe containing ingredients, quantities, and grouped, timestamped cooking steps.

An important part of our approach is evidence awareness. Rather than treating every generated detail as certain, the system distinguishes between:

- **Speech and vision supported:** Both sources support the information.
- **Speech only:** The spoken instructions support it, but the visuals do not confirm it.
- **Vision only:** The information is visible in the video but is not explicitly stated in speech.
- **Uncertain:** Available evidence is insufficient or conflicting.

This helps prevent assumptions from being presented as confirmed facts and makes the generated instructions more transparent.

## 3. Demo Flow

The complete workflow demonstrated in Andaaz Se is:

1. **Video Upload:** The user uploads a cooking demonstration through the frontend.
2. **Storage and Transcription:** Amazon S3 stores the uploaded video, while Faster-Whisper generates timestamped speech segments.
3. **Visual Understanding:** Amazon Bedrock Nova Lite analyses selected video frames and produces structured visual observations.
4. **Agent Orchestration:** Strands Agents retrieves the transcript and visual observations, bringing both sources together to construct recipe information.
5. **Recipe Generation:** A structured recipe appears with ingredients, quantities, grouped cooking instructions, timestamps, and evidence classifications. The processing artifacts and final recipe are also persisted in S3.

## 4. Where AWS Fits

AWS forms the core infrastructure and intelligence layer of Andaaz Se. Rather than using AWS merely to host uploaded videos, the project uses AWS services for persistent storage, multimodal visual analysis, and agent-driven processing.

The architecture is designed around a workflow in which different components contribute distinct types of evidence before the final recipe is generated.

### Amazon S3 — Video and Processing Artifact Storage

Amazon S3 acts as the central storage layer for the application.

- Uploaded cooking videos are stored in an S3 bucket using presigned upload URLs, allowing the frontend to upload directly to S3 without routing the entire video through the backend.
- Each processing job has its own storage location.
- The system stores intermediate and final outputs, including `transcript.json`, `visual_observations.json`, and `recipe.json`.
- These stored artifacts preserve the results of individual processing stages and make the generated recipe traceable to its underlying inputs.

This separates video storage from application processing and provides persistent storage for the outputs generated throughout the workflow.

### Amazon Bedrock with Nova Lite — Visual Understanding

Amazon Bedrock provides the model inference layer for analysing cooking video frames.

Using the Nova Lite model, the application examines selected frames from the uploaded video and produces visual observations, such as:

- Ingredients visible in the frame.
- Approximate quantities or proportions when visually inferable.
- Cooking vessels and utensils.
- Observable cooking actions.

These observations complement the transcript. For example, when speech mentions adding an ingredient, visual observations can help confirm whether that ingredient is visible in the corresponding frame.

The observations are retained as structured data rather than being treated as an untraceable description of the entire video.

### Strands Agents — Multimodal Orchestration and Reasoning

Strands Agents provides the orchestration layer that brings together the transcript and visual observations.

The agent invokes tools to retrieve timestamped transcript segments and visual observations. It uses this combined evidence to construct recipe steps, associating ingredients with components, preserving chronological order, and classifying evidence as speech-only, vision-only, speech_supported, or uncertain.

This is particularly useful when spoken instructions and visual observations do not perfectly align. The system can retain uncertainty rather than automatically presenting every detail as fact.

### Bedrock and Strands Integration — From Evidence to Recipe

The integration of Strands Agents with Amazon Bedrock Nova Lite connects model-powered reasoning with the application’s processing tools.

The overall workflow is:

- Amazon S3 provides uploaded video storage and persistent artifact storage.
- The transcription component supplies timestamped speech.
- Bedrock Nova Lite supplies visual observations.
- Strands Agents orchestrates retrieval and reconciliation of both information sources.
- The resulting structured recipe is saved back to S3 and presented through the frontend.

This division of responsibilities makes AWS an active part of the application’s intelligence and processing architecture, rather than simply a storage destination.

### Why This Architecture Matters

The key architectural decision is to keep speech recognition, visual observation, and recipe generation as distinct but connected stages.

This makes the system easier to extend. For example, transcription could be migrated to Amazon Transcribe when permissions are available, visual analysis could be expanded to cover more frames, and job-state management could be moved to a persistent service.

Ultimately, AWS enables Andaaz Se to move from an uploaded cooking video to a stored, visually informed, evidence-aware recipe through a coordinated processing pipeline.

## 5. Limitations and Current Scope

We believe in being transparent about the current implementation:

- **Speech Transcription:** Amazon Transcribe access was restricted by an AWS Organizations Service Control Policy (SCP). We therefore use Faster-Whisper locally for transcription. The resulting transcript is integrated into the AWS-backed processing workflow.
- **Job Persistence:** Job status is currently maintained in backend memory. Consequently, active job state can be lost if the backend restarts. Generated processing artifacts are separately persisted in S3.
- **Visual Coverage:** Bedrock analyses selected frames rather than continuously understanding every frame of the video. Visual observations therefore represent sampled evidence, not exhaustive video interpretation.
- **Quantity Estimation:** Quantities that cannot be established from speech or visual evidence are treated as uncertain rather than presented as exact measurements.

These are current implementation constraints and areas for further development.

## 6. Conclusion

Andaaz Se aims to make informal cooking knowledge more accessible and reproducible. By combining speech transcription, visual understanding, and evidence-aware agent orchestration, it goes beyond simply generating a recipe from a video: it connects cooking instructions to the evidence available in the original demonstration.

Through Amazon S3, Amazon Bedrock, and Strands Agents, the project demonstrates how cloud infrastructure and multimodal AI can work together to transform unstructured real-world content into useful, structured information.

Our goal is simple: to help beginners move from watching someone cook to confidently understanding and recreating the dish themselves.