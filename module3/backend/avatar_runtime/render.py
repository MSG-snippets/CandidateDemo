"""Isolated SadTalker CPU process; run with the model environment's Python."""
import argparse
import gc
import os
from pathlib import Path
import random
import subprocess
import sys
import wave


def main():
    parser = argparse.ArgumentParser()
    for name in ('source', 'ffmpeg', 'photo', 'audio', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    source, ffmpeg, photo, audio, output = (getattr(args, n).resolve() for n in
                                            ('source', 'ffmpeg', 'photo', 'audio', 'output'))
    os.environ.update(CUDA_VISIBLE_DEVICES='', OMP_NUM_THREADS='4', MKL_NUM_THREADS='4',
                      IMAGEIO_FFMPEG_EXE=str(ffmpeg))
    os.environ.pop('SADTALKER_PREVIEW_CACHE', None)
    os.environ['PATH'] = str(ffmpeg.parent) + os.pathsep + os.environ.get('PATH', '')
    os.chdir(source)
    sys.path.insert(0, str(source))
    import numpy as np
    import torch
    from PIL import Image
    np.float, np.int = float, int
    Image.ANTIALIAS = Image.Resampling.LANCZOS
    from scipy.io import loadmat, savemat
    from scipy.ndimage import gaussian_filter1d
    from src.utils.preprocess import CropAndExtract
    from src.test_audio2coeff import Audio2Coeff
    from src.facerender.animate import AnimateFromCoeff
    from src.generate_batch import get_data
    from src.generate_facerender_batch import get_facerender_data
    from src.utils.init_path import init_path

    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    torch.manual_seed(7)
    np.random.seed(7)
    random.seed(7)
    work = output.parent / 'neural'
    first = work / 'first-frame'
    first.mkdir(parents=True, exist_ok=True)
    cfg = init_path(str(source / 'checkpoints'), str(source / 'src/config'), 256, False, 'crop')
    with torch.inference_mode():
        prep = CropAndExtract(cfg, 'cpu')
        coeff, crop, info = prep.generate(str(photo), str(first), 'crop', source_image_flag=True, pic_size=256)
        if coeff is None:
            raise RuntimeError('No usable face found in presenter photo')
        del prep
        gc.collect()
        model = Audio2Coeff(cfg, 'cpu')
        batch = get_data(coeff, str(audio), 'cpu', None, still=False)
        motion = model.generate(batch, str(work), 0, None)
        del model
        gc.collect()
        c = loadmat(motion)['coeff_3dmm']
        pose = gaussian_filter1d(c[:, 64:70], sigma=1.5, axis=0)
        c[:, 64:70] = c[0:1, 64:70] + .35 * (pose - c[0:1, 64:70])
        savemat(motion, {'coeff_3dmm': c})
        renderer = AnimateFromCoeff(cfg, 'cpu')
        data = get_facerender_data(motion, crop, coeff, str(audio), 1, None, None, None,
                                   expression_scale=.9, still_mode=False, preprocess='crop', size=256)
        data['target_semantics_list'] = data['target_semantics_list'][:, ::2]
        data['frame_num'] = data['target_semantics_list'].shape[1]
        raw = renderer.generate(data, str(work), str(photo), info, enhancer=None,
                                background_enhancer=None, preprocess='crop', img_size=256)
    with wave.open(str(audio)) as wav:
        duration = wav.getnframes() / wav.getframerate()
    # Override input timestamps: supports both stock 25-FPS and preview-patched encoders.
    subprocess.run([str(ffmpeg), '-y', '-hide_banner', '-loglevel', 'error',
                    '-r', '12.5', '-i', raw, '-i', str(audio), '-map', '0:v:0', '-map', '1:a:0',
                    '-vf', 'tpad=stop_mode=clone:stop_duration=0.24,minterpolate=fps=25:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,scale=512:512:flags=lanczos',
                    '-af', 'loudnorm=I=-16:TP=-1.5:LRA=7', '-t', str(duration),
                    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
                    '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-movflags', '+faststart', str(output)],
                   check=True)


if __name__ == '__main__':
    main()
