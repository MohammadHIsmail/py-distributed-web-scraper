import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

with open('benchmark.csv') as handle:
    rows = list(csv.DictReader(handle))
runs = defaultdict(list)
for row in rows:
    runs[int(row['workers'])].append((float(row['seconds']), float(row['pages_per_min'])))
workers = sorted(runs)
seconds = [sum(s for s, _ in runs[w]) / len(runs[w]) for w in workers]
rate = [sum(p for _, p in runs[w]) / len(runs[w]) for w in workers]
ideal = [rate[0] * w / workers[0] for w in workers]
print('workers  seconds  pages/min  speedup  efficiency')
# All three lists are built from `workers`, so their lengths always match; strict=True guards that.
for w, s, r in zip(workers, seconds, rate, strict=True):
    speedup = seconds[0] / s
    print(f'{w:7d}  {s:7.1f}  {r:9.1f}  {speedup:7.2f}  {speedup / (w / workers[0]):10.2f}')
labels = [str(w) for w in workers]
fig, ax = plt.subplots()
ax.bar(labels, rate, label='measured')
ax.plot(labels, ideal, color='red', marker='o', label='ideal linear speedup')
ax.set_xlabel('workers')
ax.set_ylabel('pages per minute')
ax.legend()
# Save next to the CSV and summary; create the folder first if it is missing.
Path('docs/benchmark').mkdir(parents=True, exist_ok=True)
fig.savefig('docs/benchmark/benchmark.png', dpi=150)
