"""
beatnet — neural kick/hat onset extraction for the WLED sound server.

Modules:
    features.py  Shared log-mel front-end (collector + trainer + inference all
                 use this exact code so the model never sees a different input
                 distribution between training and runtime).
    align.py     Snap-to-onset reaction-time correction for hand labels.
    library.py   On-disk training-data library (sessions = WAV + labels).
    model.py     The causal TCN (PyTorch; imported lazily).
    dataset.py   Target construction, peak-picking, F-measure.
    infer.py     RealTimeBeatNet — the runtime adapter soundserver imports.

Only model.py / dataset.py / infer.py pull in torch; features.py, align.py and
library.py are torch-free so the collector can run without it installed.
"""
