from score import recall

from paperpilot.models import Chunk


def test_recall_needs_every_part_but_any_option():
    found = [Chunk(id=1, paper="A", page=2, text=""), Chunk(id=2, paper="B", page=10, text="")]
    assert recall("A:1;A:2", found) == 1
    assert recall("A:2 + B:10", found) == 1
    assert recall("A:2 + B:1", found) == 0.5  # page 10 must not count as page 1
    assert recall("C:2", found) == 0
