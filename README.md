# doc-csv

Repo nhỏ chứa một script Python duy nhất `doc_csv.py`: đọc một file CSV (UTF-8) và in ra **tổng giá trị của cột cuối cùng**, bỏ qua dòng tiêu đề. Dòng rỗng được bỏ qua; nếu giá trị ở cột cuối không phải số, script báo lỗi và thoát.

## Yêu cầu

- Python 3 (chỉ dùng thư viện chuẩn `csv`, `sys`, không cần cài thêm gì).

## Cách dùng

```bash
python doc_csv.py <duong_dan_csv>
```

### Tham số

| Tham số | Ý nghĩa |
|---|---|
| `<duong_dan_csv>` | Đường dẫn tới file CSV cần đọc (bắt buộc) |

### Quy tắc xử lý

- Bỏ qua dòng đầu tiên (tiêu đề).
- Bỏ qua các dòng rỗng.
- Cộng `float(giá trị cột cuối cùng)` của từng dòng.
- Lỗi và thoát với mã khác 0 khi: thiếu tham số, không tìm thấy file, hoặc giá trị cột cuối không phải số.

## Ví dụ

File `du_lieu.csv`:

```csv
name,diem
A,1.5
B,2.5
C,3
```

Chạy:

```bash
python doc_csv.py du_lieu.csv
```

Đầu ra:

```
7.0
```

Khi thiếu tham số:

```
Thiếu tham số: python doc_csv.py <duong_dan_csv>
```

Khi file không tồn tại:

```
Không tìm thấy file: <duong_dan_csv>
```
