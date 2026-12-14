"""cuda_dll.py — Déclare les dossiers DLL de CUDA et de cuDNN (Windows) avant l'import d'onnxruntime-gpu / sherpa_onnx / chromadb.

À importer AVANT ces bibliothèques (core/vad.py, module/vector_memory.py) : l'import lui-même suffit, il n'a aucun effet hors Windows.
"""
import os

_DOSSIERS = (r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.9\bin", r"C:\Program Files\NVIDIA\CUDNN\v9.23\bin\12.9\x64")

if os.name == "nt":
    for _dossier in _DOSSIERS:
        if os.path.exists(_dossier):
            try:
                os.add_dll_directory(_dossier)
            except Exception as _exc_silencieuse:  # noqa: BLE001
                from core.trace_erreurs import noter
                noter("core/cuda_dll.py:14", _exc_silencieuse)
            os.environ["PATH"] = _dossier + os.pathsep + os.environ["PATH"]
