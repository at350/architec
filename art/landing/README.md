# Landing page pictures

The pictures in `public/landing/` come from the scripts in this folder. No photo, model or texture
from another source is used.

```bash
python3.11 -m venv .venv-art && .venv-art/bin/pip install bpy pillow numpy
P=.venv-art/bin/python; R=/tmp/landing; mkdir -p $R
for mode in photo thermal depth; do
  $P art/landing/scene.py --shot hero --mode $mode --size 2400x1500 --samples 96 --out $R/$mode.png
  $P art/landing/scene.py --shot hero-phone --mode $mode --size 1080x1920 --samples 96 --out $R/$mode-phone.png
done
$P art/landing/scene.py --shot story --size 1120x1400 --samples 60 --out $R/story-solid.png
for system in air heat power steam; do
  $P art/landing/scene.py --shot story --mode xray-$system --size 1120x1400 --samples 60 --out $R/story-$system.png
done
$P art/landing/finish.py $R public/landing
```

This takes approximately 40 minutes on four processor cores.
