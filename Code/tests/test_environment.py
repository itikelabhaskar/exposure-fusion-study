"""Guard the OpenCV functionality the proposal relies on.

If a dependency bump removes one of these, this fails before any experiment does.
"""

import cv2


def test_opencv_provides_what_the_proposal_uses():
    assert hasattr(cv2, "createMergeMertens"), "sanity reference for our Mertens"
    assert hasattr(cv2, "findTransformECC"), "ECC registration"
    assert hasattr(cv2, "SIFT_create"), "feature-based registration"
    assert hasattr(cv2, "pyrDown") and hasattr(cv2, "pyrUp"), "pyramid cross-check"
