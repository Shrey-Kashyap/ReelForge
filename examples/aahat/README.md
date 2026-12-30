# आहट | ReelForge Hindi storyboard

The standalone project archive contains the four source stills, ten Kokoro 24 kHz mono PCM takes, render scripts and storyboard. Use Python 3.11 with numpy and scipy, FFmpeg with libass and libx264, ffprobe and Noto Sans Devanagari. From the extracted folder run

    python storyboard.py aahat.json output

Open output/film.mp4. Keep output to reuse unchanged shots. The final audio mix and captions are rebuilt every time. Edit text and replace its WAV together. A line with an image starts a new shot. Pauses use 30 fps frames. Set workers to 1 for sequential rendering.

In the repository, run python services/render-agent/storyboard.py examples/aahat/aahat.json output from the project root with shot0.png through shot3.png and hi0.wav through hi9.wav in the working directory. The Aahat Hindi narration workflow produces the WAV files only. Artwork is supplied separately. This local renderer uses FFmpeg directly and does not publish.
