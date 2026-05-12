#!/usr/bin/env python3
from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from Bio import SeqIO
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from esm import Alphabet, FastaBatchedDataset
from torch.utils.data import DataLoader
from tqdm import tqdm


REPO_ROOT = Path("/home/dmitriyl/verl-agent-craftext/bio/DeepSecE")
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from DeepSecE.model import EffectorTransformer  # noqa: E402


def set_seed(seed: int) -> None:
    torch.manual_seed(seed)
    torch.cuda.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    np.random.seed(seed)
    random.seed(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True


def predict(model, fasta_path: str, batch_size: int, device, outdir: Path, pos_labels, save_attn=False):
    predicted_labels = ["-", "I", "II", "III", "IV", "VI"]
    print(f"Loading FASTA Dataset from {fasta_path}")

    dataset = FastaBatchedDataset.from_file(fasta_path)
    alphabet = Alphabet.from_architecture("roberta_large")
    loader = DataLoader(
        dataset,
        collate_fn=alphabet.get_batch_converter(),
        num_workers=4,
        batch_size=batch_size,
    )

    model.eval()
    probs = []
    preds = []
    names = []
    lengths = []
    seq_records = []
    attn_dict = {} if save_attn else None

    with torch.no_grad():
        for labels, strs, toks in tqdm(loader):
            toks = toks.to(device)
            if save_attn:
                out, attn = model(strs, toks)
                attn = attn.cpu().numpy()
            else:
                out = model(strs, toks)
            prob = torch.softmax(out, dim=1)
            _, pred = torch.max(prob, 1)

            probs.append(prob.detach().cpu().numpy())
            preds.append(pred.detach().cpu().numpy())

            for i, seq in enumerate(strs):
                name = labels[i].split()[0]
                pred_label = predicted_labels[pred[i].cpu().numpy()]
                if pred_label in pos_labels:
                    if save_attn:
                        clipped = seq[:1020]
                        avg_attn = attn[i, :, : len(clipped), : len(clipped)].sum(0).mean(0)
                        attn_dict[name] = avg_attn
                    record = SeqRecord(Seq(seq), id=name, description=f"putative type {pred_label} secreted protein")
                    seq_records.append(record)
                names.append(name)
                lengths.append(len(seq))

    probs = np.concatenate(probs)
    preds = np.concatenate(preds)

    systems = [predicted_labels[x] for x in preds]
    scores = [float(prob[idx]) for prob, idx in zip(probs, preds)]

    result = pd.DataFrame(
        {
            "name": names,
            "system": systems,
            "score": scores,
            "NonSecreted.prob": probs[:, 0],
            "T1SE.prob": probs[:, 1],
            "T2SE.prob": probs[:, 2],
            "T3SE.prob": probs[:, 3],
            "T4SE.prob": probs[:, 4],
            "T6SE.prob": probs[:, 5],
            "length": lengths,
        }
    ).round(4)

    predictions_path = outdir / "predictions.csv"
    result.to_csv(predictions_path, index=False)
    print(f"Wrote full predictions to {predictions_path}")

    effector = result[result["system"].isin(pos_labels)]
    results_path = outdir / "results.csv"
    effector.to_csv(results_path, index=False)
    print(f"Wrote positive calls to {results_path}")

    secreted_fasta = outdir / "secreted-proteins.fasta"
    SeqIO.write(seq_records, secreted_fasta, "fasta")
    print(f"Wrote putative secreted proteins to {secreted_fasta}")

    if save_attn and attn_dict is not None:
        attn_path = outdir / "attn.npz"
        np.savez(attn_path, **attn_dict)
        print(f"Wrote attention to {attn_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Run DeepSecE on a FASTA file and always save full predictions."
    )
    parser.add_argument("--fasta_path", required=True, help="Input protein FASTA")
    parser.add_argument("--model_location", required=True, help="Path to checkpoint.pt")
    parser.add_argument("--out_dir", required=True, help="Output directory")
    parser.add_argument("--batch_size", default=1, type=int)
    parser.add_argument(
        "--secretion_systems",
        nargs="+",
        default=["I", "II", "III", "IV", "VI"],
    )
    parser.add_argument("--save_attn", action="store_true")
    parser.add_argument("--no_cuda", action="store_true")
    args = parser.parse_args()

    set_seed(42)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.no_cuda:
        device = torch.device("cpu")
    else:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    print(f"Using device {device}")
    model = EffectorTransformer(
        1280,
        33,
        hid_dim=256,
        num_layers=1,
        heads=4,
        dropout_rate=0.4,
        num_classes=6,
        return_attn=args.save_attn,
    )
    model.to(device)

    print(f"Loading model from {args.model_location}")
    if args.no_cuda:
        model.load_state_dict(torch.load(args.model_location, map_location="cpu"))
    else:
        model.load_state_dict(torch.load(args.model_location, map_location=device))

    started = time.time()
    predict(
        model,
        args.fasta_path,
        args.batch_size,
        device,
        out_dir,
        args.secretion_systems,
        args.save_attn,
    )
    print(f"Finished in {time.time() - started:.1f}s")


if __name__ == "__main__":
    main()
