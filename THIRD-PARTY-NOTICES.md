# Third-party software

SubSync itself is MIT licensed (see `LICENSE`). It relies on the software below.

## Included in the package

**uv** (`tools\uv.exe`), by Astral Software Inc. Used once, to download Python and the libraries
on first run. Licensed under either the MIT license or the Apache License 2.0; both texts are in
the `licenses` folder. <https://github.com/astral-sh/uv>

## Downloaded to your PC on first run

These are not part of the package. SubSync's first-time setup downloads them from the Python
Package Index (PyPI), and each comes with its own license.

| Software | Used for | License |
|---|---|---|
| [Python](https://www.python.org) | running SubSync | PSF License |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | speech recognition, and the Silero voice detector it includes | MIT |
| [CTranslate2](https://github.com/OpenNMT/CTranslate2) | running the speech model | MIT |
| [NumPy](https://numpy.org) | sound and timing arrays | BSD 3-Clause |
| [PyAV](https://github.com/PyAV-Org/PyAV) | required by faster-whisper | BSD 3-Clause |
| [huggingface_hub](https://github.com/huggingface/huggingface_hub) | downloading the speech model | Apache 2.0 |
| [tokenizers](https://github.com/huggingface/tokenizers) | required by faster-whisper | Apache 2.0 |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | running the voice detector | MIT |
| NVIDIA cuBLAS, cuDNN and CUDA NVRTC | running on an NVIDIA graphics card | NVIDIA software license agreements |

These in turn use other open source libraries, each under its own license. The exact versions are
pinned in `uv.lock`.

**Silero VAD**, the voice detector Quick uses, by Silero Team, MIT license; it comes inside
faster-whisper. <https://github.com/snakers4/silero-vad>

## Downloaded when Thorough first runs

**Whisper** speech recognition models, by OpenAI, released under the MIT license, in versions
converted for faster-whisper and hosted on [Hugging Face](https://huggingface.co).

## Installed separately

**ffmpeg** reads the sound of the movies. SubSync does not include it; it uses the copy installed on
your PC, and its installer can install one through winget. ffmpeg is licensed under the LGPL or GPL
depending on the build. <https://ffmpeg.org>
