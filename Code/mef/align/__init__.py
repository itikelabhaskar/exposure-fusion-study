"""Registration and the controlled-misalignment harness.

Registration wraps OpenCV (ECC and feature-based): configuration, not new code. The
harness applies seeded sub-pixel translations and small rotations to aligned static
stacks and records the ground-truth transform, so registration error is measurable.

May import: mef.data.
"""
