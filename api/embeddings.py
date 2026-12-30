"""Local E5 embedding pipeline, with explicit pooling and model provenance."""
import argparse
import hashlib
import json
import os
import sys
import numpy as np

MODEL = "intfloat/multilingual-e5-small"
REVISION = "ccc66d3bcd826f577e26b9a4072cc5fe3a7ad6a3"
MODEL_ID = f"{MODEL}@{REVISION}:onnx-fp32:mean-l2:v1"
DIM = 384
MAX_TOKENS = 512


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def l2(vector):
    norm = np.linalg.norm(vector, axis=-1, keepdims=True)
    if not np.all(np.isfinite(norm)) or np.any(norm <= 0):
        raise ValueError("Invalid vector norm")
    return vector / norm


def mean_pool(hidden, mask):
    """Average token representations excluding padding."""
    if hidden.ndim != 3 or hidden.shape[:2] != mask.shape or hidden.shape[-1] != DIM:
        raise ValueError(f"Unexpected model output: {hidden.shape}")
    weights = mask[..., None].astype(np.float32)
    return (hidden * weights).sum(axis=1) / weights.sum(axis=1).clip(min=1)


def vector_literal(vector):
    vector = np.asarray(vector, dtype=np.float32)
    if vector.shape != (DIM,) or not np.isfinite(vector).all() or np.linalg.norm(vector) <= 0:
        raise ValueError("Expected finite nonzero 384-dimensional vector")
    return "[" + ",".join(format(float(x), ".9g") for x in vector) + "]"


def token_windows(content_ids, prefix_ids, bos, eos, max_tokens=MAX_TOKENS):
    """Token-level windows: repeat prefix, never silently truncate a chunk."""
    capacity = max_tokens - len(prefix_ids) - 2
    if capacity <= 0 or not content_ids:
        raise ValueError("Invalid or empty token input")
    return [[bos, *prefix_ids, *content_ids[i:i+capacity], eos]
            for i in range(0, len(content_ids), capacity)]


class Embedder:
    def __init__(self):
        from huggingface_hub import hf_hub_download
        from huggingface_hub.errors import LocalEntryNotFoundError
        from tokenizers import Tokenizer
        import onnxruntime as ort

        # Downloads only the two model artefacts; inference itself is local.
        def artifact(filename):
            try:
                return hf_hub_download(MODEL, filename, revision=REVISION, local_files_only=True)
            except LocalEntryNotFoundError:
                return hf_hub_download(MODEL, filename, revision=REVISION)
        tokenizer_path = artifact("onnx/tokenizer.json")
        model_path = artifact("onnx/model.onnx")
        self.tokenizer = Tokenizer.from_file(tokenizer_path)
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()
        self.bos = self.tokenizer.token_to_id("<s>")
        self.eos = self.tokenizer.token_to_id("</s>")
        self.pad = self.tokenizer.token_to_id("<pad>")
        if any(x is None for x in (self.bos, self.eos, self.pad)):
            raise ValueError("Expected XLM-R special tokens")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = int(os.getenv("EMBEDDING_THREADS", "2"))
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(model_path, sess_options=opts,
                                            providers=["CPUExecutionProvider"])
        self.inputs = {x.name: x.type for x in self.session.get_inputs()}
        self.outputs = {x.name for x in self.session.get_outputs()}
        if "last_hidden_state" not in self.outputs:
            raise ValueError(f"Unexpected ONNX outputs: {self.outputs}")

    def _infer(self, windows):
        width = max(map(len, windows))
        ids = np.full((len(windows), width), self.pad, dtype=np.int64)
        mask = np.zeros_like(ids)
        for i, window in enumerate(windows):
            ids[i, :len(window)] = window
            mask[i, :len(window)] = 1
        possible = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        if not set(self.inputs).issubset(possible):
            raise ValueError(f"Unexpected ONNX inputs: {self.inputs}")
        feed = {name: possible[name].astype(np.int32 if typ == "tensor(int32)" else np.int64)
                for name, typ in self.inputs.items()}
        hidden = self.session.run(["last_hidden_state"], feed)[0]
        return l2(mean_pool(hidden, mask))

    def encode(self, texts, kind="passage", batch_size=8):
        if kind not in {"passage", "query"}:
            raise ValueError("Invalid E5 prefix")
        prefix = self.tokenizer.encode(kind + ":", add_special_tokens=False).ids
        all_windows, owners, weights, counts = [], [], [], []
        for i, text in enumerate(texts):
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Empty text")
            ids = self.tokenizer.encode(text, add_special_tokens=False).ids
            windows = token_windows(ids, prefix, self.bos, self.eos)
            counts.append((len(ids) + len(prefix) + 2, len(windows)))
            for window in windows:
                all_windows.append(window)
                owners.append(i)
                weights.append(len(window) - len(prefix) - 2)
        sums = np.zeros((len(texts), DIM), dtype=np.float32)
        for start in range(0, len(all_windows), batch_size):
            vectors = self._infer(all_windows[start:start+batch_size])
            for j, vector in enumerate(vectors, start):
                sums[owners[j]] += vector * weights[j]
        return [(v, count, windows) for v, (count, windows) in zip(l2(sums), counts)]


