FROM nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_HTTP_RETRIES=8 \
    UV_HTTP_TIMEOUT=600 \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:/root/.local/bin:${PATH}"

WORKDIR /workspace

COPY --from=ghcr.io/astral-sh/uv:0.11.6 /uv /uvx /usr/local/bin/

# CUDA runtime comes from the NVIDIA base image; Python, build deps, and
# command-line bioinformatics tooling are installed here.
RUN apt-get update && apt-get install -y --no-install-recommends \
    bedtools \
    build-essential \
    ca-certificates \
    clustalo \
    curl \
    fasttree \
    git \
    hmmer \
    jq \
    mafft \
    ncbi-blast+ \
    ncbi-entrez-direct \
    parallel \
    python3 \
    python3-dev \
    python3-pip \
    python3-venv \
    samtools \
    seqkit \
    tabix \
    unzip \
    wget \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL -o /usr/local/bin/datasets \
    "https://ftp.ncbi.nlm.nih.gov/pub/datasets/command-line/v2/linux-amd64/datasets" \
    && curl -fsSL -o /usr/local/bin/dataformat \
    "https://ftp.ncbi.nlm.nih.gov/pub/datasets/command-line/v2/linux-amd64/dataformat" \
    && chmod +x /usr/local/bin/datasets /usr/local/bin/dataformat

RUN uv venv /opt/venv --python /usr/bin/python3

RUN uv pip install --python /opt/venv/bin/python \
    "pip>=25.0" \
    "setuptools>=75.0" \
    wheel

# Install a CUDA-enabled PyTorch build so the container can use NVIDIA GPUs.
RUN uv pip install -v --python /opt/venv/bin/python \
    --index-url https://download.pytorch.org/whl/cu124 \
    torch

RUN uv pip install --python /opt/venv/bin/python \
    biopython \
    biopandas \
    gffutils \
    goatools \
    jupyterlab \
    notebook \
    ipykernel \
    logomaker \
    macsyfinder \
    matplotlib \
    ncbi-genome-download \
    numpy \
    openpyxl \
    pandas \
    pyarrow \
    pybedtools \
    pyfaidx \
    pysam \
    scikit-bio \
    scikit-learn \
    scipy \
    seaborn \
    tables \
    tqdm \
    umap-learn

RUN uv pip install --python /opt/venv/bin/python "DeepSecE==0.1.0"

EXPOSE 8888

CMD ["jupyter", "notebook", "--ip=0.0.0.0", "--port=8888", "--no-browser", "--allow-root", "--NotebookApp.token=", "--NotebookApp.password="]
