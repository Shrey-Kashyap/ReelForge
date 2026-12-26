#!/bin/sh
set -eu
mkdir -p models
cd models
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
 curl -fSL --retry 2 "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/$f" -o "$f"
done
sha256sum -c <<'HASH'
7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5  kokoro-v1.0.onnx
bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d  voices-v1.0.bin
HASH
