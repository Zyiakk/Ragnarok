"""The burn mark a fire patch leaves (T_RK_Scorch): 256 x 256 RGBA, dark soot fading out to a ragged edge, made from our own
noise (no image from elsewhere). Writes build/T_RK_Scorch.png."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

N = 256
rng = np.random.default_rng(7)


def noise(scale):
    """Smooth value noise: random grid of size N/scale, scaled up bicubically."""
    g = rng.random((N // scale + 2, N // scale + 2)).astype(np.float32)
    return np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC), dtype=np.float32) / 255


def main(out):
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    r = np.hypot(x - N / 2, y - N / 2) / (N / 2)
    ang = np.arctan2(y - N / 2, x - N / 2)
    edge = 0.72 + 0.16 * np.sin(ang * 5 + 1.3) * noise(64) + 0.12 * (noise(16) - .5)
    a = np.clip((edge - r) / 0.35, 0, 1) ** 0.8
    a *= 0.75 + 0.25 * noise(8)
    soot = 0.05 + 0.10 * noise(4) + 0.06 * noise(16)
    rgb = np.stack([soot * 1.0, soot * 0.85, soot * 0.7], -1)
    img = np.concatenate([rgb, a[..., None]], -1)
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "RGBA").save(out)
    print("SCORCH", out, "alpha max %.2f" % a.max())


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "build" / "T_RK_Scorch.png")
