"""Test Peter Griffin RVC voice conversion."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

# Generate test audio with edge-tts
import edge_tts
import asyncio

async def gen_tts(text, out_path):
    communicate = edge_tts.Communicate(text, "en-US-SteffanNeural")
    await communicate.save(out_path)
    print(f"TTS saved: {out_path}")

test_text = "Who do you think is Why-Man? Is he from the Kingdom of Science?"
tts_path = r"output\test_peter_input.wav"
asyncio.run(gen_tts(test_text, tts_path))

# Run RVC inference
from rvc_python.infer import RVCInference

rvc = RVCInference(
    models_dir=r"rvc_models",
    device="cpu:0",
    model_path=r"rvc_models\Peter_Griffin\peter_griffin_rvcv2_fittest.pth",
    index_path=r"rvc_models\Peter_Griffin\added_IVF694_Flat_nprobe_1_peter_griffin_rvcv2_v2.index",
    version="v2"
)
rvc.set_params(f0up_key=0, protect=0.33)

output_path = r"output\test_peter_output.wav"
rvc.infer_file(tts_path, output_path)
print(f"Converted audio: {output_path}")
print(f"File size: {os.path.getsize(output_path)} bytes")
