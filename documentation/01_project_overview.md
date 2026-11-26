# 01. Project overview

## Summary
When the Camera Lies is a **reliability and diagnostic layer** for camera-based AI systems (for example a camera that feeds an object detector). It watches the system, finds problems, groups them into incidents, explains each one in a short report, and checks that the problem is really gone.

## Motivation
Camera AI systems fail quietly. A camera freezes, the picture gets dark or blurry, the detector crashes, or the computer runs out of CPU. The dashboard may still look "green" while the AI sees nothing useful. People then waste time asking "is it the camera, the network, the model or the machine?"

## Problem statement
Given a live or recorded camera stream and an AI detector, how can we tell, quickly and honestly, **what is broken, how sure we are, and what to check next**, without pretending to know whether the AI's answers are correct?

## Proposed solution
Three questions are kept separate:

1. Is the **infrastructure** working? (stream, inference service, machine)
2. Is the **input** suitable? (image brightness and sharpness)
3. Are the **predictions** correct? (**not measured**; the system says "not evaluated")

The system measures questions 1 and 2, turns symptoms into incidents, writes rule-based reports with stated uncertainty, and tests itself by injecting simulated faults.

## Objectives
- Detect stream faults, bad image quality, inference failures and resource pressure.
- Group many symptoms into one incident with a clear lifecycle.
- Explain each incident: facts, likely cause, alternatives, missing evidence, next test.
- Verify recovery before closing an incident.
- Measure its own detection speed and false alarms with fault injection.
- Never present simulated, synthetic or leaked-data results as real-world proof.

## Status
A working, tested prototype. It has not been validated on a real RTSP camera. See [11 Limitations](11_limitations.md).
