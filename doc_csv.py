#!/usr/bin/env python3
"""Đọc file CSV và in ra tổng của cột cuối cùng (bỏ qua dòng tiêu đề)."""

import csv
import sys


def main():
    if len(sys.argv) < 2:
        print("Thiếu tham số: python doc_csv.py <duong_dan_csv>")
        sys.exit(1)

    path = sys.argv[1]
    total = 0
    try:
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader, None)  # bỏ qua dòng tiêu đề
            for row in reader:
                if not row:
                    continue
                try:
                    total += float(row[-1])
                except ValueError:
                    print(f"Giá trị không hợp lệ ở cột cuối: {row[-1]!r}")
                    sys.exit(1)
    except FileNotFoundError:
        print(f"Không tìm thấy file: {path}")
        sys.exit(1)

    print(total)


if __name__ == "__main__":
    main()
