# LingoFlow Spanish dialogue and recall recordings

Original synthesized readings of LingoFlow dialogues. The two voices are from the
[Piper es_ES-sharvard-medium model](https://huggingface.co/rhasspy/piper-voices/raw/9642c3d66c983be64ac78d7c95eaa30aee17f638/es/es_ES/sharvard/medium/MODEL_CARD).
The model card attributes its training data to the
[Spanish Harvard (Sharvard) Corpus](https://datashare.ed.ac.uk/handle/10283/574),
licensed [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
The model and training data are not bundled with the web app.

The dialogue turns were synthesized separately with Piper 1.9.0, then joined and encoded
as mono MP3. The second version is time-stretched with pitch preserved. When the source
dialogues change, rerun `ops/generate-spanish-audio.py MODEL.onnx` with the matching
Piper configuration JSON alongside the model. Use `--phrases-only` to regenerate
the recall clips without replacing the full dialogues. The manifest records source lines and
checksums for both speeds. The files are served from LingoFlow's own static assets.
