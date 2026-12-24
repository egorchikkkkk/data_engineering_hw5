import csv
from collections import Counter
from pathlib import Path

totals = Counter()

for path in sorted(Path("results/parts").glob("part-*-skills_2.csv")):
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            pair = (row["skill_1"], row["skill_2"])
            totals[pair] += int(row["count"])

output = Path("results/skills_2_parallel.csv")
with output.open("w", encoding="utf-8", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(["skill_1", "skill_2", "count"])
    for pair, count in sorted(totals.items()):
        writer.writerow([*pair, count])

for (skill_1, skill_2), count in sorted(
    totals.items(), key=lambda item: (-item[1], item[0])
)[:10]:
    print(f"{skill_1} + {skill_2}: {count}")

print(f"Всего уникальных пар: {len(totals)}")