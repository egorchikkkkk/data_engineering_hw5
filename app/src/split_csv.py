import boto3
import csv
import io
import tempfile
from contextlib import ExitStack
from pathlib import Path

PART_COUNT = 4
BUCKET = "hh-lake"
SOURCE_KEY = "it_vacancies_2024.csv"

s3 = boto3.client("s3", endpoint_url="http://rustfs:9000")
response = s3.get_object(Bucket=BUCKET, Key=SOURCE_KEY)
stream = io.TextIOWrapper(
    response["Body"],
    encoding="utf-8-sig",
    newline="",
)
reader = csv.reader(stream, strict=True)
header = next(reader)

row_counts = [0] * PART_COUNT

with tempfile.TemporaryDirectory() as temp_dir:
    output_dir = Path(temp_dir)

    with ExitStack() as stack:
        files = [
            stack.enter_context(
                (output_dir / f"part-{part_number}.csv").open(
                    "w", encoding="utf-8", newline=""
                )
            )
            for part_number in range(PART_COUNT)
        ]

        writers = [csv.writer(file) for file in files]
        for writer in writers:
            writer.writerow(header)

        for row_number, row in enumerate(reader):
            part_number = row_number % PART_COUNT
            writers[part_number].writerow(row)
            row_counts[part_number] += 1

    for part_number, count in enumerate(row_counts):
        key = f"parts/part-{part_number}.csv"
        path = output_dir / f"part-{part_number}.csv"
        s3.upload_file(str(path), BUCKET, key)
        print(f"Загружен s3://{BUCKET}/{key}: {count} строк", flush=True)

stream.close()