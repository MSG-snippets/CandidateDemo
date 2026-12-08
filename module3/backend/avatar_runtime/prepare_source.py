"""Apply two compatibility changes to an external SadTalker checkout, idempotently."""
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    root = parser.parse_args().source.resolve()
    changes = [
        ('src/utils/face_enhancer.py', 'from gfpgan import GFPGANer',
         'try:\n    from gfpgan import GFPGANer\nexcept ImportError:\n    GFPGANer = None'),
        ('src/face3d/util/preprocess.py', 'np.array([w0, h0, s, t[0], t[1]])',
         'np.array([float(np.asarray(v).reshape(-1)[0]) for v in [w0, h0, s, t[0], t[1]]])'),
    ]
    for name, old, new in changes:
        path = root / name
        text = path.read_text(encoding='utf-8')
        if new in text or (name.endswith('face_enhancer.py') and 'GFPGANer = None' in text):
            continue
        if old not in text:
            raise RuntimeError(f'Unexpected upstream version: {path}')
        path.write_text(text.replace(old, new, 1), encoding='utf-8')


if __name__ == '__main__':
    main()
