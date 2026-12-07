"""Test Stewie Griffin RVC voice."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from src.media.rvc import text_to_stewie_griffin_sync
text_to_stewie_griffin_sync("I am Stewie Griffin, and I demand attention!", "output/test_stewie.wav")
print("Done - Stewie voice saved to output/test_stewie.wav")
