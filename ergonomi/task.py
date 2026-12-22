"""Arayuzdeki sade 'gorev bilgileri' -> RULA/REBA girdileri.

Kullanici 15 teknik girdi yerine 4 soruyu cevaplar. Diger girdiler config.yaml'dan gelir.

    Durus            -> oturarak ise REBA diz eki uygulanmaz (seated)

    Is tekrarli mi?  -> RULA kas kullanimi (muscle_use), REBA aktivite (reba_activity)
    Yuk              -> RULA yuk/kuvvet (load_force), REBA yuk (reba_load)
    Kavrama          -> REBA kavrama (reba_coupling)

RULA yuku 'aralikli' kabul edilir (2-10 kg -> 1): yuk her karede tasinmaz; 'statik/tekrarli'
(2) secmek yuk olmayan karelere de +2 ekler ve riski sisirir.
"""
import copy

POSTURES = {"Ayakta": 0, "Oturarak": 1}
REPETITIVE = {False: "Hayır", True: "Evet (dakikada 4+ tekrar veya 1 dk+ sabit duruş)"}
LOADS = {          # etiket: (RULA load_force, REBA reba_load)
    "< 2 kg": (0, 0),
    "2–5 kg": (1, 0),
    "5–10 kg": (1, 1),
    "> 10 kg": (3, 2),
}
COUPLINGS = {"İyi (tutacaklı)": 0, "Orta (tutacaksız ama kavranabilir)": 1, "Zayıf": 2}


def apply_task(cfg, repetitive, load, coupling, posture="Ayakta"):
    """cfg'nin kopyasini dondurur; yalnizca gorevle ilgili girdiler degisir."""
    out = copy.deepcopy(cfg)
    inp = out["inputs"]
    inp["seated"] = POSTURES[posture]
    inp["muscle_use"] = 1 if repetitive else 0
    inp["reba_activity"] = 1 if repetitive else 0
    inp["load_force"], inp["reba_load"] = LOADS[load]
    inp["reba_coupling"] = COUPLINGS[coupling]
    out["task"] = {"posture": posture, "repetitive": bool(repetitive), "load": load, "coupling": coupling}
    return out
