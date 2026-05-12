#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import gzip
import sys
from pathlib import Path


def iter_records(fasta_path: Path):
    header = None
    seq_chunks = []
    opener = gzip.open if fasta_path.suffix == ".gz" else open
    with opener(fasta_path, "rt") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if line.startswith(">"):
                if header is not None:
                    yield header, "".join(seq_chunks)
                header = line[1:]
                seq_chunks = []
            else:
                seq_chunks.append(line.strip())
        if header is not None:
            yield header, "".join(seq_chunks)


def main():
    parser = argparse.ArgumentParser(
        description="Extract hypothetical proteins from NCBI protein FASTA files."
    )
    parser.add_argument(
        "--input-root",
        required=True,
        help="Root directory containing *_protein.faa.gz files.",
    )
    parser.add_argument(
        "--output-fasta",
        required=True,
        help="Output FASTA path for hypothetical proteins.",
    )
    parser.add_argument(
        "--output-table",
        required=True,
        help="Output TSV with assembly, protein id, original header, and sequence.",
    )
    args = parser.parse_args()

    input_root = Path(args.input_root)
    output_fasta = Path(args.output_fasta)
    output_table = Path(args.output_table)
    output_fasta.parent.mkdir(parents=True, exist_ok=True)
    output_table.parent.mkdir(parents=True, exist_ok=True)

    fasta_files = sorted(input_root.rglob("*_protein.faa.gz"))
    fasta_files.extend(sorted(input_root.rglob("protein.faa")))
    fasta_files.extend(sorted(input_root.rglob("*_protein.faa")))
    fasta_files = sorted(set(fasta_files))
    if not fasta_files:
        raise SystemExit(f"No *_protein.faa.gz files found under {input_root}")

    count = 0
    with output_fasta.open("w") as fasta_out, output_table.open("w", newline="") as table_out:
        writer = csv.writer(table_out, delimiter="\t")
        writer.writerow(["assembly", "protein_id", "original_header", "sequence"])

        for fasta_file in fasta_files:
            assembly = fasta_file.parent.name
            try:
                for header, sequence in iter_records(fasta_file):
                    if "hypothetical protein" not in header.lower():
                        continue
                    protein_id = header.split()[0]
                    fasta_out.write(f">{protein_id} assembly={assembly}\n")
                    fasta_out.write(f"{sequence}\n")
                    writer.writerow([assembly, protein_id, header, sequence])
                    count += 1
            except Exception as exc:
                print(f"Skipping unreadable FASTA file: {fasta_file} ({exc})", file=sys.stderr)

    print(f"Extracted {count} hypothetical proteins")
    print(f"FASTA: {output_fasta}")
    print(f"Table: {output_table}")


if __name__ == "__main__":
    main()
