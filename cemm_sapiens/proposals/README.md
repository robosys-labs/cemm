# Optional source excerpts

The inputs to both functions are an active situation, a question and its native decision. The functions return the original decision on abstention. A successful search returns a tentative excerpt. Its evidence identifies the source, and its span contains the journal key and the half-open character offsets in the original input to `read()`. Each input has its own offset origin.

- `propose` applies the stricter role, modality and context checks. The result uses the `ranked` route.
- `retrieve` searches the active prose with the U5 contact and domain masks. It allows looser matches, including text about a related event, and uses the `retrieval` route. Treat this as passage search.

Both functions preserve the native plan and missing constraints. A ranked excerpt may be wrong even if it quotes its source exactly. Inspect the passage before relying on it. Neither path adds claims, supplies proof material or gives calibrated probabilities. Each returns up to five distinct excerpts including the leading one.

## Provenance

The supplied CEMM Unified Nucleus U5 bundle provided the projection and interval features from `prose.py`, the domain filter from `alignment.py`, the numerical tree traversal from `nucleus/decoder.py` and the original trained parameters from `nucleus/joint.npz`. Only the necessary projection and masking functions were retained. The parameter archive is unchanged. Its SHA-256 is `cb019130d7372b54274596bda46283ca6d4a04e256582381fd4b96aaab988cc3`.

The adapter uses NumPy and reads the model with pickle disabled. It does not import a previous reader, require its journal or load a label file. Training provenance and possible data overlap should be reviewed independently when interpreting retrieval scores.
