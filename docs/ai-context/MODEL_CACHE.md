# Project-local model cache (untracked)

Hai model HuggingFace dùng bởi backend không nằm trong git:

| Model | Revision pin | Dùng cho |
|---|---|---|
| `intfloat/multilingual-e5-small` | `614241f622f53c4eeff9890bdc4f31cfecc418b3` | Embedding 384 chiều |
| `BAAI/bge-reranker-base` | `2cfc18c9415c912f9d8155881c133215df768a70` | Rerank chunk trước khi sinh câu trả lời |

Vị trí: `<repo>/.cache/huggingface` — **đã có trong `.gitignore`**, GitHub không thấy, nhưng bạn vẫn thấy rõ trong project.

## Setup máy mới

```powershell
# 1) tải/pin model về project cache (cần mạng lần đầu)
backend\.venv\Scripts\python.exe scripts\setup_model_cache.py

# 2) trỏ mọi tiến trình Python tới cache đó
setx HF_HOME "F:\GitHub_Interesting_Repos\Scan2RAG\.cache\huggingface"
```

Khởi động lại terminal/backend sau bước 2. Nếu hay chạy offline, thêm:

```powershell
setx HF_HUB_OFFLINE "1"
```

Khi cần tải model khác, chạy lại `setup_model_cache.py` (script tự bỏ cờ offline).

## Lưu ý

- Dòng `Loading weights 0%→100%` vẫn xuất hiện vì weights được đọc từ đĩa vào RAM mỗi tiến trình — **không phải download**.
- Với `HF_HUB_OFFLINE=1`, log có thể báo "Using cached commit hash" — đó là bình thường.
- Không xoá `.cache/` nếu muốn chạy offline; đây là bản sao duy nhất trên máy ngoài cache mặc định `C:\Users\Admin\.cache\huggingface`.
