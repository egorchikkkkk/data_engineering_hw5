import argparse
import resource
from pathlib import Path
import boto3
import io
import csv
from statistics import median
from collections import Counter
from itertools import combinations
from mobile_rules import REQUIRED_COLUMNS, is_mobile, parse_skills

PROJECT_ROOT = Path(__file__).resolve().parent.parent

def iter_chunks(reader, chunk_size):
    chunk, i = [], 0
    for row in reader:
        if i >= chunk_size:
            yield chunk
            chunk, i = [], 0
        chunk.append(row)
        i += 1
    if chunk: yield chunk

def map_chunk(chunk):
    skills_single = Counter()
    skills_pairs = Counter()
    skills_triple = Counter()

    for row in chunk:
        if is_mobile(row):
            row_skills = sorted(parse_skills(row))

            skills_single.update(row_skills)
            skills_pairs.update(combinations(row_skills, 2))
            skills_triple.update(combinations(row_skills, 3))

    return skills_single, skills_pairs, skills_triple

def write_counts(path, counts, size):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)

        skill_columns = [f"skill_{i}" for i in range(1, size + 1)]
        writer.writerow([*skill_columns, "count"])

        for key, count in sorted(counts.items()):
            skills = (key,) if size == 1 else key
            writer.writerow([*skills, count])


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("--endpoint", default="http://localhost:9010")
    parser.add_argument("--bucket", default="hh-lake")
    parser.add_argument("--key", default="it_vacancies_2024.csv")
    parser.add_argument("--chunk-size", type=int, default=5000)
    parser.add_argument("--output-dir", type=Path, default=Path("results/mapreduce"))
    parser.add_argument("--benchmark", action="store_true")

    args = parser.parse_args()

    output_dir = PROJECT_ROOT / Path(args.output_dir)

    if args.chunk_size <= 0:
        parser.error("--chunk-size должен быть положительным числом")

    client = boto3.client("s3", endpoint_url=args.endpoint)

    response = client.get_object(Bucket=args.bucket, Key=args.key)

    body = response["Body"]

    try:
        with io.TextIOWrapper(body, encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)

            missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"Пропущены поля в csv-файле: {missing}")

            chunks_cnt = 0
            chunks_total_size = 0
            last_chunk_size = 0

            single_skills = Counter()
            skills_pairs = Counter()
            skills_triple = Counter()

            for chunk in iter_chunks(reader, args.chunk_size):
                chunks_total_size += len(chunk)
                chunks_cnt += 1
                last_chunk_size = len(chunk)

                single, pairs, triple = map_chunk(chunk)

                single_skills.update(single)
                skills_pairs.update(pairs)
                skills_triple.update(triple)

                peak_rss_mib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
                print(f"Чанк {chunks_cnt}: пик памяти процесса {peak_rss_mib:.1f} MiB", flush=True)

            if args.benchmark:
                print(
                    f"Навыки={len(single_skills)}, "
                    f"пары={len(skills_pairs)}, тройки={len(skills_triple)}"
                )
                return

            print(f"Всего чанков: {chunks_cnt}")
            print(f"Суммарный размер чанков: {chunks_total_size}")
            print(f"Размер последнего чанка: {last_chunk_size}")
            print(f"Всего уникальных навыков: {len(single_skills)}")
            print(f"Самые популярные навыки (5): {single_skills.most_common(5)}")
            print(f"Всего уникальных пар навыков: {len(skills_pairs)}")
            print(f"Самые популярные пары навыков (3): {skills_pairs.most_common(3)}")
            print(f"Всего уникальных троек навыков: {len(skills_triple)}")
            print(f"Самые популярные тройки навыков (3): {skills_triple.most_common(3)}")

            output_dir.mkdir(parents=True, exist_ok=True)

            write_counts(args.output_dir / "skills_1.csv", single_skills, 1)
            write_counts(args.output_dir / "skills_2.csv", skills_pairs, 2)
            write_counts(args.output_dir / "skills_3.csv", skills_triple, 3)

    finally:
        body.close()

if __name__ == "__main__":
    main()