def connect():
    from ingestion import connect as db_connect
    return db_connect()


def build_index():
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT c.id,c.content,e.content_sha256 FROM document_chunk c
                JOIN document_version v ON v.id=c.document_version_id
                LEFT JOIN chunk_embedding e ON e.chunk_id=c.id AND e.model_id=%s
                WHERE v.publication_state='published' ORDER BY c.id
            """, (MODEL_ID,))
            rows = cur.fetchall()
    pending = [(cid,text,sha(text)) for cid,text,digest in rows if digest != sha(text)]
    print(json.dumps({"model": MODEL_ID, "total_chunks": len(rows),
                      "pending": len(pending), "unchanged": len(rows)-len(pending)}), flush=True)
    if not pending:
        return
    model = Embedder()
    done = 0
    multiwindow = 0
    max_tokens = 0
    for start in range(0,len(pending),8):
        batch = pending[start:start+8]
        vectors = model.encode([row[1] for row in batch])
        with connect() as conn:
            with conn.cursor() as cur:
                cur.executemany("""
                    INSERT INTO chunk_embedding(chunk_id,model_id,content_sha256,token_count,window_count,embedding)
                    VALUES (%s,%s,%s,%s,%s,%s::vector)
                    ON CONFLICT (chunk_id,model_id) DO UPDATE SET
                    content_sha256=excluded.content_sha256,token_count=excluded.token_count,
                    window_count=excluded.window_count,embedding=excluded.embedding,created_at=now()
                """, [(cid,MODEL_ID,digest,count,windows,vector_literal(v))
                      for (cid,_,digest),(v,count,windows) in zip(batch,vectors)])
        done += len(batch)
        multiwindow += sum(windows > 1 for _,_,windows in vectors)
        max_tokens = max(max_tokens,*(count for _,count,_ in vectors))
        if done % 64 == 0 or done == len(pending):
            print(f"Embedded {done}/{len(pending)}",flush=True)
    print(json.dumps({"embedded": done,"multiwindow_chunks":multiwindow,
                      "max_original_tokens":max_tokens}),flush=True)


def status():
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT count(c.id),count(e.chunk_id),coalesce(max(e.token_count),0),
                       count(*) FILTER (WHERE e.window_count>1)
                FROM document_chunk c JOIN document_version v ON v.id=c.document_version_id
                LEFT JOIN chunk_embedding e ON e.chunk_id=c.id AND e.model_id=%s
                WHERE v.publication_state='published'
            """,(MODEL_ID,))
            total,embedded,max_tokens,multiwindow = cur.fetchone()
    print(json.dumps({"model":MODEL_ID,"total_chunks":total,"embedded":embedded,
                      "missing":total-embedded,"max_original_tokens":max_tokens,
                      "multiwindow_chunks":multiwindow}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--probe",action="store_true")
    group.add_argument("--index",action="store_true")
    group.add_argument("--status",action="store_true")
    args = parser.parse_args()
    if args.probe:
        m = Embedder()
        v,count,windows = m.encode(["conferência de faturas"],kind="query")[0]
        print(json.dumps({"model":MODEL_ID,"dimensions":len(v),"norm":float(np.linalg.norm(v)),
                          "tokens":count,"windows":windows,"first_5":v[:5].tolist()}))
    elif args.index:
        build_index()
    else:
        status()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"EMBEDDING FAILED: {exc}",file=sys.stderr)
        sys.exit(1)
