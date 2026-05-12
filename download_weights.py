from __future__ import annotations

import argparse
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

try:
    from tqdm.auto import tqdm
except ImportError:  # pragma: no cover
    tqdm = None


DEEPSECE_CHECKPOINT_URL = "https://dl.fbaipublicfiles.com/fair-esm/models/esm1b_t33_650M_UR50S.pt"


def _remote_size(url: str) -> int | None:
    request = Request(url, method="HEAD")
    with urlopen(request) as response:
        size = response.headers.get("Content-Length")
    return int(size) if size is not None else None


def download_with_progress(url: str, output_path: str | Path, chunk_size: int = 1024 * 1024) -> Path:
    """Download a file with notebook-friendly progress and resume support."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    part_path = output_path.with_suffix(output_path.suffix + ".part")

    existing_size = part_path.stat().st_size if part_path.exists() else 0
    total_size = _remote_size(url)

    if output_path.exists() and total_size is not None and output_path.stat().st_size == total_size:
        print(f"Already downloaded: {output_path} ({total_size:,} bytes)")
        return output_path

    headers = {}
    mode = "wb"
    initial = 0
    if existing_size:
        headers["Range"] = f"bytes={existing_size}-"
        mode = "ab"
        initial = existing_size

    request = Request(url, headers=headers)
    try:
        response = urlopen(request)
    except HTTPError as exc:
        if exc.code == 416 and total_size is not None and existing_size == total_size:
            part_path.replace(output_path)
            return output_path
        raise

    progress = None
    if tqdm is not None:
        progress = tqdm(
            total=total_size,
            initial=initial,
            unit="B",
            unit_scale=True,
            unit_divisor=1024,
            desc=output_path.name,
        )

    with response, part_path.open(mode) as file:
        while True:
            chunk = response.read(chunk_size)
            if not chunk:
                break
            file.write(chunk)
            if progress is not None:
                progress.update(len(chunk))

    if progress is not None:
        progress.close()

    if total_size is not None and part_path.stat().st_size != total_size:
        raise RuntimeError(
            f"Incomplete download: got {part_path.stat().st_size:,} bytes, expected {total_size:,}. "
            f"Re-run to resume from {part_path}."
        )

    part_path.replace(output_path)
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Download DeepSecE weights with progress.")
    parser.add_argument("--url", default=DEEPSECE_CHECKPOINT_URL)
    parser.add_argument("--output", default="~/.cache/torch/hub/checkpoints")
    args = parser.parse_args()

    path = download_with_progress(args.url, args.output)
    print(f"Saved to {path}")


if __name__ == "__main__":
    main()
