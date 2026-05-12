# Bioinformatics GPU Notebook

GPU-enabled Docker environment for the Lysobacter T6SS workflow:

- download genome/protein data from NCBI
- extract proteins annotated as `hypothetical protein`
- run DeepSecE on those HP proteins
- keep a full prediction table for every protein ID
- inspect T6SS candidates by `system == VI` or `T6SE.prob`

## What Is In The Project

- [Dockerfile](./Dockerfile): CUDA + `uv` + Jupyter + bioinformatics tools
- [compose.yaml](./compose.yaml): starts the notebook container with GPU access
- [DeepSecE](./DeepSecE): local copy of the upstream DeepSecE repository in the workspace root
- [extract_hp_fasta.py](./extract_hp_fasta.py): extracts `hypothetical protein` entries from `*_protein.faa.gz`
- [predict_hp_deepsece.py](./predict_hp_deepsece.py): runs DeepSecE and always writes full predictions for all input proteins

## Installed Tools

System tools:

- `datasets`, `dataformat`
- `ncbi-entrez-direct`
- `seqkit`
- `samtools`, `tabix`, `bedtools`
- `ncbi-blast+`
- `hmmer`
- `mafft`, `clustalo`, `fasttree`
- `jq`, `parallel`, `wget`, `unzip`

Python packages:

- `DeepSecE`
- `torch`
- `biopython`, `pandas`, `numpy`, `scipy`
- `pyfaidx`, `pysam`, `pybedtools`, `gffutils`
- `scikit-bio`, `scikit-learn`, `matplotlib`, `seaborn`
- `jupyterlab`, `notebook`

## Build And Run

Build:

```bash
docker compose build
```

Run:

```bash
docker compose up
```

Open Jupyter:

```text
http://localhost:8888
```

Shell inside the running container:

```bash
docker compose exec notebook bash
```

## GPU Check

Inside the container:

```bash
python -c "import torch; print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0))"
```

## Download Lysobacter Genomes

Recommended approach is `datasets`, not `ncbi-genome-download`.

Inside the container:

```bash
mkdir -p /workspace/data/lysobacter_dataset

datasets download genome taxon "Lysobacter" \
  --assembly-level complete,chromosome,scaffold,contig \
  --include protein,gbff,gff3 \
  --filename /workspace/data/lysobacter_dataset/lysobacter.zip

unzip -o /workspace/data/lysobacter_dataset/lysobacter.zip \
  -d /workspace/data/lysobacter_dataset
```

Resulting proteins are typically here:

```text
/workspace/data/lysobacter_dataset/ncbi_dataset/data/<ASSEMBLY>/protein.faa
```

If you already have RefSeq FTP-style files, `extract_hp_fasta.py` supports them directly:

```text
/workspace/data/lysobacter/refseq/bacteria/<ASSEMBLY>/*_protein.faa.gz
```

## Extract Hypothetical Proteins

For the currently downloaded RefSeq-style Lysobacter files:

```bash
python /workspace/extract_hp_fasta.py \
  --input-root /workspace/data/lysobacter/refseq/bacteria \
  --output-fasta /workspace/results/lysobacter_hp/lysobacter_hp.fasta \
  --output-table /workspace/results/lysobacter_hp/lysobacter_hp.tsv
```

Outputs:

- `/workspace/results/lysobacter_hp/lysobacter_hp.fasta`
- `/workspace/results/lysobacter_hp/lysobacter_hp.tsv`

`lysobacter_hp.tsv` contains:

- `assembly`
- `protein_id`
- `original_header`
- `sequence`

## DeepSecE Requirements

DeepSecE prediction needs model weights:

- `checkpoint.pt`

For genome-wide T6SS system detection via `predict_genome.py`, it also needs:

- `TXSS_profiles/`

Download them inside the container:

```bash
mkdir -p /workspace/data/deepsece
cd /workspace/data/deepsece

wget https://tool2-mml.sjtu.edu.cn/DeepSecE/checkpoint.pt
wget https://tool2-mml.sjtu.edu.cn/DeepSecE/TXSS_profiles.tar.gz
tar -xzf TXSS_profiles.tar.gz
```

## Run DeepSecE On HP Proteins

This is the main command for your task.

```bash
python /workspace/predict_hp_deepsece.py \
  --fasta_path /workspace/results/lysobacter_hp/lysobacter_hp.fasta \
  --model_location /workspace/data/deepsece/checkpoint.pt \
  --out_dir /workspace/results/lysobacter_hp/deepsece \
  --batch_size 4
```

If CUDA is unavailable:

```bash
python /workspace/predict_hp_deepsece.py \
  --fasta_path /workspace/results/lysobacter_hp/lysobacter_hp.fasta \
  --model_location /workspace/data/deepsece/checkpoint.pt \
  --out_dir /workspace/results/lysobacter_hp/deepsece \
  --batch_size 1 \
  --no_cuda
```

Outputs:

- `/workspace/results/lysobacter_hp/deepsece/predictions.csv`
- `/workspace/results/lysobacter_hp/deepsece/results.csv`
- `/workspace/results/lysobacter_hp/deepsece/secreted-proteins.fasta`

Meaning:

- `predictions.csv`: full table for every HP protein ID
- `results.csv`: only positive secreted-protein calls
- `secreted-proteins.fasta`: FASTA of positive predictions

Important columns in `predictions.csv`:

- `name`
- `system`
- `score`
- `T1SE.prob`
- `T2SE.prob`
- `T3SE.prob`
- `T4SE.prob`
- `T6SE.prob`

## Extract T6SS Candidates

Top T6SS calls:

```bash
python - <<'PY'
import pandas as pd
df = pd.read_csv('/workspace/results/lysobacter_hp/deepsece/predictions.csv')
out = df[(df['system'] == 'VI') | (df['T6SE.prob'] >= 0.5)].sort_values('T6SE.prob', ascending=False)
out.to_csv('/workspace/results/lysobacter_hp/deepsece/t6ss_candidates.csv', index=False)
print(out.head(20))
PY
```

## End-To-End Run

If your RefSeq-style Lysobacter files are already present in `/workspace/data/lysobacter/refseq/bacteria`, the full run is:

```bash
python /workspace/extract_hp_fasta.py \
  --input-root /workspace/data/lysobacter/refseq/bacteria \
  --output-fasta /workspace/results/lysobacter_hp/lysobacter_hp.fasta \
  --output-table /workspace/results/lysobacter_hp/lysobacter_hp.tsv

python /workspace/predict_hp_deepsece.py \
  --fasta_path /workspace/results/lysobacter_hp/lysobacter_hp.fasta \
  --model_location /workspace/data/deepsece/checkpoint.pt \
  --out_dir /workspace/results/lysobacter_hp/deepsece \
  --batch_size 4
```

## Notes

- For the assignment, keeping the full prediction table is the correct choice because you need the classifier output for every protein ID.
- `predict_hp_deepsece.py` was added because upstream `DeepSecE/predict.py` only writes positive hits to `results.csv`.
- Local `DeepSecE` was copied into the workspace root so scripts can reference `/workspace/DeepSecE` directly.
- `datasets` was added because `ncbi-genome-download` fails on many recent assemblies that no longer expose the old FTP naming layout it expects.


![alt text](image-1.png)

![alt text](image-2.png)


