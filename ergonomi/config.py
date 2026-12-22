"""Yapilandirma: varsayilanlar + (varsa) config.yaml.

'inputs' bolumu goruntuden olculemeyen girdilerdir (yuk, kas kullanimi, burulma...).
Iki duzeni (As-Is / To-Be) karsilastirirken bunlar AYNI tutulmalidir.
"""
import copy
import os

DEFAULTS = {
    "analysis": {
        "vis_min": 0.5,          # eklem gorunurluk esigi
        "window": 7,             # kayan ortalama penceresi (kare)
        "neck_offset_deg": 15.0,  # notr boyun ofseti (derece)
        "high_risk_rula": 5,     # RULA >= 5 -> yuksek risk
        "high_risk_reba": 8,     # REBA >= 8 -> yuksek risk
        "max_dt_s": 0.5,         # tek kareye yazilabilecek en buyuk sure (sn)
        "arm_mode": "both",      # "both": iki kol da puanlanir, kotu olan alinir | "near": sadece yakin kol
        "far_arm_vis_min": 0.75,  # uzak kol icin gorunurluk esigi (yakin koldan daha siki)
        "wrist_mode": "fixed",   # "fixed": bilek acisi sabit (wrist_fixed_deg) | "measured": olculen (yaklasik)
        "wrist_fixed_deg": 10.0,  # sabit bilek acisi: 10 derece -> RULA bilek 2 (0-15), REBA bilek 1
        "posture": "auto",       # oturma/ayakta: "auto" (uyluk acisindan, her kare) | "standing" | "seated"
    },
    "inputs": {
        # RULA + REBA ortak
        "legs": 1,               # 1 = destekli/dengeli, 2 = degil
        "shoulder_raised": 0,
        "arm_abducted": 0,
        "arm_supported": 0,      # kol destekli ise 1 (puandan -1)
        "wrist_deviation": 0,
        "neck_twist_side": 0,
        "trunk_twist_side": 0,
        # sadece RULA
        "muscle_use": 0,         # statik > 1 dk veya tekrar -> 1
        "load_force": 0,         # 0: <2kg aralikli, 1: 2-10kg, 2: 2-10kg statik, 3: >10kg/darbeli
        "wrist_twist": 1,        # 1 = orta aralik, 2 = uc nokta
        "arm_across": 0,
        # sadece REBA
        "reba_load": 0,          # 0: <5kg, 1: 5-10kg, 2: >10kg (+1 ani kuvvet)
        "reba_coupling": 0,      # kavrama: 0 iyi .. 3 kabul edilemez
        "reba_knee_adj": 0,      # diz gorunmezse kullanilir: 30-60 -> 1, >60 -> 2 (gorunurse olculur)
        "reba_activity": 0,      # statik / tekrar / ani degisim: 0..3
    },
}
DEFAULT_INPUTS = DEFAULTS["inputs"]


def _merge(base, over, path=""):
    for key, val in over.items():
        if key not in base:
            print(f"UYARI: config.yaml'da bilinmeyen anahtar yok sayildi: {path}{key}")
            continue
        if isinstance(base[key], dict):
            if isinstance(val, dict):
                _merge(base[key], val, path + key + ".")
        else:
            base[key] = val


def load_config(path=None, required=False):
    """Varsayilanlari yukler, yaml dosyasi varsa ustune yazar."""
    cfg = copy.deepcopy(DEFAULTS)
    if not path or not os.path.isfile(path):
        if required and path:
            raise SystemExit(f"Yapilandirma dosyasi bulunamadi: {path}")
        return cfg
    try:
        import yaml
    except ImportError:
        print("UYARI: pyyaml kurulu degil (pip install pyyaml); varsayilan ayarlar kullaniliyor.")
        return cfg
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    _merge(cfg, data)
    validate(cfg)
    return cfg


def validate(cfg):
    a = cfg["analysis"]
    if a["arm_mode"] not in ("both", "near"):
        raise SystemExit(f"config: arm_mode 'both' veya 'near' olmali, verilen: {a['arm_mode']}")
    if a["wrist_mode"] not in ("fixed", "measured"):
        raise SystemExit(f"config: wrist_mode 'fixed' veya 'measured' olmali, verilen: {a['wrist_mode']}")
    if a["posture"] not in ("auto", "standing", "seated"):
        raise SystemExit(f"config: posture 'auto', 'standing' veya 'seated' olmali, verilen: {a['posture']}")
