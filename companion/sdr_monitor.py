#!/usr/bin/env python3
"""
sdr_monitor.py — أداة مرافقة للاستماع إلى إشارات الراديو العامة والطائرات (ADS-B) وتسجيل الصوت المحلي.

تنبيه قانوني:
- هذه الأداة مخصصة فقط لاستقبال الإشارات العامة غير المشفّرة (مثل FM، الطيران العام ADS-B 1090 MHz،
  هواة اللاسلكي) وتسجيل الصوت المحلي بموافقة الأطراف.
- لا تدعم الأداة اعتراض المكالمات الهاتفية الخاصة أو الاتصالات المشفّرة.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import random
import struct
import sys
import urllib.request
import wave
from pathlib import Path


BANDS_MHZ = {
    "fm": (88.0, 108.0),
    "airband": (118.0, 137.0),
    "ham2m": (144.0, 146.0),
    "marine": (156.0, 162.0),
    "ham70cm": (430.0, 440.0),
    "adsb": (1089.0, 1091.0),
}


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def scan_band(band_name: str, step_mhz: float, threshold_dbm: float, demo: bool) -> list[dict]:
    if band_name not in BANDS_MHZ:
        raise ValueError(f"نطاق غير معروف: {band_name}. المتاح: {', '.join(BANDS_MHZ)}")

    start, end = BANDS_MHZ[band_name]
    peaks: list[dict] = []

    if demo:
        rng = random.Random(42)
        freq = start
        while freq <= end:
            # محاكاة قمم متفرقة لإظهار شكل المخرجات بدون جهاز RTL-SDR
            if rng.random() < 0.08:
                dbm = round(rng.uniform(threshold_dbm + 2, -48.0), 1)
                peaks.append({
                    "timestamp": utc_now(),
                    "band": band_name,
                    "freq_mhz": round(freq, 3),
                    "power_dbm": dbm,
                    "source": "demo",
                })
            freq += step_mhz
        return peaks

    try:
        from rtlsdr import RtlSdr  # type: ignore
        import numpy as np  # type: ignore
    except ImportError:
        print(
            "الحزم المطلوبة غير مثبتة. ثبّتها عبر:\n"
            "  pip install pyrtlsdr numpy\n"
            "أو استخدم الخيار --demo لتجربة السكربت بدون جهاز فعلي.",
            file=sys.stderr,
        )
        return []

    sdr = RtlSdr()
    try:
        sdr.sample_rate = 2.4e6
        sdr.gain = "auto"
        center = start + 1.2
        while center <= end:
            sdr.center_freq = center * 1e6
            samples = sdr.read_samples(128 * 1024)
            spectrum = np.fft.fftshift(np.fft.fft(samples))
            power_db = 10 * np.log10(np.abs(spectrum) ** 2 / len(samples) + 1e-12)
            # تقدير بسيط للقمم القوية
            peak_idx = int(np.argmax(power_db))
            peak_val = float(power_db[peak_idx])
            if peak_val >= threshold_dbm:
                offset_hz = (peak_idx - len(power_db) / 2) * (sdr.sample_rate / len(power_db))
                peaks.append({
                    "timestamp": utc_now(),
                    "band": band_name,
                    "freq_mhz": round(center + offset_hz / 1e6, 3),
                    "power_dbm": round(peak_val, 1),
                    "source": "rtl-sdr",
                })
            center += max(step_mhz, 2.0)
    finally:
        sdr.close()
    return peaks


def fetch_adsb(url: str, demo: bool) -> dict:
    if demo:
        return {
            "now": dt.datetime.now(dt.timezone.utc).timestamp(),
            "source": "demo",
            "aircraft": [
                {
                    "hex": "0a003a",
                    "flight": "DAH1024 ",
                    "lat": 36.82,
                    "lon": 3.14,
                    "alt_baro": 18500,
                    "gs": 390,
                    "track": 42,
                    "squawk": "2412",
                    "rssi": -11.4,
                },
                {
                    "hex": "394a01",
                    "flight": "AFR1584 ",
                    "lat": 37.18,
                    "lon": 2.74,
                    "alt_baro": 14200,
                    "gs": 318,
                    "track": 152,
                    "squawk": "5211",
                    "rssi": -13.1,
                },
            ],
        }

    with urllib.request.urlopen(url, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def record_local_audio(output_path: Path, seconds: int, sample_rate: int, demo: bool) -> None:
    if demo:
        num_frames = sample_rate * seconds
        with wave.open(str(output_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            for i in range(num_frames):
                t = i / sample_rate
                val = 0.15 * math.sin(2 * math.pi * 880 * t) if 0.2 <= t <= 0.6 else 0.0
                wf.writeframesraw(struct.pack("<h", int(val * 32767)))
        return

    try:
        import sounddevice as sd  # type: ignore
        import numpy as np  # type: ignore
    except ImportError:
        print(
            "لتسجيل الصوت الفعلي من الميكروفون أو Line-In ثبّت:\n"
            "  pip install sounddevice numpy\n"
            "أو استخدم --demo لإنشاء ملف WAV تجريبي.",
            file=sys.stderr,
        )
        return

    audio = sd.rec(int(seconds * sample_rate), samplerate=sample_rate, channels=1, dtype="int16")
    sd.wait()
    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(np.asarray(audio).tobytes())


def main() -> int:
    parser = argparse.ArgumentParser(
        description="أداة مسح إشارات الراديو العامة، جلب بيانات الطائرات ADS-B، وتسجيل الصوت المحلي."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan", help="مسح نطاق ترددي وحفظ القمم في JSON")
    p_scan.add_argument("--band", choices=list(BANDS_MHZ.keys()), default="airband")
    p_scan.add_argument("--step", type=float, default=0.5, help="خطوة المسح بالميغاهرتز")
    p_scan.add_argument("--threshold", type=float, default=-75.0, help="الحد الأدنى للقوة (dBm)")
    p_scan.add_argument("--out", type=Path, default=Path("scan_results.json"))
    p_scan.add_argument("--demo", action="store_true", help="تشغيل تجريبي بدون جهاز RTL-SDR")

    p_adsb = sub.add_parser("adsb", help="جلب لقطة aircraft.json من dump1090/readsb")
    p_adsb.add_argument("--url", default="http://localhost:8080/data/aircraft.json")
    p_adsb.add_argument("--out", type=Path, default=Path("aircraft_snapshot.json"))
    p_adsb.add_argument("--demo", action="store_true", help="إنشاء بيانات ADS-B تجريبية")

    p_rec = sub.add_parser("record", help="تسجيل الصوت المحلي (ميكروفون / Line-In)")
    p_rec.add_argument("--seconds", type=int, default=10)
    p_rec.add_argument("--rate", type=int, default=22050)
    p_rec.add_argument("--out", type=Path, default=Path("capture.wav"))
    p_rec.add_argument("--demo", action="store_true", help="توليد ملف WAV تجريبي")

    args = parser.parse_args()

    if args.cmd == "scan":
        peaks = scan_band(args.band, args.step, args.threshold, args.demo)
        args.out.write_text(json.dumps(peaks, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"تم حفظ {len(peaks)} قمة في {args.out}")
    elif args.cmd == "adsb":
        snapshot = fetch_adsb(args.url, args.demo)
        args.out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"تم حفظ {len(snapshot.get('aircraft', []))} طائرة في {args.out}")
    elif args.cmd == "record":
        record_local_audio(args.out, args.seconds, args.rate, args.demo)
        print(f"تم حفظ التسجيل الصوتي في {args.out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
