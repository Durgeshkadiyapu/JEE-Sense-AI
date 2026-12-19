from pathlib import Path
import pytest

from sense_ai.domain.math.detection.mfd import DetectionBox, match_boxes


def test_mfd_matching_is_one_to_one():
    mfd = [DetectionBox(1, (10, 10, 50, 30), .9), DetectionBox(1, (100, 10, 140, 30), .8)]
    native = [DetectionBox(1, (11, 11, 49, 29), None), DetectionBox(1, (101, 11, 139, 29), None)]
    matches = match_boxes(mfd, native, iou_threshold=.5)
    assert len(matches) == 2
    assert {m.mfd_index for m in matches} == {0, 1}
    assert {m.native_index for m in matches} == {0, 1}


def test_mfd_matching_rejects_distant_boxes():
    mfd = [DetectionBox(1, (10, 10, 50, 30), .9)]
    native = [DetectionBox(1, (100, 100, 140, 120), None)]
    assert match_boxes(mfd, native, iou_threshold=.1) == ()
