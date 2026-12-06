"""Isolated VoxCPM worker. Messages are local IPC; never sent over the network."""
import base64
import contextlib
import json
import sys
import traceback

def main():
    output = sys.stdout
    def emit(data):
        output.write(json.dumps(data,ensure_ascii=True)+"\n")
        output.flush()
    with contextlib.redirect_stdout(sys.stderr):
        try:
            import numpy as np
            from voxcpm import VoxCPM
            cfg=json.loads(sys.stdin.readline())
            model=VoxCPM.from_pretrained(hf_model_id="openbmb/VoxCPM2",
                load_denoiser=False,optimize=False,device=cfg["device"],
                cache_dir=cfg["cache"],local_files_only=cfg["offline"])
            emit({"ready":True})
            for raw in sys.stdin:
                try:
                    request=json.loads(raw)
                    for chunk in model.generate_streaming(text=request["text"],
                        reference_wav_path=request["reference"],normalize=False,inference_timesteps=8):
                        audio=np.asarray(chunk,dtype="<f4")
                        emit({"audio":base64.b64encode(audio.tobytes()).decode("ascii"),"rate":int(model.tts_model.sample_rate)})
                    emit({"done":True})
                except Exception as exc:
                    emit({"error":str(exc)})
        except Exception as exc:
            emit({"error":f"{type(exc).__name__}: {exc}"})
if __name__=="__main__":
    main()
