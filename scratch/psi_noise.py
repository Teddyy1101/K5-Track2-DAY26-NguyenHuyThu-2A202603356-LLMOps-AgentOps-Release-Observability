"""B2: PSI dao động bao nhiêu khi KHÔNG có drift? Rút lặp các cửa sổ n ticket từ chính data/tickets.jsonl.

Chạy từ gốc repo: python scratch/psi_noise.py
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.stdout.reconfigure(encoding="utf-8")

from lab.config import student_id
from lab.data import load_tickets, select_for_student
from lab.drift import distribution, psi

main, peak = load_tickets("main"), load_tickets("peak")
mine, _ = select_for_student(student_id())
print(f"20 ticket của tôi vs 60 ticket thường: PSI = {psi(distribution(main), distribution(mine)):.4f}")
print(f"60 ticket thường vs 40 ticket cao điểm: PSI = {psi(distribution(main), distribution(peak)):.4f}")
ref, rng = distribution(main), random.Random(26)
for n in (20, 50, 100, 200, 500):
    xs = sorted(psi(ref, distribution(rng.choices(main, k=n))) for _ in range(2000))
    print(f"cửa sổ n={n:<4} không drift: trung vị {xs[1000]:.3f} | p95 {xs[1900]:.3f} | p99 {xs[1980]:.3f} | "
          f"tỉ lệ báo động giả ở ngưỡng 0.2: {sum(x > 0.2 for x in xs) / len(xs):.1%}")
