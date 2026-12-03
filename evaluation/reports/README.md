# Evaluation Reports

Folder này dùng cho output/report local của evaluation suite.

## Local-only outputs

Các output sau bị gitignore:

- `evaluation/rendered/*.html`
- `data/exports/evaluation_local/`

Không commit output HTML/JSON local vì dễ stale và làm nặng repo.

## Tracked report

- `evaluation/reports/execution_log.md`
- `docs/reports/EVALUATION_INDEX.md`

Execution log phải ghi:

- command đã chạy
- thời gian `generated_at`
- số notebook thành công/thất bại
- environment/runtime chính

## Khi nào cập nhật log

Mỗi lần chạy lại suite sau khi:

- đổi schema artifact
- sửa loader
- sửa notebook
- rebuild acceptance/experiment artifacts